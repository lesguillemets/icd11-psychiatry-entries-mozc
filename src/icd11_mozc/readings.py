"""Readings of terms, composed from hand-registered pieces.

Readings are registered once per piece (e.g. 双極症, I型, 現在) in
readings/readings.tsv, and the reading of each title is composed from them.
Kana needs no registration. `icd11-mozc readings sync` proposes the pieces
still missing, with draft readings from Sudachi, in readings/todo.tsv;
readings/units.tsv controls how Sudachi tokens are grouped into pieces.
"""

import itertools
import re
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from icd11_mozc import config
from icd11_mozc.extract import INDEX_TERMS_TSV, TERMS_TSV

READINGS_TSV = Path("readings/readings.tsv")
UNITS_TSV = Path("readings/units.tsv")
TODO_TSV = Path("readings/todo.tsv")

# A title can have several readings when a piece has several; cap the
# combinations so that one ambiguous title cannot blow up the dictionary.
MAX_READINGS = 4

_KATAKANA = re.compile(r"[ァ-ヶ]")
_KANA = re.compile(r"[ぁ-ゖァ-ヺー]")
# Characters dropped from readings: the user does not type them.
_SILENT = set("・")
_VALID_READING = re.compile(r"^[ぁ-ゖー\x21-\x7e]+$")


def to_hiragana(s: str) -> str:
    return _KATAKANA.sub(lambda m: chr(ord(m.group()) - 0x60), s)


def chunks(title: str) -> list[str]:
    """Parts of a title that are read aloud, in order.

    Parenthesised notes (e.g. "（ケタミン、PCPを含む）") are not part of the
    reading, and "、" separates parts.
    """
    while (stripped := re.sub(r"（[^（）]*）", "", title)) != title:
        title = stripped
    return [c for c in re.split(r"[、［］]", title) if c]


# ---------------------------------------------------------------------------
# readings.tsv


class ReadingError(ValueError):
    pass


def normalize_reading(reading: str) -> str:
    reading = to_hiragana(reading.strip())
    if not _VALID_READING.match(reading):
        raise ReadingError(f"invalid reading: {reading!r} (use hiragana, ー or ASCII)")
    return reading


def parse_line(line: str) -> list[str] | None:
    """Split a TSV line into fields, or None for blank and comment lines."""
    line = line.rstrip("\n")
    if not line.strip() or line.lstrip().startswith("#"):
        return None
    return line.split("\t")


class Table:
    """Registered pieces: surface -> readings."""

    def __init__(self) -> None:
        self.pieces: dict[str, list[str]] = {}
        self.max_len = 0

    def add(self, surface: str, reading: str) -> None:
        readings = self.pieces.setdefault(surface, [])
        if reading not in readings:
            readings.append(reading)
        self.max_len = max(self.max_len, len(surface))

    @classmethod
    def load(cls, path: Path = READINGS_TSV) -> Table:
        table = cls()
        if not path.exists():
            return table
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            fields = parse_line(line)
            if fields is None:
                continue
            if len(fields) < 2 or not fields[0] or not fields[1]:
                raise ReadingError(f"{path}:{n}: expected 'surface<TAB>reading'")
            try:
                table.add(fields[0], normalize_reading(fields[1]))
            except ReadingError as e:
                raise ReadingError(f"{path}:{n}: {e}") from None
        return table

    def segment(self, text: str) -> list[str] | None:
        """Split `text` into registered pieces and kana, using as few pieces
        as possible. None if some part of it has no reading."""
        n = len(text)
        unreachable = n + 1
        # cost[j]: fewest pieces covering text[:j]; prev[j]: start of the last.
        cost = [0] + [unreachable] * n
        prev = [0] * (n + 1)
        for i in range(n):
            if cost[i] == unreachable:
                continue
            ends = [
                i + k
                for k in range(1, min(self.max_len, n - i) + 1)
                if text[i : i + k] in self.pieces
            ]
            if _KANA.match(text[i]) or text[i] in _SILENT:
                ends.append(i + 1)
            for j in ends:
                if cost[i] + 1 < cost[j]:
                    cost[j] = cost[i] + 1
                    prev[j] = i
        if cost[n] == unreachable:
            return None
        pieces: list[str] = []
        j = n
        while j > 0:
            pieces.append(text[prev[j] : j])
            j = prev[j]
        return pieces[::-1]

    def piece_readings(self, piece: str) -> list[str]:
        if piece in self.pieces:
            return self.pieces[piece]
        return ["" if piece in _SILENT else to_hiragana(piece)]

    def read(self, text: str) -> list[str] | None:
        """Readings of a chunk or title, or None if not fully registered."""
        pieces: list[str] = []
        for chunk in chunks(text):
            seg = self.segment(chunk)
            if seg is None:
                return None
            pieces.extend(seg)
        options = [self.piece_readings(p) for p in pieces]
        combos = itertools.islice(itertools.product(*options), MAX_READINGS)
        return ["".join(c) for c in combos]


# ---------------------------------------------------------------------------
# todo.tsv


@dataclass
class Todo:
    status: str  # "?" draft, "o" accepted by the user
    surface: str
    reading: str
    terms: int = 0
    example: str = ""
    draft: str = ""  # Sudachi's reading, to recognise the line when regenerating

    def line(self) -> str:
        return "\t".join(
            [
                self.status,
                self.surface,
                self.reading,
                str(self.terms),
                self.example,
                self.draft,
            ]
        )


TODO_HEADER = """\
# Pieces whose reading is not registered yet, most useful first.
# Check/fix the reading (hiragana), change "?" to "o", then run `make todo`:
# "o" lines move to readings/readings.tsv and this file is regenerated.
# The surface may be edited too (e.g. register "I型" instead of "I").
# Lines you leave as "?" keep your edits across regenerations.
# A surface listed with several readings can be accepted with all of them.
# status	surface	reading	terms	example	draft
"""


def load_todo(path: Path = TODO_TSV) -> list[Todo]:
    if not path.exists():
        return []
    todos: list[Todo] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        fields = parse_line(line)
        if fields is None:
            continue
        if len(fields) < 3:
            raise ReadingError(f"{path}:{n}: expected 'status<TAB>surface<TAB>reading'")
        draft = fields[5].strip() if len(fields) > 5 else ""
        todos.append(
            Todo(fields[0].strip(), fields[1].strip(), fields[2].strip(), draft=draft)
        )
    return todos


def _tokenizer():
    from sudachipy import Dictionary, SplitMode

    return Dictionary(dict="full").tokenizer(SplitMode.C)


class Units:
    """How Sudachi tokens are grouped into proposed pieces (units.tsv).

    join    surface   always proposed as one piece (神経発達)
    free    surface   proposed on its own (症)
    prefix  surface   attached to the following token (非, 最)
    suffix  surface   attached to the preceding token (型, 性), or to the
                      following one at the start of a chunk

    Unlisted single characters are suffixes, numbers and roman numerals are
    prefixes (I型, 非24時間); other tokens are free.
    """

    KINDS = ("join", "free", "prefix", "suffix")

    def __init__(self) -> None:
        self.kind: dict[str, str] = {}
        self.joins: set[str] = set()

    @classmethod
    def load(cls, path: Path = UNITS_TSV) -> Units:
        units = cls()
        if not path.exists():
            return units
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            fields = parse_line(line)
            if fields is None:
                continue
            if len(fields) < 2 or fields[0] not in cls.KINDS or not fields[1]:
                raise ReadingError(
                    f"{path}:{n}: expected '{'|'.join(cls.KINDS)}<TAB>surface'"
                )
            kind, surface = fields[0], fields[1].strip()
            if kind == "join":
                units.joins.add(surface)
            else:
                units.kind[surface] = kind
        return units

    def attach(self, surface: str) -> str:
        if surface in self.kind:
            return self.kind[surface]
        if re.fullmatch(r"[0-9]+|[IVX]+", surface):
            return "prefix"
        return "suffix" if len(surface) == 1 else "free"

    def apply_joins(self, tokens: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Merge runs of tokens that spell a `join` surface, longest first."""
        out: list[tuple[str, str]] = []
        i = 0
        while i < len(tokens):
            for j in range(len(tokens), i + 1, -1):
                if "".join(s for s, _ in tokens[i:j]) in self.joins:
                    out.append(
                        (
                            "".join(s for s, _ in tokens[i:j]),
                            "".join(r for _, r in tokens[i:j]),
                        )
                    )
                    i = j
                    break
            else:
                out.append(tokens[i])
                i += 1
        return out

    def groups(self, tokens: list[tuple[str, str]]) -> Iterator[tuple[str, str]]:
        """Yield (surface, katakana reading) of the pieces to propose.

        Kana-only tokens need no registration and act as boundaries.
        """
        group: list[tuple[str, str]] = []
        last = "free"  # attachment of the last token in `group`

        def flush() -> Iterator[tuple[str, str]]:
            if group:
                yield "".join(s for s, _ in group), "".join(r for _, r in group)
                group.clear()

        for surface, reading in self.apply_joins(tokens):
            if all(_KANA.match(c) or c in _SILENT for c in surface):
                yield from flush()
                continue
            kind = "free" if surface in self.joins else self.attach(surface)
            if not group and kind == "suffix":
                kind = "prefix"  # nothing to attach to on the left
            if group and last != "prefix" and kind != "suffix":
                yield from flush()
            group.append((surface, reading))
            last = kind
        yield from flush()


def propose(titles: Iterable[str], table: Table, units: Units) -> list[Todo]:
    """Draft entries for the pieces that keep titles from being read."""
    tokenizer = _tokenizer()
    counts: Counter[tuple[str, str]] = Counter()
    examples: dict[tuple[str, str], str] = {}
    for title in titles:
        seen: set[tuple[str, str]] = set()
        for chunk in chunks(title):
            if table.segment(chunk) is not None:
                continue
            tokens = [
                (m.surface(), m.reading_form()) for m in tokenizer.tokenize(chunk)
            ]
            for surface, reading in units.groups(tokens):
                if table.segment(surface) is None and (surface, reading) not in seen:
                    seen.add((surface, reading))
                    counts[surface, reading] += 1
                    examples.setdefault((surface, reading), chunk)
    return [
        Todo(
            "?",
            surface,
            to_hiragana(reading),
            n,
            examples[surface, reading],
            to_hiragana(reading),
        )
        for (surface, reading), n in counts.most_common()
    ]


def changes() -> None:
    """Print registered readings that differ from Sudachi's drafts.

    Drafts are recomputed the way todo.tsv proposes them, in every chunk the
    piece occurs in, so a piece can have several drafts (他: ほか/た).
      changed  the registered reading is none of the drafts
      added    the surface is never proposed as a piece (registered by
               hand, or proposed before units.tsv changed); the draft shown
               is Sudachi's reading of the surface alone
    """
    tokenizer = _tokenizer()
    units = Units.load()

    def tokens(text: str) -> list[tuple[str, str]]:
        return [(m.surface(), m.reading_form()) for m in tokenizer.tokenize(text)]

    drafts: dict[str, dict[str, str]] = {}  # surface -> draft -> example
    for title in load_titles():
        for chunk in chunks(title):
            for surface, reading in units.groups(tokens(chunk)):
                drafts.setdefault(surface, {}).setdefault(to_hiragana(reading), chunk)

    print("# status\tsurface\treading\tdrafts\texample")
    # Table.load validates readings.tsv; a surface registered on several
    # lines has several readings, each compared on its own.
    for surface, readings in Table.load().pieces.items():
        for reading in readings:
            if surface in drafts:
                if reading in drafts[surface]:
                    continue  # agrees with Sudachi in some context
                status, examples = "changed", drafts[surface]
            else:
                # Never proposed as a piece: compare with Sudachi's reading
                # of the surface alone, which has no example chunk.
                alone = to_hiragana("".join(r for _, r in tokens(surface)))
                status, examples = "added", {alone: ""}
            # The chunk in which the first draft was seen.
            example = next(iter(examples.values()))
            print(f"{status}\t{surface}\t{reading}\t{'/'.join(examples)}\t{example}")


def load_titles() -> list[str]:
    """Texts that need readings: the titles, and the index terms when they
    are enabled in config/dictionary.toml."""
    terms = pl.read_csv(
        TERMS_TSV, separator="\t", quote_char=None, infer_schema_length=0
    )
    titles = terms["title_ja"].to_list()
    if config.load().index_terms:
        index = pl.read_csv(
            INDEX_TERMS_TSV, separator="\t", quote_char=None, infer_schema_length=0
        )
        titles += index["term_ja"].unique(maintain_order=True).to_list()
    return titles


def sync() -> None:
    """Move accepted todo lines into readings.tsv and regenerate todo.tsv."""
    todos = load_todo()
    accepted = [t for t in todos if t.status == "o"]
    errors: list[str] = []
    new_lines: list[str] = []
    for t in accepted:
        try:
            new_lines.append(f"{t.surface}\t{normalize_reading(t.reading)}")
        except ReadingError as e:
            errors.append(f"{t.surface}: {e}")
    if errors:
        sys.exit("not accepted, fix todo.tsv first:\n  " + "\n  ".join(errors))
    if new_lines:
        READINGS_TSV.parent.mkdir(parents=True, exist_ok=True)
        with READINGS_TSV.open("a", encoding="utf-8") as f:
            f.writelines(line + "\n" for line in new_lines)
        print(f"accepted {len(new_lines)} pieces into {READINGS_TSV}")

    table = Table.load()
    titles = load_titles()
    proposals = propose(titles, table, Units.load())
    # Keep the user's unsaved edits of draft lines.
    edited = {(t.surface, t.draft): t.reading for t in todos if t.status != "o"}
    for p in proposals:
        p.reading = edited.get((p.surface, p.draft), p.reading)
    TODO_TSV.write_text(
        TODO_HEADER + "".join(p.line() + "\n" for p in proposals), encoding="utf-8"
    )
    done = sum(table.read(t) is not None for t in titles)
    print(
        f"{done}/{len(titles)} titles readable; {len(proposals)} pieces in {TODO_TSV}"
    )


def explain(queries: list[str]) -> None:
    """Show how titles (given by code or text) are read."""
    table = Table.load()
    terms = pl.read_csv(
        TERMS_TSV, separator="\t", quote_char=None, infer_schema_length=0
    )
    by_code = dict(zip(terms["code"], terms["title_ja"], strict=True))
    for q in queries:
        title = by_code.get(q, q)
        print(title)
        for chunk in chunks(title):
            seg = table.segment(chunk)
            if seg is None:
                print(f"  {chunk}: (missing)")
            else:
                parts = " + ".join(
                    f"{p}={'/'.join(table.piece_readings(p))}" for p in seg
                )
                print(f"  {chunk}: {parts}")
        print(f"  => {table.read(title)}")
