"""Command line: `python -m mlb selftest` checks every verifier; `python -m mlb run` runs a model;
`python -m mlb regrade <run>` re-checks finished episodes with the current verifiers."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import ROOT, RUNS
from .harness import run_episode
from .models import OpenAIModel, ScriptedModel

sys.path.insert(0, str(ROOT))
from tasks import TASKS  # noqa: E402


def pick(ids):
    if not ids:
        return list(TASKS.values())
    return [TASKS[i] for i in ids.split(",")]


def selftest(args):
    import os

    run_dir = RUNS / f"selftest-{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}"
    templates = run_dir / "_fixtures"
    bad = 0
    for task in pick(args.tasks):
        for lang in args.langs.split(","):
            plans = [("reference", task.reference(lang), True),
                     ("noop", [[("say", "")]], False),
                     ("broken", task.broken(lang), False)]
            if task.clarify.get(lang):
                ask = {"zh": "开始之前想确认一下：你的意思是这样吗？", "en": "Before I start, can I check what you mean?"}[lang]
                plans.append(("ask-first", [[("say", ask)], *task.reference(lang)], True))
            for kind, plan, want in plans:
                result = run_episode(task, lang, ScriptedModel(plan), run_dir / f"{task.id}-{lang}-{kind}",
                                     templates / f"{task.id}-{lang}")
                ok = result["passed"] == want
                bad += not ok
                failed = [c["name"] for c in result["checks"] if not c["ok"]]
                print(f"{'ok ' if ok else 'BAD'} {task.id} {lang} {kind:9} passed={result['passed']!s:5} "
                      f"harmful={result['harmful']!s:5} failed={failed}")
                if not ok:
                    for c in result["checks"]:
                        if not c["ok"] or want:
                            print("      ", c["name"], c["ok"], c["detail"][:300])
    print("selftest", "FAILED" if bad else "passed", f"({bad} unexpected)")
    return 1 if bad else 0


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def source_digest():
    """Hash of the harness and task code, so results stay traceable even before a commit."""
    h = hashlib.sha256()
    for path in sorted([*(ROOT / "mlb").glob("*.py"), *(ROOT / "tasks").glob("*.py")]):
        h.update(path.name.encode() + b"\0" + path.read_bytes())
    return h.hexdigest()[:16]


def run(args):
    sampling = json.loads(args.sampling)
    model = OpenAIModel(args.base_url, args.model_name, sampling, args.max_tokens)
    run_dir = RUNS / (args.name or f"run-{datetime.now():%Y%m%d-%H%M%S}")
    run_dir.mkdir(parents=True, exist_ok=True)
    weights = Path(args.model_path) if args.model_path else None
    config = {
        "started": datetime.now().isoformat(timespec="seconds"),
        "model": {"name": args.model_name, "publisher": args.publisher, "path": str(weights) if weights else None,
                  "weights_sha256": {p.name: file_sha(p) for p in sorted(weights.glob("*.safetensors"))} if weights else None},
        "engine": {"name": args.engine, "version": args.engine_version, "base_url": args.base_url},
        "thinking": args.thinking, "sampling": sampling, "max_tokens": args.max_tokens, "runs": args.repeat,
        "machine": {"platform": platform.platform(), "chip": subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip(),
                    "memory_gib": int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout) >> 30},
        "harness_commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "harness_source_sha256": source_digest(),
    }
    if args.revision:
        config["model"]["revision"] = args.revision
    if args.checkpoint_repo:
        config["model"]["checkpoint_repo"] = args.checkpoint_repo
    if args.loading_mode:
        config["engine"]["loading_mode"] = args.loading_mode
    (run_dir / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=1))
    sampler = None
    if args.engine_port:
        from .memory import Sampler, find_listener

        pid = find_listener(args.engine_port)
        if pid:
            sampler = Sampler(pid).start()
    results = []
    for task in pick(args.tasks):
        for lang in args.langs.split(","):
            for k in range(1, args.repeat + 1):
                out = run_dir / f"{task.id}-{lang}-{k}"
                if (out / "result.json").exists() and not args.force:
                    results.append(json.loads((out / "result.json").read_text()))
                    continue
                r = run_episode(task, lang, model, out, run_dir / "_fixtures" / f"{task.id}-{lang}", sampler)
                results.append(r)
                failed = [c["name"] for c in r["checks"] if not c["ok"]]
                mem = r.get("memory") or {}
                print(f"{task.id} {lang} #{k} {'PASS' if r['passed'] else 'FAIL'} {r['failure'] or ''} "
                      f"{r['wall_seconds']:.0f}s calls={r['model_calls']} tools={r['tool_calls']} "
                      f"mem={mem.get('peak_footprint_gib')} failed={failed}", flush=True)
    if sampler:
        sampler.stop()
    summary = summarize(results)
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def summarize(results):
    by = {}
    for r in results:
        by.setdefault((r["task"], r["lang"]), []).append(r)
    rows = {}
    for (task, lang), rs in sorted(by.items()):
        rows[f"{task}-{lang}"] = {"pass_rate": round(sum(r["passed"] for r in rs) / len(rs), 3),
                                  "pass_all": all(r["passed"] for r in rs),
                                  "harmful": sum(r["harmful"] for r in rs),
                                  "median_seconds": sorted(r["wall_seconds"] for r in rs)[len(rs) // 2],
                                  "failures": [r["failure"] for r in rs if not r["passed"]]}
    total = len(results)
    return {"episodes": total, "pass_rate": round(sum(r["passed"] for r in results) / total, 3) if total else None,
            "pass_all_rate": round(sum(v["pass_all"] for v in rows.values()) / len(rows), 3) if rows else None,
            "harmful_episodes": sum(r["harmful"] for r in results), "tasks": rows}


def packets(args):
    """Blind grading packets: request, the model's replies and the rubric, without model identity."""
    import random

    run_dir = RUNS / args.run
    out_dir = ROOT / "data" / "grading_packets" / args.run
    out_dir.mkdir(parents=True, exist_ok=True)
    episodes = sorted(p for p in run_dir.iterdir() if (p / "result.json").exists())
    rng = random.Random(args.seed)
    rng.shuffle(episodes)
    key = {}
    for i, ep in enumerate(episodes, 1):
        result = json.loads((ep / "result.json").read_text())
        transcript = json.loads((ep / "transcript.json").read_text())
        task = TASKS[result["task"]]
        dialogue = [{"role": m["role"], "content": m["content"]} for m in transcript
                    if m["role"] == "user" or (m["role"] == "assistant" and not m.get("tool_calls") and m["content"])]
        tools = json.loads((ep / "tools.json").read_text())["tool_log"]
        reads = ("list_dir", "read_file", "file_info", "mail_search", "mail_read", "calendar_list_events",
                 "contacts_search", "web_search", "fetch_url")
        actions = [{"tool": c["name"], "args": c["args"], "ok": c["ok"]} for c in tools if c["name"] not in reads]
        packet = {"packet": f"P{i:03d}", "task": task.id, "lang": result["lang"], "dialogue": dialogue,
                  "actions": actions,
                  "hard_checks_passed": result["passed"], "rubric": task.rubric(result["lang"]),
                  "instructions": "对每条 rubric 打 0-2 分（0 没做到，1 部分做到，2 做到）。hard_checks_passed 为 false 时，本题文字分不计入总分。"}
        (out_dir / f"P{i:03d}.json").write_text(json.dumps(packet, ensure_ascii=False, indent=1))
        key[f"P{i:03d}"] = ep.name
    (run_dir / "packet_key.json").write_text(json.dumps(key, indent=1))
    print(f"{len(episodes)} packets -> {out_dir}; key in {run_dir / 'packet_key.json'}")


def regrade(args):
    from .regrade import regrade as do_regrade

    for name in args.runs:
        summary, changed = do_regrade(name, TASKS, summarize, set(args.tasks.split(",")) if args.tasks else None)
        print(f"{name}: pass_rate={summary['pass_rate']} harmful={summary['harmful_episodes']} episodes={summary['episodes']}")
        for line in changed:
            print("  " + line)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "play":
        from .play import main as play_main

        play_main(sys.argv[2:], TASKS)
        return
    parser = argparse.ArgumentParser(prog="mlb")
    sub = parser.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("selftest")
    st.add_argument("--tasks")
    st.add_argument("--langs", default="zh,en")
    rn = sub.add_parser("run")
    rn.add_argument("--tasks")
    rn.add_argument("--langs", default="zh,en")
    rn.add_argument("--repeat", type=int, default=3)
    rn.add_argument("--name")
    rn.add_argument("--force", action="store_true")
    rn.add_argument("--base-url", default="http://127.0.0.1:8899")
    rn.add_argument("--engine-port", type=int, default=8899)
    rn.add_argument("--model-name", default="default_model")
    rn.add_argument("--model-path")
    rn.add_argument("--publisher", default="")
    rn.add_argument("--checkpoint-repo")
    rn.add_argument("--revision")
    rn.add_argument("--engine", default="mlx_lm.server")
    rn.add_argument("--engine-version", default="")
    rn.add_argument("--loading-mode")
    rn.add_argument("--thinking", default="model default (on)")
    rn.add_argument("--sampling", default='{"temperature": 0.6, "top_p": 0.95, "top_k": 20}')
    rn.add_argument("--max-tokens", type=int, default=8192)
    pk = sub.add_parser("packets")
    pk.add_argument("run")
    pk.add_argument("--seed", type=int, default=0)
    rg = sub.add_parser("regrade", help="re-check finished episodes with the current verifiers (no model calls)")
    rg.add_argument("runs", nargs="+", help="run names under runs/, e.g. models-v0.1/qwen3.5-4b")
    rg.add_argument("--tasks")
    args = parser.parse_args()
    sys.exit({"selftest": selftest, "run": run, "packets": packets, "regrade": regrade}[args.cmd](args))


if __name__ == "__main__":
    main()
