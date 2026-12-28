"""Package the generated dictionaries for distribution."""

import gzip
import hashlib
import io
import subprocess
import sys
import tarfile
from importlib.metadata import version
from pathlib import Path

from icd11_mozc import config
from icd11_mozc.dictionary import SYSTEM_DIR, USER_DIR, USER_FILES, load_terms

TEMPLATES = Path("dist-templates")
DIST_DIR = Path("build/dist")
DEFAULT_ID_DEF = Path("data/mozc/id.def")
MOZC_COMMIT = Path("data/mozc-commit")  # the commit DEFAULT_ID_DEF is from
SYSTEM_FILES = ["dictionary_icd11.txt", "usage_dict_icd11.txt"]


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def main(id_def: Path) -> None:
    ver = version("icd11-mozc")
    commit = git("describe", "--always", "--dirty", "--abbrev=12")
    if commit.endswith("-dirty"):
        print("warning: the working tree has uncommitted changes", file=sys.stderr)
    # Timestamp of the archive members: the commit time, so that the same
    # commit always gives the same archive.
    mtime = int(git("log", "-1", "--format=%ct"))

    pos_id = (SYSTEM_DIR / SYSTEM_FILES[0]).read_text(encoding="utf-8").split("\t")[1]
    mozc_commit = MOZC_COMMIT.read_text(encoding="utf-8").strip()
    mozc_url = f"https://github.com/google/mozc/blob/{mozc_commit}/src/data"
    if id_def.resolve() == DEFAULT_ID_DEF.resolve():
        id_def_desc = (
            f"upstream Mozc（ビルド時点の最新コミット {mozc_commit[:12]}）の"
            f"[id.def]({mozc_url}/dictionary_oss/id.def)"
        )
    else:
        id_def_desc = f"`{id_def}`"
    user_files = [f for f in USER_FILES.values() if (USER_DIR / f).exists()]
    index_row = (
        "| `icd11-index.txt` | 索引用語（旧称・同義語など） |\n"
        if "icd11-index.txt" in user_files
        else ""
    )
    cfg = config.load()
    sample = next(t for t in load_terms() if t.kind == "category")
    comment_examples = (
        f"{sample.title_ja} → `{sample.format(cfg.comment_title)}`、"
        f"{sample.title_en} → `{sample.format(cfg.comment_english)}`"
    )
    uppercase_note = (
        "英字で始まるコード（`HA60` など）は大文字で打つとサジェストから"
        "選べますが、出ないこともあるので小文字での変換が確実です。"
        if cfg.code_uppercase
        else ""
    )

    root = f"icd11-mozc-{ver}"
    members: dict[str, bytes] = {
        "README.md": (TEMPLATES / "README.md")
        .read_text(encoding="utf-8")
        .format(
            version=ver,
            source=f"icd11-mozc {commit}",
            index_row=index_row,
            comment_examples=comment_examples,
            uppercase_note=uppercase_note,
            id_def=id_def_desc,
            pos=cfg.system_pos,
            pos_id=pos_id,
        )
        .encode(),
        "NOTICE.md": (TEMPLATES / "NOTICE.md")
        .read_text(encoding="utf-8")
        .format(mozc_commit=mozc_commit, mozc_url=mozc_url)
        .encode(),
    }
    for f in user_files:
        members[f"user/{f}"] = (USER_DIR / f).read_bytes()
    for f in SYSTEM_FILES:
        members[f"mozc/{f}"] = (SYSTEM_DIR / f).read_bytes()
    members["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n"
        for name, data in sorted(members.items())
    ).encode()

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    archive = DIST_DIR / f"{root}.tar.gz"
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name, data in sorted(members.items()):
            info = tarfile.TarInfo(f"{root}/{name}")
            info.size = len(data)
            info.mtime = mtime
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
    with (
        archive.open("wb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", mtime=mtime) as gz,
    ):
        gz.write(buf.getvalue())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (DIST_DIR / f"{root}.tar.gz.sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="utf-8"
    )
    print(f"wrote {archive} ({len(members)} files, sha256 {digest[:16]}…)")
