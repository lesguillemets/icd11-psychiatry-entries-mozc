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
SYSTEM_DIR = Path("build/mozc")
USER_FILES = {
    "titles": "icd11.txt",
    "specified": "icd11-specified.txt",
    "parts": "icd11-parts.txt",
    "codes": "icd11-codes.txt",
    "english": "icd11-en.txt",
    "index": "icd11-index.txt",
}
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
                comment = t.format(self.cfg.comment_title)
                for r in self.readings(t.title_ja):
                    yield Entry(r, t.title_ja, comment)

    def parts(self) -> Iterator[Entry]:
        """かな → diseases and specifiers that only occur inside titles,
        except those excluded in config/dictionary.toml."""
        skip = {t.title_ja for t in self.terms} | self.cfg.parts_exclude
        for t in self.terms:
            if len(t.parts) > 1:
                for part in t.parts:
                    if part not in skip:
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
            comment = t.format(self.cfg.comment_english)
            for r in self.readings(t.title_ja):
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


def collections(cfg: config.Config) -> tuple[dict[str, list[Entry]], int]:
    """Entries of each dictionary, by name (the keys of [system.cost]), and
    the number of texts skipped for lack of readings."""
    builder = Builder(load_terms(), Table.load(), cfg)
    generators = {
        "titles": builder.titles(specified=False),
        "specified": builder.titles(specified=True),
        "parts": builder.parts(),
        "codes": builder.codes(),
        "english": builder.english(),
    }
    if cfg.index_terms:
        generators["index"] = builder.index()
    entries = {name: unique(gen) for name, gen in generators.items()}
    return entries, len(builder.unreadable)


def warn_unreadable(n: int) -> None:
    if n:
        print(
            f"warning: {n} texts without readings were skipped (run `make todo`)",
            file=sys.stderr,
        )


def main() -> None:
    """Write the user dictionaries to build/user/."""
    entries, unreadable = collections(config.load())
    USER_DIR.mkdir(parents=True, exist_ok=True)
    for name, file in USER_FILES.items():
        path = USER_DIR / file
        if name not in entries:
            path.unlink(missing_ok=True)
            continue
        write_user_dictionary(path, entries[name])
        print(f"wrote {path} ({len(entries[name])} entries)")
    warn_unreadable(unreadable)


def read_pos_id(id_def: Path, pos: str) -> int:
    """Id of a part of speech in Mozc's id.def ("1851 名詞,一般,*,*,*,*,*")."""
    for line in id_def.read_text(encoding="utf-8").splitlines():
        id_, _, name = line.partition(" ")
        if name == pos:
            return int(id_)
    raise ValueError(f"{pos!r} not found in {id_def}")


def system_main(id_def: Path) -> None:
    """Write the files to build into Mozc to build/mozc/.

    dictionary_icd11.txt is in the format of Mozc's
    src/data/dictionary_oss/dictionary*.txt (reading, left id, right id, cost,
    surface), like Mozc UT dictionaries. Comments go to usage_dict_icd11.txt,
    lines to add to Mozc's usage dictionary (reading, surface, "*" for no
    conjugation, comment), which Mozc shows in the same place as the
    comments of user dictionaries.
    """
    cfg = config.load()
    entries, unreadable = collections(cfg)
    pos_id = read_pos_id(id_def, cfg.system_pos)
    # The cheapest occurrence wins when dictionaries share an entry.
    chosen: dict[tuple[str, str], tuple[int, Entry]] = {}
    for name, cost in sorted(cfg.system_cost.items(), key=lambda kv: kv[1]):
        for e in entries.get(name, []):
            chosen.setdefault((e.reading, e.surface), (cost, e))
    rows = list(chosen.values())

    SYSTEM_DIR.mkdir(parents=True, exist_ok=True)
    dictionary = SYSTEM_DIR / "dictionary_icd11.txt"
    dictionary.write_text(
        "".join(
            f"{e.reading}\t{pos_id}\t{pos_id}\t{cost}\t{e.surface}\n"
            for cost, e in rows
        ),
        encoding="utf-8",
    )
    usage = SYSTEM_DIR / "usage_dict_icd11.txt"
    usage.write_text(
        "".join(
            f"{e.reading}\t{e.surface}\t*\t{e.comment}\n" for _, e in rows if e.comment
        ),
        encoding="utf-8",
    )
    print(f"wrote {dictionary} ({len(rows)} entries, pos id {pos_id})")
    print(f"wrote {usage} ({sum(1 for _, e in rows if e.comment)} entries)")
    warn_unreadable(unreadable)
