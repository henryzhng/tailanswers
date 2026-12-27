# Source this file before running any project command:
#     source elicitation/construction/env.sh
#
# It keeps every cache, download, temp file and tool config inside the project root,
# as required by ../../important.md. HOME is redirected too, because some libraries
# (vLLM, FlashInfer, Triton, Jupyter) write under ~ without an override variable.
# That only affects the shell that sources this file.

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export PROJECT_ROOT
export ELICITATION_ROOT="$PROJECT_ROOT/elicitation/construction"

export HOME="$PROJECT_ROOT/.home"
export TMPDIR="$PROJECT_ROOT/.tmp"
export XDG_CACHE_HOME="$PROJECT_ROOT/.cache"
export XDG_CONFIG_HOME="$PROJECT_ROOT/.cache/config"
export XDG_DATA_HOME="$PROJECT_ROOT/.cache/data"
export PIP_CACHE_DIR="$PROJECT_ROOT/.cache/pip"
export HF_HOME="$PROJECT_ROOT/.cache/huggingface"
export NLTK_DATA="$PROJECT_ROOT/.cache/nltk_data"
export VLLM_CACHE_ROOT="$PROJECT_ROOT/.cache/vllm"
export VLLM_CONFIG_ROOT="$PROJECT_ROOT/.cache/vllm_config"
export TRITON_CACHE_DIR="$PROJECT_ROOT/.cache/triton"
export TORCHINDUCTOR_CACHE_DIR="$PROJECT_ROOT/.cache/torchinductor"
export TORCH_HOME="$PROJECT_ROOT/.cache/torch"
export CUDA_CACHE_PATH="$PROJECT_ROOT/.cache/nv_compute"

# Never use the user-site packages, and never phone home.
export PYTHONNOUSERSITE=1
export VLLM_NO_USAGE_STATS=1
export DO_NOT_TRACK=1
export HF_HUB_DISABLE_TELEMETRY=1

mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME"

if [ -f "$PROJECT_ROOT/.venv/bin/activate" ]; then
    # shellcheck disable=SC1091
    source "$PROJECT_ROOT/.venv/bin/activate"
fi
