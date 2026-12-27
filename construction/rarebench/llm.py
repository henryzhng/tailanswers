"""Batched LLM calls through vLLM, with a SQLite cache keyed by the full request.

A pipeline process never imports vLLM. For each batch it:
  1. looks every request up in the cache,
  2. writes the cache misses to a JSONL file and runs `python -m rarebench.vllm_worker` once,
     which loads the model, generates all responses, writes them out and exits
     (no server or daemon; GPU memory is released when the worker exits),
  3. stores the new responses in the cache and returns all responses in request order.

A request is a dict: {"messages": [...], "temperature", "top_p", "top_k", "max_tokens", "seed",
"presence_penalty" (optional), "json_schema" (optional, constrains the output),
"chat_template_kwargs" (optional, e.g. {"enable_thinking": false})}.
"""

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
import uuid
from dataclasses import asdict, dataclass

from rarebench.jsonl import write_jsonl_atomic
from rarebench.paths import CACHE_DIR, ELICITATION_ROOT, PROJECT_ROOT, TMP_DIR


@dataclass(frozen=True)
class ModelSpec:
    key: str
    hf_id: str
    revision: str
    family: str
    max_model_len: int = 8192
    max_num_seqs: int = 256  # concurrent sequences per batch step
    gpu_memory_utilization: float = 0.95  # owner-approved cap (95% of the A100)


MODELS = {
    "qwen": ModelSpec(
        key="qwen",
        hf_id="Qwen/Qwen3.8-27B-FP8",
        revision="c3a462cc3d38cf351f3b26cbd763469eeb74ef81",
        family="Qwen (Alibaba)",
        # Linear-attention layers need one state block per running sequence; with the 95% cap
        # there is room for ~100, so stay below that.
        max_num_seqs=96,
    ),
    "gemma": ModelSpec(
        key="gemma",
        hf_id="google/gemma-4-31B-it-qat-w4a16-ct",
        revision="52f3f65bc7a02d555763bc923bd1d9094898219d",
        family="Gemma (Google)",
    ),
}

CACHE_DB = CACHE_DIR / "llm_cache.sqlite"


def request_key(model: ModelSpec, request: dict) -> str:
    payload = {"hf_id": model.hf_id, "revision": model.revision, "request": request}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _open_cache() -> sqlite3.Connection:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(CACHE_DB)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS responses (
               key TEXT PRIMARY KEY, model_key TEXT, hf_id TEXT, revision TEXT,
               stage TEXT, request TEXT, response TEXT, created_at TEXT)"""
    )
    return conn


def run_requests(model_key: str, requests: list[dict], stage: str, log_path=None) -> list[dict]:
    """Return one response dict per request: text, finish_reason, token counts, cached flag."""
    model = MODELS[model_key]
    keys = [request_key(model, r) for r in requests]
    conn = _open_cache()
    cached = {}
    for key in set(keys):
        row = conn.execute("SELECT response FROM responses WHERE key = ?", (key,)).fetchone()
        if row:
            cached[key] = json.loads(row[0])

    missing = {}
    for key, request in zip(keys, requests):
        if key not in cached and key not in missing:
            missing[key] = request

    if missing:
        print(f"[llm] {stage}: {len(missing)} new requests for {model.hf_id} "
              f"({len(requests) - len(missing)} cached)", flush=True)
        started = time.time()
        new_responses, returncode = _run_worker(model, list(missing.items()))
        elapsed = time.time() - started
        now = time.strftime("%Y-%m-%dT%H:%M:%S")
        with conn:
            for key, response in new_responses.items():
                conn.execute(
                    "INSERT OR REPLACE INTO responses VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (key, model.key, model.hf_id, model.revision, stage,
                     json.dumps(missing[key]), json.dumps(response), now),
                )
                cached[key] = response
        if log_path is not None:
            _log_batch(log_path, model, stage, list(new_responses.values()), elapsed)
        if returncode != 0 or len(new_responses) < len(missing):
            conn.close()
            raise RuntimeError(f"worker for {model.hf_id} exited with code {returncode} after "
                               f"{len(new_responses)} of {len(missing)} requests; finished ones are "
                               "cached, so re-running resumes from there")
    conn.close()

    results = []
    for key in keys:
        response = dict(cached[key])
        response["cache_key"] = key
        results.append(response)
    return results


GPU_BUSY_MIB = 2000  # more GPU memory than this in use means another job (e.g. the V1 build) owns the GPU


def _gpu_memory_used_mib() -> int | None:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, check=True).stdout
        return int(out.split()[0])
    except (OSError, subprocess.CalledProcessError, ValueError, IndexError):
        return None


def _run_worker(model: ModelSpec, keyed_requests: list[tuple[str, dict]]) -> tuple[dict[str, dict], int]:
    """Run one worker. Returns the responses it finished (possibly partial) and its exit code."""
    # A previous worker's engine can take a few seconds to release memory after it exits, so wait a
    # little before concluding that another job owns the GPU.
    for _ in range(24):
        used = _gpu_memory_used_mib()
        if used is None or used <= GPU_BUSY_MIB:
            break
        time.sleep(5)
    else:
        raise RuntimeError(f"the GPU has had {used} MiB in use by another job for 2 minutes (is the V1 build "
                           "running? see data/runs/v1_status.txt); try again when it is free")
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    batch_id = uuid.uuid4().hex[:12]
    in_path = TMP_DIR / f"llm_batch_{batch_id}_in.jsonl"
    out_path = TMP_DIR / f"llm_batch_{batch_id}_out.jsonl"
    write_jsonl_atomic(in_path, [{"key": k, "request": r} for k, r in keyed_requests])

    env = dict(os.environ)
    # Libraries (vLLM, FlashInfer, Triton) write some caches under ~. A process that did not source env.sh may run
    # with the real HOME, so the worker always gets the project-local one.
    env["HOME"] = str(PROJECT_ROOT / ".home")
    (PROJECT_ROOT / ".home").mkdir(exist_ok=True)
    command = [sys.executable, "-m", "rarebench.vllm_worker",
               "--model-spec", json.dumps(asdict(model)),
               "--requests", str(in_path), "--out", str(out_path)]
    returncode = subprocess.run(command, cwd=ELICITATION_ROOT, env=env).returncode  # worker output -> console

    responses = {}
    if out_path.exists():
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:  # a line cut off by an interruption
                    continue
                responses[row["key"]] = row["response"]
        out_path.unlink()
    in_path.unlink()
    return responses, returncode


def _log_batch(log_path, model: ModelSpec, stage: str, responses: list[dict], seconds: float) -> None:
    record = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "stage": stage,
        "model": model.hf_id,
        "revision": model.revision,
        "requests": len(responses),
        "prompt_tokens": sum(r["prompt_tokens"] for r in responses),
        "completion_tokens": sum(r["completion_tokens"] for r in responses),
        "wall_seconds": round(seconds, 1),  # includes model load; GPU time is the only cost here
    }
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


# ---------------------------------------------------------------- output parsing

def extract_json(text: str):
    """Parse a JSON object or array from model output.

    Tries the whole text first, then the LAST parseable JSON value in it (models that think
    before answering put the answer at the end). Returns None when nothing parses.
    """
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
