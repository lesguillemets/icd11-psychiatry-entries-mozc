"""Generate Mozc dictionaries from build/terms.tsv and readings/."""

import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from icd11_mozc import config
from icd11_mozc.extract import INDEX_TERMS_TSV, TERMS_TSV
from icd11_mozc.readings import Table
from icd11_mozc.romaji import typed_key

USER_DIR = Path("build/user")
USER_POS = "名詞"
# English titles share their readings with the Japanese ones; with the same
# POS Mozc ranks them in arbitrary order, while "アルファベット" keeps the
# Japanese title first (checked with Mozc 2.29).
USER_POS_EN = "アルファベット"


@dataclass(frozen=True)
class Term:
    code: str
    kind: str
    range: str
    parts: list[str]
    specified: bool
    title_ja: str
    title_en: str

    @property
    def label(self) -> str:
        """Code shown in comments: the code, a block's range or the chapter."""
        match self.kind:
            case "chapter":
                return f"第{self.code}章"
            case "block":
                return self.range
            case _:
                return self.code

    def format(self, template: str, **extra: str) -> str:
        """Fill a template of config/dictionary.toml."""
        return template.format(
            label=self.label,
            code=self.code,
            title_ja=self.title_ja,
            title_en=self.title_en,
            **extra,
        )


@dataclass(frozen=True)
class Entry:
    reading: str
    surface: str
    comment: str = ""
    pos: str = USER_POS


def load_terms() -> list[Term]:
    df = pl.read_csv(TERMS_TSV, separator="\t", quote_char=None, infer_schema_length=0)
    return [
        Term(
            r["code"],
            r["kind"],
            r["range"],
            r["parts"].split("|"),
            r["specified"] == "1",
            r["title_ja"],
            r["title_en"],
        )
        for r in df.iter_rows(named=True)
    ]


def load_index_terms() -> list[tuple[str, str, str]]:
    """(code, term_ja, term_en) of build/index_terms.tsv."""
    df = pl.read_csv(
        INDEX_TERMS_TSV, separator="\t", quote_char=None, infer_schema_length=0
    )
    return list(df.iter_rows())


class Builder:
    def __init__(self, terms: list[Term], table: Table, cfg: config.Config) -> None:
        self.terms = terms
        self.table = table
        self.cfg = cfg
        self.unreadable: set[str] = set()

    def readings(self, text: str) -> list[str]:
        readings = self.table.read(text)
        if readings is None:
            self.unreadable.add(text)
            return []
        return readings

    def titles(self, specified: bool) -> Iterator[Entry]:
        """かな → title. `specified` selects titles with specifiers and
        "other specified" categories."""
        for t in self.terms:
            if t.specified == specified:
                for r in self.readings(t.title_ja):
                    yield Entry(r, t.title_ja, t.format(self.cfg.comment_title))

    def parts(self) -> Iterator[Entry]:
        """かな → diseases and specifiers that only occur inside titles."""
        titles = {t.title_ja for t in self.terms}
        for t in self.terms:
            if len(t.parts) > 1:
                for part in t.parts:
                    if part not in titles:
                        for r in self.readings(part):
                            yield Entry(r, part)

    def codes(self) -> Iterator[Entry]:
        """Code → candidates, for codes typed in lower case (6a00.z → 6あ00.z)
        and optionally, for codes starting with a letter, in upper case."""
        for t in self.terms:
            if t.kind != "category":
                continue
            comment = t.format(self.cfg.comment_code)
            keys = [typed_key(t.code.lower())]
            if self.cfg.code_uppercase and t.code[0].isalpha():
                keys.append(t.code)
            for key in keys:
                for template in self.cfg.code_candidates:
                    yield Entry(key, t.format(template), comment)

    def english(self) -> Iterator[Entry]:
        """かな → English title."""
        for t in self.terms:
            for r in self.readings(t.title_ja):
                comment = t.format(self.cfg.comment_english)
                yield Entry(r, t.title_en, comment, USER_POS_EN)

    def index(self) -> Iterator[Entry]:
        """かな → index terms of the target categories."""
        by_code = {t.code: t for t in self.terms}
        for code, term_ja, term_en in load_index_terms():
            t = by_code[code]
            comment = t.format(self.cfg.comment_index, term_ja=term_ja, term_en=term_en)
            for r in self.readings(term_ja):
                yield Entry(r, term_ja, comment)


def unique(entries: Iterable[Entry]) -> list[Entry]:
    seen: set[tuple[str, str]] = set()
    out: list[Entry] = []
    for e in entries:
        if (e.reading, e.surface) not in seen:
            seen.add((e.reading, e.surface))
            out.append(e)
    return out


def write_user_dictionary(path: Path, entries: list[Entry]) -> None:
    """Mozc's import format: reading, word, part of speech, comment."""
    path.write_text(
        "".join(f"{e.reading}\t{e.surface}\t{e.pos}\t{e.comment}\n" for e in entries),
        encoding="utf-8",
    )


def main() -> None:
    cfg = config.load()
    builder = Builder(load_terms(), Table.load(), cfg)
    outputs = {
        "icd11.txt": builder.titles(specified=False),
        "icd11-specified.txt": builder.titles(specified=True),
        "icd11-parts.txt": builder.parts(),
        "icd11-codes.txt": builder.codes(),
        "icd11-en.txt": builder.english(),
    }
    USER_DIR.mkdir(parents=True, exist_ok=True)
    index = USER_DIR / "icd11-index.txt"
    if cfg.index_terms:
        outputs[index.name] = builder.index()
    else:
        index.unlink(missing_ok=True)
    for name, entries in outputs.items():
        entries = unique(entries)
        write_user_dictionary(USER_DIR / name, entries)
        print(f"wrote {USER_DIR / name} ({len(entries)} entries)")
    if builder.unreadable:
        print(
            f"warning: {len(builder.unreadable)} texts without readings were skipped"
            " (run `make todo`)",
            file=sys.stderr,
        )
