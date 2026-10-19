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
    parts_exclude: frozenset[str]
    index_terms: bool
    system_pos: str
    system_cost: dict[str, int]  # dictionary name -> cost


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
        parts_exclude=frozenset(d["parts"]["exclude"]),
        index_terms=bool(d["index_terms"]["include"]),
        system_pos=d["system"]["pos"],
        system_cost={k: int(v) for k, v in d["system"]["cost"].items()},
    )
