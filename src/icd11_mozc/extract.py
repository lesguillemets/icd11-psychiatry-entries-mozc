"""Build the table of target terms from data/."""

import sys
from pathlib import Path

import polars as pl

from icd11_mozc import sources

TERMS_TSV = Path("build/terms.tsv")
ENUMERATIONS = Path("config/enumerations.txt")

# Chapters included in full: mental, behavioural or neurodevelopmental
# disorders, plus sleep-wake disorders and conditions related to sexual health,
# which the CDDR singles out as closely related.
FULL_CHAPTERS = ["06", "07", "17"]


def build_terms() -> pl.DataFrame:
    """Return the target terms in classification order.

    Columns:
      code      MMS code, block id (BlockL1-6A0) or chapter number (06)
      kind      chapter / block / category
      scope     why the term is included: chNN, or cddr for categories
                secondary-parented into chapter 6 by the CDDR
      range     code range for blocks (6A00–6A0Z), empty otherwise
      segments  number of parts (1 = no specifier); titles with specifiers
                get lower priority in the dictionaries
      parts     title_ja split into the disease and its specifiers, joined
                by "|" (see split_parts)
      title_ja, title_en
    """
    enumerations = load_enumerations()
    mms = sources.read_mms_titles()
    cddr_codes = sources.read_cddr_category_codes()

    known = set(mms["code"])
    missing = sorted(cddr_codes - known)
    if missing:
        print(
            f"warning: CDDR codes not in MHLW data (skipped): {' '.join(missing)}",
            file=sys.stderr,
        )

    in_full = pl.col("chapter").is_in(FULL_CHAPTERS)
    secondary = (
        ~in_full
        # Extension codes (severity scale values XS..) are not categories.
        & (pl.col("chapter") != "X")
        & pl.col("code").is_in(sorted(cddr_codes))
    )
    terms = (
        mms.filter(in_full | secondary)
        .with_columns(
            pl.when(in_full)
            .then(pl.lit("ch") + pl.col("chapter"))
            .otherwise(pl.lit("cddr"))
            .alias("scope"),
            pl.when(pl.col("code").str.starts_with("Block"))
            .then(pl.lit("block"))
            .when(pl.col("code") == pl.col("chapter"))
            .then(pl.lit("chapter"))
            .otherwise(pl.lit("category"))
            .alias("kind"),
            pl.col("title_ja")
            .map_elements(
                lambda t: "|".join(split_parts(t, enumerations)), return_dtype=pl.String
            )
            .alias("parts"),
        )
        .with_columns((pl.col("parts").str.count_matches(r"\|") + 1).alias("segments"))
    )

    ranges = sources.read_block_ranges()
    dup = ranges.filter(pl.struct("chapter", "title_ja").is_duplicated())
    if dup.height:
        raise ValueError(f"ambiguous block names in basic table:\n{dup}")
    terms = terms.join(
        ranges, on=["chapter", "title_ja"], how="left", maintain_order="left"
    )
    unmatched = terms.filter((pl.col("kind") == "block") & pl.col("range").is_null())
    if unmatched.height:
        raise ValueError(f"blocks without code range:\n{unmatched}")

    return terms.select(
        "code",
        "kind",
        "scope",
        pl.col("range").fill_null(""),
        "segments",
        "parts",
        "title_ja",
        "title_en",
    )


def load_enumerations(path: Path = ENUMERATIONS) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [s for line in lines if (s := line.strip()) and not s.startswith("#")]


def split_parts(title: str, enumerations: list[str]) -> list[str]:
    """Split a title at the "、" that introduce specifiers.

    "、" inside parentheses and inside enumerations listed in
    config/enumerations.txt (鎮静薬、睡眠薬又は抗不安薬) do not split.
    """
    protected = [False] * len(title)
    depth = 0
    for i, c in enumerate(title):
        depth += c == "（"
        protected[i] = depth > 0
        depth -= c == "）"
    for phrase in enumerations:
        start = title.find(phrase)
        while start >= 0:
            for i in range(start, start + len(phrase)):
                protected[i] = True
            start = title.find(phrase, start + 1)
    parts: list[str] = []
    begin = 0
    for i, c in enumerate(title):
        if c == "、" and not protected[i]:
            parts.append(title[begin:i])
            begin = i + 1
    parts.append(title[begin:])
    return parts


def main() -> None:
    terms = build_terms()
    TERMS_TSV.parent.mkdir(parents=True, exist_ok=True)
    terms.write_csv(TERMS_TSV, separator="\t", quote_style="never")
    counts = terms.group_by("scope", "kind").len().sort("scope", "kind")
    print(f"wrote {TERMS_TSV} ({terms.height} terms)")
    for scope, kind, n in counts.iter_rows():
        print(f"  {scope:5} {kind:8} {n}")
