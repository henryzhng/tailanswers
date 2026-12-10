"""TailAnswers evaluation for the v1.0 dataset."""

import os
from pathlib import Path

def cache_dir() -> Path:
    return Path(os.environ.get("TAILANSWERS_CACHE_DIR", ".cache/tailanswers")).expanduser().resolve()
