"""What Mozc receives as the reading when text is typed in romaji mode.

ICD-11 codes are typed in lower case (6a00.z), which Mozc's romaji table
turns into 6あ00.z; dictionary entries for codes need that as their reading.
"""

from functools import cache
from pathlib import Path

ROMAJI_TSV = Path("third_party/mozc/romanji-hiragana.tsv")

# Mozc keeps "." right after an ASCII letter or digit (6c40.2, 6c4b.0)
# instead of turning it into "。" as the table says (6c4a.0 -> 6c4あ。0).
_DECIMAL_POINT = "."


@cache
def _rules() -> tuple[dict[str, tuple[str, str]], frozenset[str]]:
    rules: dict[str, tuple[str, str]] = {}
    for line in ROMAJI_TSV.read_text(encoding="utf-8").splitlines():
        fields = line.split("\t")
        if len(fields) >= 2 and fields[0]:
            rules[fields[0]] = (fields[1], fields[2] if len(fields) > 2 else "")
    prefixes = frozenset(key[:i] for key in rules for i in range(1, len(key)))
    return rules, prefixes


def typed_key(text: str) -> str:
    """Convert keystrokes to the reading Mozc composes from them."""
    rules, prefixes = _rules()
    out: list[str] = []
    pending = ""

    def flush() -> None:
        nonlocal pending
        out.append(rules[pending][0] if pending in rules else pending)
        pending = ""

    for c in text:
        while True:
            s = pending + c
            if s == _DECIMAL_POINT and out and out[-1][-1:].isascii():
                out.append(c)
            elif s in prefixes:  # wait for more input (also for "n" before "a")
                pending = s
            elif s in rules:
                output, pending = rules[s]
                out.append(output)
            elif pending:
                flush()
                continue  # retry c on its own
            else:
                out.append(c)
            break
    if pending:
        flush()
    return "".join(out)
