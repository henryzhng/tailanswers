"""An interrupted worker must not lose finished responses: they are cached, and a re-run
sends only the rest. Uses a fake worker, so no GPU is needed."""

import json
import subprocess

import pytest

from rarebench import llm


def fake_worker(fail_after: int | None):
    def run(command, cwd, env, **kwargs):
        requests_path = command[command.index("--requests") + 1]
        out_path = command[command.index("--out") + 1]
        rows = [json.loads(line) for line in open(requests_path)]
        with open(out_path, "a") as out:
            for i, row in enumerate(rows):
                if fail_after is not None and i == fail_after:
                    out.write('{"key": "cut-off-li')  # a line interrupted mid-write
                    return subprocess.CompletedProcess(command, returncode=-9)
                response = {"text": "echo " + row["request"]["messages"][0]["content"], "finish_reason": "stop",
                            "prompt_tokens": 1, "completion_tokens": 1}
                out.write(json.dumps({"key": row["key"], "response": response}) + "\n")
        return subprocess.CompletedProcess(command, returncode=0)
    return run


def test_partial_results_are_cached_and_resumed(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(llm, "CACHE_DB", tmp_path / "cache.sqlite")
    monkeypatch.setattr(llm, "TMP_DIR", tmp_path / "tmp")
    monkeypatch.setattr(llm, "_gpu_memory_used_mib", lambda: 0)  # no real GPU involved
    requests = [{"messages": [{"role": "user", "content": f"q{i}"}]} for i in range(5)]

    monkeypatch.setattr(llm.subprocess, "run", fake_worker(fail_after=3))
    with pytest.raises(RuntimeError, match="3 of 5"):
        llm.run_requests("qwen", requests, stage="test")

    sent = []

    def counting_worker(command, cwd, env, **kwargs):
        sent.extend(json.loads(line)["key"] for line in open(command[command.index("--requests") + 1]))
        return fake_worker(fail_after=None)(command, cwd, env)

    monkeypatch.setattr(llm.subprocess, "run", counting_worker)
    responses = llm.run_requests("qwen", requests, stage="test")
    assert len(sent) == 2  # only the two unfinished requests were re-sent
    assert [r["text"] for r in responses] == [f"echo q{i}" for i in range(5)]
    assert [r["text"] for r in llm.run_requests("qwen", requests, stage="test")] == [f"echo q{i}" for i in range(5)]
