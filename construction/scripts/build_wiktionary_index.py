"""Build the local English-noun index from the pinned Wiktionary download.

Run (from the project root, after `source elicitation/construction/env.sh`). The input is downloaded data,
so Python runs isolated (-I):
    python -I elicitation/construction/scripts/build_wiktionary_index.py

Writes the git-ignored index next to the download and a tracked manifest with the download's
provenance and the build statistics.
"""

import hashlib
import time

from rarebench.jsonl import write_json_atomic
from rarebench.paths import DATA_DIR
from rarebench.wiktionary import DOWNLOAD, INDEX_DB, SNAPSHOT, SOURCE, build_index


def sha256(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    started = time.time()
    stats = build_index()
    manifest = {
        "source": SOURCE,
        "snapshot": SNAPSHOT,
        "url": "https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz",
        "enwiktionary_dump_date": "2026-10-01",
        "server_last_modified": "Fri, 30 Oct 2026 20:48:24 GMT",
        "downloaded": "2026-12-08",
        "download_bytes": DOWNLOAD.stat().st_size,
        "download_sha256": sha256(DOWNLOAD),
        "license": "CC BY-SA 4.0 and GFDL (Wiktionary content); extracted with wiktextract",
        "index_file": str(INDEX_DB.relative_to(INDEX_DB.parents[3])),
        "index_contents": "English (lang_code en) single-word ASCII entries with pos noun or name",
        "build_stats": stats,
        "build_seconds": round(time.time() - started),
    }
    write_json_atomic(DATA_DIR / "reference" / "wiktionary_manifest.json", manifest)
    print(manifest)


if __name__ == "__main__":
    main()
