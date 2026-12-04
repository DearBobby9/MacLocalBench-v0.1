#!/usr/bin/env python3
"""Measure how much memory each model's engine uses as the conversation grows.

For each model: start its server (same flags as the task runs), record the idle footprint after
loading, then send one conversation that grows through 4K, 8K, 16K, ... tokens up to the model's
context limit. Each step extends the previous prompt, allowing engines with prefix caching to reuse
it. The engine process is sampled
the whole time; a step stops the model's series if the engine dies or the footprint passes CAP_GIB.

Output: runs/<name>/<model id>.json and runs/<name>/summary.json
"""

import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from mlb.__main__ import file_sha  # noqa: E402
from mlb.memory import Sampler  # noqa: E402
from run_models import PORT, engine_version, model_dir, served_name, start_server, stop_server  # noqa: E402

STEPS = [4096, 8192, 16384, 32768, 65536, 131072]
CAP_GIB = 52  # leave room for the OS on a 64 GB machine
WORDS = ("garden letter morning river window station kitchen budget invoice receipt calendar meeting neighbor "
         "school library weekend holiday repair laundry grocery printer battery charger ticket museum bakery "
         "doctor dentist pharmacy apartment lease deposit transfer package delivery").split()


def max_context(path):
    cfg = json.loads((path / "config.json").read_text())
    for c in (cfg, cfg.get("text_config") or {}, cfg.get("llm_config") or {}):
        for key in ("max_position_embeddings", "max_seq_len", "seq_length", "model_max_length"):
            if isinstance(c.get(key), int):
                return c[key]
    return 32768


def filler(n_words, seed):
    rng = random.Random(seed)
    lines = []
    for i in range(0, n_words, 12):
        lines.append(f"Note {i // 12 + 1}: " + " ".join(rng.choice(WORDS) for _ in range(12)) + ".")
    return "\n".join(lines)


def ask(text, name="default_model", port=PORT, timeout=1800):
    body = {"model": name, "max_tokens": 16, "temperature": 0.0,
            "messages": [{"role": "user", "content": text + "\n\nReply with the single word OK."}]}
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    data = json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    return data.get("usage", {}).get("prompt_tokens"), round(time.monotonic() - t0, 2)


def profile(m, out, steps):
    path = model_dir(m)
    limit = max_context(path)
    name = served_name(path, m)
    port = m.get("port", PORT)
    result = {"model": m["id"], "repo": m["repo"], "max_context": limit, "steps": []}
    if m.get("revision"):
        result["revision"] = m["revision"]
        result["weights_sha256"] = {filename: file_sha(path / filename) for filename in m.get("weights_sha256", {})}
        result["engine"] = {"name": m.get("engine", "mlx_lm.server"), "version": engine_version(m),
                            "loading_mode": m.get("loading_mode")}
        result["generation"] = {"thinking": "on", "temperature": 0.0, "max_tokens": 16}
    with open(out / f"server-{m['id']}.log", "a") as lf:
        proc, ready = start_server(path, lf, m)
        try:
            if not ready:
                result["error"] = "load failed"
                return result
            sampler = Sampler(proc.pid).start()
            sampler.mark("idle")
            time.sleep(3)
            result["idle"] = sampler.summary("idle")
            # Calibrate words per token on a short prompt, then grow one conversation step by step.
            # Two sizes, so a long built-in system prompt in the chat template does not skew the rate.
            short, _ = ask(filler(600, 0), name, port)
            long_, _ = ask(filler(2400, 0), name, port)
            words_per_token = 1800 / max((long_ or 0) - (short or 0), 1)
            text = ""
            for target in [s for s in steps if s <= limit]:
                need = int((target - 64) * words_per_token) - len(text.split())
                text = text + ("\n" if text else "") + filler(max(need, 0), target)
                key = f"ctx{target}"
                sampler.mark(key)
                try:
                    tokens, seconds = ask(text, name, port)
                    status = "ok"
                except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                    tokens, seconds, status = None, None, f"error: {str(exc)[:200]}"
                time.sleep(1)
                peak = sampler.summary(key) or {}
                step = {"target": target, "prompt_tokens": tokens, "seconds": seconds, "status": status,
                        "peak_footprint_gib": peak.get("peak_footprint_gib"), "peak_rss_gib": peak.get("peak_rss_gib")}
                result["steps"].append(step)
                print(f"  {m['id']} {target}: {status} tokens={tokens} {seconds}s footprint={step['peak_footprint_gib']}", flush=True)
                if status != "ok" or proc.poll() is not None or (step["peak_footprint_gib"] or 0) > CAP_GIB:
                    break
            sampler.stop()
        finally:
            stop_server(proc)
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default=str(ROOT / "configs" / "models-v0.1.json"))
    p.add_argument("--name", default="context-memory-v0.1")
    p.add_argument("--only")
    p.add_argument("--skip")
    p.add_argument("--steps", type=int, nargs="+", default=STEPS)
    a = p.parse_args()
    models = json.loads(Path(a.config).read_text())["models"]
    if a.only:
        models = [m for m in models if m["id"] in a.only.split(",")]
    if a.skip:
        models = [m for m in models if m["id"] not in a.skip.split(",")]
    out = ROOT / "runs" / a.name
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for m in models:
        if (out / f"{m['id']}.json").exists():
            summary[m["id"]] = json.loads((out / f"{m['id']}.json").read_text())
            continue
        print(f"[{time.strftime('%H:%M:%S')}] profile {m['id']}", flush=True)
        r = profile(m, out, sorted(set(a.steps)))
        (out / f"{m['id']}.json").write_text(json.dumps(r, indent=1))
        summary[m["id"]] = r
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(f"[{time.strftime('%H:%M:%S')}] done", flush=True)


if __name__ == "__main__":
    main()
