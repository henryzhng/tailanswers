"""Project paths, and project-local cache locations for the libraries rarebench imports.

Scripts are run after `source elicitation/construction/env.sh`, which sets the same variables. A process that never sourced it
(e.g. an IDE test runner) still gets them as defaults when it imports `rarebench`.
"""

import os
from pathlib import Path

ELICITATION_ROOT = Path(__file__).resolve().parents[1]  # elicitation/construction
PROJECT_ROOT = ELICITATION_ROOT.parents[1]

TAXONOMY_DIR = ELICITATION_ROOT / "taxonomy"
PROMPTS_DIR = ELICITATION_ROOT / "prompts"
DATA_DIR = ELICITATION_ROOT / "data"
RUNS_DIR = DATA_DIR / "runs"
CACHE_DIR = DATA_DIR / "cache"
REPORTS_DIR = ELICITATION_ROOT / "reports"
TMP_DIR = PROJECT_ROOT / ".tmp"

_LOCAL_CACHE_VARS = {
    "HF_HOME": ".cache/huggingface",
    "NLTK_DATA": ".cache/nltk_data",
    "VLLM_CACHE_ROOT": ".cache/vllm",
    "VLLM_CONFIG_ROOT": ".cache/vllm_config",
    "TRITON_CACHE_DIR": ".cache/triton",
    "TORCHINDUCTOR_CACHE_DIR": ".cache/torchinductor",
    "TORCH_HOME": ".cache/torch",
    "CUDA_CACHE_PATH": ".cache/nv_compute",
    "XDG_CACHE_HOME": ".cache",
    "TMPDIR": ".tmp",
}


def use_project_local_caches() -> None:
    for name, relative_path in _LOCAL_CACHE_VARS.items():
        os.environ.setdefault(name, str(PROJECT_ROOT / relative_path))
    os.environ.setdefault("VLLM_NO_USAGE_STATS", "1")
    os.environ.setdefault("DO_NOT_TRACK", "1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
