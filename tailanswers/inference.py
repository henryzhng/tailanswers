"""Batched model inference and request caching."""

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from tailanswers import cache_dir


@dataclass(frozen=True)
class ModelSpec:
    hf_id: str
    revision: str
    max_model_len: int = 8192
    max_num_seqs: int = 256
    gpu_memory_utilization: float = 0.95


MODELS = {
    "qwen": ModelSpec(
        hf_id="Qwen/Qwen3.8-27B-FP8",
        revision="c3a462cc3d38cf351f3b26cbd763469eeb74ef81",
        # Qwen allocates state for each active sequence.
        max_num_seqs=96,
    ),
    "gemma": ModelSpec(
        hf_id="google/gemma-4-31B-it-qat-w4a16-ct",
        revision="52f3f65bc7a02d555763bc923bd1d9094898219d",
    ),
}

def request_key(model: ModelSpec, request: dict) -> str:
    payload = {"hf_id": model.hf_id, "revision": model.revision, "request": request}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _open_cache() -> sqlite3.Connection:
    cache = cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(cache / "inference.sqlite")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS responses (
               key TEXT PRIMARY KEY, model_key TEXT, hf_id TEXT, revision TEXT,
               stage TEXT, request TEXT, response TEXT, created_at TEXT)"""
    )
    return conn


def run_requests(model_key: str, requests: list[dict], stage: str) -> list[dict]:
    """Return cached or newly generated responses in request order."""
    model = MODELS[model_key]
    keys = [request_key(model, r) for r in requests]
    cached = {}
    missing = {}
    with closing(_open_cache()) as conn:
        for key, request in dict(zip(keys, requests)).items():
            row = conn.execute("SELECT response FROM responses WHERE key = ?", (key,)).fetchone()
            if row:
                cached[key] = json.loads(row[0])
            else:
                missing[key] = request

        if missing:
            print(f"[llm] {stage}: {len(missing)} new requests for {model.hf_id}", file=sys.stderr, flush=True)
            new_responses, returncode = _run_worker(model_key, list(missing.items()))
            now = time.strftime("%Y-%m-%dT%H:%M:%S")
            with conn:
                conn.executemany(
                    "INSERT OR REPLACE INTO responses VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    ((key, model_key, model.hf_id, model.revision, stage,
                      json.dumps(missing[key]), json.dumps(response), now)
                     for key, response in new_responses.items()),
                )
            if returncode or len(new_responses) != len(missing):
                raise RuntimeError(f"Worker for {model.hf_id} exited with code {returncode} after "
                                   f"{len(new_responses)} of {len(missing)} requests. "
                                   "Rerun to resume from cached responses.")
            cached.update(new_responses)
    return [{**cached[key], "cache_key": key} for key in keys]


GPU_BUSY_MIB = 2000


def _gpu_memory_used_mib() -> int | None:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, check=True).stdout
        return int(out.split()[0])
    except (OSError, subprocess.CalledProcessError, ValueError, IndexError):
        return None


def _run_worker(model_key: str, keyed_requests: list[tuple[str, dict]]) -> tuple[dict[str, dict], int]:
    # Allow the preceding worker to release its GPU memory.
    for _ in range(24):
        used = _gpu_memory_used_mib()
        if used is None or used <= GPU_BUSY_MIB:
            break
        time.sleep(5)
    else:
        raise RuntimeError(f"The GPU still has {used} MiB allocated after two minutes")
    cache = cache_dir()
    env = dict(os.environ)
    for name, subdirectory in {
        "HF_HOME": "huggingface",
        "VLLM_CACHE_ROOT": "vllm",
        "VLLM_CONFIG_ROOT": "vllm_config",
        "TORCH_HOME": "torch",
        "TRITON_CACHE_DIR": "triton",
    }.items():
        env.setdefault(name, str(cache / subdirectory))
    env.setdefault("VLLM_NO_USAGE_STATS", "1")
    responses = {}
    with tempfile.TemporaryDirectory(dir=cache) as batch_dir:
        in_path = Path(batch_dir) / "requests.jsonl"
        out_path = Path(batch_dir) / "responses.jsonl"
        with in_path.open("w", encoding="utf-8") as stream:
            for key, request in keyed_requests:
                stream.write(json.dumps({"key": key, "request": request}) + "\n")
        command = [sys.executable, "-m", "tailanswers.inference",
                   "--model", model_key,
                   "--requests", str(in_path), "--out", str(out_path)]
        returncode = subprocess.run(command, env=env, stdout=sys.stderr).returncode
        if out_path.exists():
            with out_path.open(encoding="utf-8") as f:
                for line in f:
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    responses[row["key"]] = row["response"]
    return responses, returncode


def extract_json(text: str):
    """Read the last JSON value if the model emits surrounding text."""
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`").removeprefix("json").strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder()
    last = None
    position = 0
    while position < len(text):
        starts = [i for i in (text.find("{", position), text.find("[", position)) if i != -1]
        if not starts:
            break
        start = min(starts)
        try:
            value, end = decoder.raw_decode(text, start)
            last = value
            position = end
        except json.JSONDecodeError:
            position = start + 1
    return last


# vLLM worker

# Flush each chunk so completed responses survive an interruption.
CHUNK_SIZE = 1000
CHUNK_SIZE_THINKING = 500


def build_sampling_params(request: dict):
    from vllm import SamplingParams
    from vllm.sampling_params import StructuredOutputsParams

    kwargs = dict(
        temperature=request["temperature"],
        top_p=request.get("top_p", 1.0),
        top_k=-1,
        max_tokens=request["max_tokens"],
        seed=request["seed"],
    )
    if request.get("json_schema") is not None:
        kwargs["structured_outputs"] = StructuredOutputsParams(json=request["json_schema"])
    return SamplingParams(**kwargs)


def _worker_main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--requests", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    spec = MODELS[args.model]
    with args.requests.open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]

    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("Judging new answers requires a CUDA GPU.")

    from vllm import LLM

    llm = LLM(
        model=spec.hf_id,
        revision=spec.revision,
        max_model_len=spec.max_model_len,
        max_num_seqs=spec.max_num_seqs,
        gpu_memory_utilization=spec.gpu_memory_utilization,
        language_model_only=True,
        seed=0,
    )

    # vLLM applies chat template options to the batch.
    groups: dict[str, list] = {}
    for row in rows:
        template_kwargs = row["request"].get("chat_template_kwargs", {})
        groups.setdefault(json.dumps(template_kwargs, sort_keys=True), []).append(row)

    with args.out.open("w", encoding="utf-8") as out:
        for template_kwargs_json, group in groups.items():
            template_kwargs = json.loads(template_kwargs_json)
            chunk_size = CHUNK_SIZE_THINKING if template_kwargs.get("enable_thinking") else CHUNK_SIZE
            for start in range(0, len(group), chunk_size):
                chunk = group[start:start + chunk_size]
                started = time.time()
                outputs = llm.chat(
                    [row["request"]["messages"] for row in chunk],
                    sampling_params=[build_sampling_params(row["request"]) for row in chunk],
                    chat_template_kwargs=template_kwargs,
                    use_tqdm=True,
                )
                for row, output in zip(chunk, outputs, strict=True):
                    completion = output.outputs[0]
                    out.write(json.dumps({
                        "key": row["key"],
                        "response": {
                            "text": completion.text,
                            "finish_reason": completion.finish_reason,
                        },
                    }) + "\n")
                out.flush()
                os.fsync(out.fileno())
                print(f"[worker] {start + len(chunk)}/{len(group)} requests {template_kwargs_json} "
                      f"(chunk took {time.time() - started:.0f}s)", flush=True)


if __name__ == "__main__":
    _worker_main()
