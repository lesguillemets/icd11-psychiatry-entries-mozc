"""Readers for the files in data/ (treated as stable inputs)."""

import re
import sys
from pathlib import Path

import polars as pl

DATA_DIR = Path("data")
ALL_INDEX_TERMS = DATA_DIR / "001699170.xlsx"
BASIC_TABLE = DATA_DIR / "001637934.xlsx"
CDDR_TEXT = DATA_DIR / "icd11-cddr.txt"
CDDR_SECONDARY = Path("config/cddr_secondary.txt")
CDDR_CODES_OUT = Path("build/cddr_codes.txt")
CDDR_SECONDARY_OUT = Path("build/cddr_secondary.txt")

COL_TITLE = "死亡・疾病統計用分類（MMS）分類名"

# Matches a stem code (e.g. 6A00, 6A00.Z, 8A05.00, QE84). Postcoordinated
# combinations such as "6A25.0&XS8H" are excluded by the lookbehind on "&".
_CODE_RE = re.compile(
    r"(?<![\w.&])([0-9A-Z][A-Z][0-9][0-9A-Z](?:\.[0-9A-Z]{1,2})?)(?!\w)"
)


def _read_sheet(path: Path, sheet: str | None, header_first_cell: str) -> pl.DataFrame:
    """Read a sheet whose real header row starts with `header_first_cell`.

    Both MHLW files have title rows above the header, so the header row is
    located by its first cell.
    """
    raw = (
        pl.read_excel(path, sheet_name=sheet, infer_schema_length=0, has_header=False)
        if sheet
        else pl.read_excel(path, infer_schema_length=0, has_header=False)
    )
    header_idx = next(i for i in range(10) if raw.row(i)[0] == header_first_cell)
    header = [str(c) for c in raw.row(header_idx)]
    body = raw.slice(header_idx + 1)
    body.columns = header
    return body


def read_mms_titles() -> pl.DataFrame:
    """MMS rows (chapters, blocks and categories) of the All Index Terms file.

    Columns: chapter, code, title_en, title_ja.
    """
    df = _read_sheet(ALL_INDEX_TERMS, "AllIndexTerms", "ID")
    return df.filter(pl.col(COL_TITLE).str.strip_chars().fill_null("") != "").select(
        pl.col("章").alias("chapter"),
        pl.col("コード").alias("code"),
        pl.col("英語表記").str.strip_chars().alias("title_en"),
        pl.col(COL_TITLE).str.strip_chars().alias("title_ja"),
    )


def read_block_ranges() -> pl.DataFrame:
    """Code ranges of blocks from the basic classification table.

    Columns: chapter, title_ja, range (e.g. "6A00–6A0Z").
    """
    df = _read_sheet(BASIC_TABLE, None, "章")
    code = pl.col("基本分類コ－ド")
    return df.filter(code.str.contains("－")).select(
        pl.col("章").alias("chapter"),
        pl.col("基本分類名").str.strip_chars().alias("title_ja"),
        code.str.replace("－", "–").alias("range"),
    )


def read_cddr_secondary_codes(path: Path = CDDR_SECONDARY) -> list[str]:
    """Codes of config/cddr_secondary.txt."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [s for line in lines if (s := line.strip()) and not s.startswith("#")]


def extract_cddr_category_codes() -> set[str]:
    """Stem codes appearing in the "List of categories" of the CDDR.

    The list contains every code of chapter 6 plus the categories from other
    chapters that are secondary-parented into it. Only used by
    check_cddr_codes, to reproduce config/cddr_secondary.txt.
    """
    lines = CDDR_TEXT.read_text(encoding="utf-8").splitlines()
    # The heading appears twice: in the table of contents and as the section.
    starts = [i for i, line in enumerate(lines) if line.strip() == "List of categories"]
    start = starts[1]
    end = next(
        i
        for i in range(start, len(lines))
        if lines[i].startswith(
            "Mental, behavioural and neurodevelopmental disorders are syndromes"
        )
    )
    return set(_CODE_RE.findall("\n".join(lines[start:end])))


def read_index_terms() -> pl.DataFrame:
    """Japanese index terms (和訳1–10) of every row of the All Index Terms
    file, with the English term of the row.

    Columns: code, term_ja, term_en.
    """
    df = _read_sheet(ALL_INDEX_TERMS, "AllIndexTerms", "ID")
    translations = [c for c in df.columns if c.startswith("和訳")]
    return (
        df.unpivot(index=["コード", "英語表記"], on=translations, value_name="term_ja")
        .with_columns(pl.col("term_ja").str.strip_chars())
        .filter(pl.col("term_ja").fill_null("") != "")
        .select(
            pl.col("コード").alias("code"),
            "term_ja",
            pl.col("英語表記").str.strip_chars().alias("term_en"),
        )
    )


def check_cddr_codes() -> None:
    """Re-extract the codes of the CDDR into build/ and compare the
    secondary-parented ones with config/cddr_secondary.txt.

    For reproducing the extraction only: the CDDR does not change, and the
    build reads config/cddr_secondary.txt.
    """
    codes = extract_cddr_category_codes()
    mms = read_mms_titles()
    chapter = dict(zip(mms["code"], mms["chapter"], strict=True))
    secondary = sorted(c for c in codes if chapter.get(c) not in (None, "06", "X"))
    missing = sorted(c for c in codes if c not in chapter)
    CDDR_CODES_OUT.parent.mkdir(parents=True, exist_ok=True)
    CDDR_CODES_OUT.write_text(
        "".join(f"{c}\n" for c in sorted(codes)), encoding="utf-8"
    )
    CDDR_SECONDARY_OUT.write_text(
        "".join(f"{c}\n" for c in secondary), encoding="utf-8"
    )
    print(f"wrote {CDDR_CODES_OUT} ({len(codes)} codes), {CDDR_SECONDARY_OUT}")
    if missing:
        print(f"codes not in the MHLW data: {' '.join(missing)}")
    if secondary != read_cddr_secondary_codes():
        sys.exit(f"{CDDR_SECONDARY} differs from the extraction: {' '.join(secondary)}")
    print(f"{CDDR_SECONDARY} matches the extraction")
