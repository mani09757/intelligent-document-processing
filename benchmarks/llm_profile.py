"""Profile llama.cpp on this machine: where does answer latency go?

Every configuration uses the SAME prompt and the same output length, so the
numbers are comparable. Reports prompt-processing speed (prefill), generation
speed (decode) and time to first token. Usage:
    python benchmarks/llm_profile.py
"""
import json
import os
import statistics
import time
from pathlib import Path

from llama_cpp import Llama

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "data" / "models" / "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"

PASSAGE = (
    "[{n}] (northwind_annual_report.pdf, page {n})\nGroup revenue rose 12.1% to 412.6 million pounds, driven by new "
    "wind capacity in Scotland and a full year of battery storage. Operating profit increased to 58.3 million. "
    "The Board recommends a final dividend of 4.2 pence per share. Net debt at year end was 187.0 million, "
    "representing leverage of 2.1 times EBITDA. Our banking covenant limits leverage to 3.5 times EBITDA.\n\n"
)
SYSTEM = "You answer questions using only the numbered context passages. If they do not contain the answer, reply NOT_FOUND."


def prompt_with_tokens(llm: Llama, target_tokens: int) -> str:
    text, n = "", 1
    while len(llm.tokenize(text.encode())) < target_tokens:
        text += PASSAGE.format(n=n)
        n += 1
    return f"Context passages:\n\n{text}Question: What leverage does the banking covenant allow?"


def run(threads: int, context_tokens: int, output_tokens: int = 40, repeats: int = 3) -> dict:
    llm = Llama(model_path=str(MODEL), n_ctx=2048, n_threads=threads, n_threads_batch=threads, n_batch=512, verbose=False)
    prompt = prompt_with_tokens(llm, context_tokens)
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    ttfts, totals, gen_speeds = [], [], []
    for _ in range(repeats):
        llm.reset()  # measure a cold prompt each time (different questions in practice)
        start = time.perf_counter()
        first = None
        produced = 0
        for part in llm.create_chat_completion(messages=messages, max_tokens=output_tokens, temperature=0,
                                               stream=True):
            if part["choices"][0]["delta"].get("content"):
                produced += 1
                if first is None:
                    first = time.perf_counter()
        end = time.perf_counter()
        ttfts.append(first - start)
        totals.append(end - start)
        gen_speeds.append((produced - 1) / max(end - first, 1e-6))
    n_prompt = len(llm.tokenize(prompt.encode()))
    del llm
    ttft = statistics.median(ttfts)
    return {"threads": threads, "prompt_tokens": n_prompt, "ttft_s": round(ttft, 2),
            "prefill_tok_per_s": round(n_prompt / ttft, 1), "decode_tok_per_s": round(statistics.median(gen_speeds), 1),
            "total_s_for_40_tokens": round(statistics.median(totals), 2)}


if __name__ == "__main__":
    results = []
    for threads in (4, 6, 8, 12):
        results.append(run(threads, 900))
        print(results[-1], flush=True)
    best = min(results, key=lambda r: r["total_s_for_40_tokens"])["threads"]
    for tokens in (400, 1400):
        results.append(run(best, tokens))
        print(results[-1], flush=True)
    out = ROOT / "benchmarks" / "results" / "llm_profile.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"cpu_count": os.cpu_count(), "results": results}, indent=2))
