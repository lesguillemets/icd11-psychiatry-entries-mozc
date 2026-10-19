"""Generate Mozc dictionaries from build/terms.tsv and readings/."""

import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from icd11_mozc.extract import TERMS_TSV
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


class Builder:
    def __init__(self, terms: list[Term], table: Table) -> None:
        self.terms = terms
        self.table = table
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
                    yield Entry(r, t.title_ja, f"{t.label} {t.title_en}")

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
        """Code → title, for codes typed in lower case (6a00.z → 6あ00.z)
        and, for codes starting with a letter, in upper case (HA60)."""
        for t in self.terms:
            if t.kind != "category":
                continue
            comment = f"{t.label} {t.title_en}"
            yield Entry(typed_key(t.code.lower()), t.title_ja, comment)
            if t.code[0].isalpha():
                yield Entry(t.code, t.title_ja, comment)

    def english(self) -> Iterator[Entry]:
        """かな → English title."""
        for t in self.terms:
            for r in self.readings(t.title_ja):
                yield Entry(r, t.title_en, f"{t.label} {t.title_ja}", USER_POS_EN)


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
    builder = Builder(load_terms(), Table.load())
    outputs = {
        "icd11.txt": builder.titles(specified=False),
        "icd11-specified.txt": builder.titles(specified=True),
        "icd11-parts.txt": builder.parts(),
        "icd11-codes.txt": builder.codes(),
        "icd11-en.txt": builder.english(),
    }
    USER_DIR.mkdir(parents=True, exist_ok=True)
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
