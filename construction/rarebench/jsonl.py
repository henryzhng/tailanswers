"""Small JSONL helpers. Important outputs are written atomically (temp file, then rename)."""

import gzip
import json
import os
import tempfile
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        # The published labels exceed GitHub's file size limit before compression.
        path = path.with_suffix(path.suffix + ".gz")
        if not path.exists():
            return []
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _apply_umask(file_name: str) -> None:
    """mkstemp creates private (0600) files; give the final file normal permissions."""
    umask = os.umask(0)
    os.umask(umask)
    os.chmod(file_name, 0o666 & ~umask)


def write_jsonl_atomic(path: Path, records: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    _apply_umask(tmp_name)
    os.replace(tmp_name, path)


def write_json_atomic(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    _apply_umask(tmp_name)
    os.replace(tmp_name, path)


def read_json(path: Path):
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f)
