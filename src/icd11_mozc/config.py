"""Options in config/dictionary.toml."""

import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DICTIONARY_TOML = Path("config/dictionary.toml")


@dataclass(frozen=True)
class Config:
    comment_title: str
    comment_code: str
    comment_english: str
    comment_index: str
    code_candidates: list[str]
    code_uppercase: bool
    index_terms: bool


@cache
def load(path: Path = DICTIONARY_TOML) -> Config:
    with path.open("rb") as f:
        d = tomllib.load(f)
    return Config(
        comment_title=d["comment"]["title"],
        comment_code=d["comment"]["code"],
        comment_english=d["comment"]["english"],
        comment_index=d["comment"]["index"],
        code_candidates=list(d["codes"]["candidates"]),
        code_uppercase=bool(d["codes"]["uppercase"]),
        index_terms=bool(d["index_terms"]["include"]),
    )
