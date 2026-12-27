"""One-shot vLLM worker: load one model, answer a JSONL batch of chat requests, exit.

Called by rarebench.llm.run_requests; not meant to be run by hand.
"""

import argparse
import json
import os
import time

import rarebench  # noqa: F401  (project-local caches)
from rarebench.jsonl import read_jsonl

# Results are appended to the output file after every chunk, so an interrupted batch keeps
# everything finished so far (the caller caches it and only re-sends the rest).
CHUNK_SIZE = 1000
CHUNK_SIZE_THINKING = 500  # thinking requests are slow, so checkpoint them more often


def build_sampling_params(request: dict):
    from vllm import SamplingParams
    from vllm.sampling_params import StructuredOutputsParams

    kwargs = dict(
        temperature=request.get("temperature", 0.0),
        top_p=request.get("top_p", 1.0),
        top_k=request.get("top_k", -1),
        max_tokens=request.get("max_tokens", 512),
        seed=request.get("seed", 0),
    )
    if request.get("presence_penalty") is not None:
        kwargs["presence_penalty"] = request["presence_penalty"]
    if request.get("json_schema") is not None:
        kwargs["structured_outputs"] = StructuredOutputsParams(json=request["json_schema"])
    return SamplingParams(**kwargs)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-spec", required=True)
    parser.add_argument("--requests", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    spec = json.loads(args.model_spec)
    rows = read_jsonl(args.requests)

    from vllm import LLM

    llm = LLM(
        model=spec["hf_id"],
        revision=spec["revision"],
        max_model_len=spec["max_model_len"],
        max_num_seqs=spec["max_num_seqs"],
        gpu_memory_utilization=spec["gpu_memory_utilization"],
        language_model_only=True,  # text only: skip the vision/audio encoders
        seed=0,
    )

    # chat_template_kwargs (e.g. enable_thinking) apply per call, so group requests by them.
    groups: dict[str, list] = {}
    for row in rows:
        template_kwargs = row["request"].get("chat_template_kwargs", {})
        groups.setdefault(json.dumps(template_kwargs, sort_keys=True), []).append(row)

    with open(args.out, "a", encoding="utf-8") as out:
        for template_kwargs_json, group in groups.items():
            chunk_size = CHUNK_SIZE_THINKING if json.loads(template_kwargs_json).get("enable_thinking") else CHUNK_SIZE
            for start in range(0, len(group), chunk_size):
                chunk = group[start:start + chunk_size]
                started = time.time()
                outputs = llm.chat(
                    [row["request"]["messages"] for row in chunk],
                    sampling_params=[build_sampling_params(row["request"]) for row in chunk],
                    chat_template_kwargs=json.loads(template_kwargs_json),
                    use_tqdm=True,
                )
                for row, output in zip(chunk, outputs):
                    completion = output.outputs[0]
                    out.write(json.dumps({
                        "key": row["key"],
                        "response": {
                            "text": completion.text,
                            "finish_reason": completion.finish_reason,
                            "prompt_tokens": len(output.prompt_token_ids),
                            "completion_tokens": len(completion.token_ids),
                        },
                    }) + "\n")
                out.flush()
                os.fsync(out.fileno())
                print(f"[worker] {start + len(chunk)}/{len(group)} requests {template_kwargs_json} "
                      f"(chunk took {time.time() - started:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
