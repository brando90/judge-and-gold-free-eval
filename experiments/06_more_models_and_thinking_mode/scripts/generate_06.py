#!/usr/bin/env python3
"""Experiment 06 generation (local vLLM, no paid API). Same sampler and prompt as experiments 03-05
(temperature 1.0, top_p 0.95, seed 0, boxed-answer prompt), plus a thinking mode.

    CUDA_VISIBLE_DEVICES=0 python3 generate_06.py --model <hf id or snapshot dir> --name Qwen/Qwen3.5-9B \
        --bench math500 --tasks ~/jfe06/bon_math_tasks.jsonl --n 16 --out ~/jfe06/gen
    CUDA_VISIBLE_DEVICES=1 python3 generate_06.py ... --mode think --limit 200 --n 8 --max-tokens 8192 --max-model-len 10240

--mode nonthink (default): Qwen3/Qwen3.5 chat templates with enable_thinking=False, max_tokens 1024 (as exp 03-05).
--mode think: enable_thinking=True (Qwen3 only), max_tokens and max_model_len given on the command line.
--limit K: the first K problems of the task file (task-file order). --tp: tensor parallel size.
Writes <out>/<bench>__<name with / as __>[__think].jsonl, one row per problem (problem_id, model, samples, finish, gold, answer).
Resumes: problems already in the file are skipped. Spawn-safe (main guard), as Qwen3.5 needs.
"""
import argparse, json, os


def prompt_of(problem):
    return ("Solve the following math problem. Show your reasoning step by step, "
            "then give the final answer in \\boxed{}.\n\n" + problem)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--name", default=None)
    ap.add_argument("--bench", required=True, choices=["math500", "gsm8k"])
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--mode", default="nonthink", choices=["nonthink", "think"])
    ap.add_argument("--n", type=int, default=16)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-tokens", type=int, default=1024)
    ap.add_argument("--max-model-len", type=int, default=4096)
    ap.add_argument("--util", type=float, default=0.4)
    ap.add_argument("--tp", type=int, default=1)
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--out", default="gen")
    a = ap.parse_args()
    name = a.name or a.model
    os.makedirs(a.out, exist_ok=True)
    out = f"{a.out}/{a.bench}__{name.replace('/', '__')}{'__think' if a.mode == 'think' else ''}.jsonl"
    tasks = [json.loads(l) for l in open(a.tasks)]
    if a.limit:
        tasks = tasks[:a.limit]
    done = set()
    if os.path.exists(out):
        for l in open(out):
            try:
                done.add(str(json.loads(l)["problem_id"]))
            except Exception:
                pass
    todo = [t for t in tasks if str(t["problem_id"]) not in done]
    print(f"[gen] {name} {a.bench} {a.mode}: {len(todo)}/{len(tasks)} problems remaining, n={a.n}", flush=True)
    if not todo:
        return
    from transformers import AutoTokenizer
    from vllm import LLM, SamplingParams
    tok = AutoTokenizer.from_pretrained(a.model)
    kw = {}
    if "Qwen3" in name:
        kw["enable_thinking"] = a.mode == "think"
    prompts = [tok.apply_chat_template([{"role": "user", "content": prompt_of(t["problem"])}], tokenize=False,
                                       add_generation_prompt=True, **kw) for t in todo]
    llm = LLM(model=a.model, dtype="bfloat16", tensor_parallel_size=a.tp, gpu_memory_utilization=a.util,
              max_model_len=a.max_model_len)
    sp = SamplingParams(n=a.n, max_tokens=a.max_tokens, temperature=1.0, top_p=0.95, seed=0)
    with open(out, "a") as f:
        for i in range(0, len(todo), a.batch):
            outs = llm.generate(prompts[i:i + a.batch], sp)
            for t, o in zip(todo[i:i + a.batch], outs):
                f.write(json.dumps(dict(problem_id=t["problem_id"], model=name, samples=[c.text for c in o.outputs],
                                        finish=[c.finish_reason for c in o.outputs], answer=t.get("answer"),
                                        gold=t.get("gold"), level=t.get("level"), subject=t.get("subject")),
                                   ensure_ascii=False) + "\n")
            f.flush()
            print(f"[gen] {min(i + a.batch, len(todo))}/{len(todo)}", flush=True)
    print("[gen done]", out, flush=True)


if __name__ == "__main__":
    main()
