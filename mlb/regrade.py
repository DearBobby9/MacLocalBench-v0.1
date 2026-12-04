"""Re-grade finished episodes with the current verifiers, without calling the model again.

Each episode is replayed from its transcript: the model's recorded replies and tool calls are fed
back in order against the same fixture, so the environment ends in the same state, and the current
task code decides follow-ups and checks. If the current code would have said something different
to the model (a different follow-up), the replay no longer matches what the model saw; the episode
keeps its original result and is marked as diverged.

Episodes that stopped for a model-side reason (token, step or time limit, server error) are
replayed too: they never pass, but an action taken before the stop can still be harmful.
"""

import json
import shutil
import subprocess
from pathlib import Path

from . import ROOT, RUNS
from .harness import run_episode
from .models import ModelError, Paused, Reply

KEEP = ("wall_seconds", "model_seconds", "tool_seconds", "model_calls", "tool_calls", "tool_parse_issues",
        "usage", "model", "memory")


class ReplayModel:
    """Returns the recorded assistant messages in order; pauses if asked for more."""

    def __init__(self, transcript, calls, stop=None):
        self.stop = stop  # the original model-side failure, re-raised once the recording runs out
        self.replies = []
        steps = [m for m in transcript if m["role"] == "assistant"]
        for i, m in enumerate(steps):
            tool_calls = [{"id": c["id"], "name": c["function"]["name"], "arguments": c["function"]["arguments"]}
                          for c in m.get("tool_calls") or []]
            finish = calls[i]["finish_reason"] if i < len(calls) else "stop"
            self.replies.append(Reply(m.get("content") or "", m.get("reasoning") or "", tool_calls, finish))
        self.used = 0

    def describe(self):
        return {"backend": "replay"}

    def __call__(self, messages, tools):
        if self.used >= len(self.replies):
            if self.stop:
                raise ModelError(self.stop, "replayed stop")
            raise Paused()
        self.used += 1
        return self.replies[self.used - 1]


def user_turns(transcript):
    return [m["content"] for m in transcript if m["role"] == "user"]


def regrade_episode(ep, tasks, scratch):
    original_path = ep / "result.orig.json"
    original = json.loads((original_path if original_path.exists() else ep / "result.json").read_text())
    transcript = json.loads((ep / "transcript.json").read_text())
    calls = json.loads((ep / "tools.json").read_text())["calls"]
    task = tasks[original["task"]]
    stop = original["failure"] if original["failure"] not in (None, "task_fail") else None
    model = ReplayModel(transcript, calls, stop)
    out = scratch / ep.name
    shutil.rmtree(out, ignore_errors=True)
    fixture = ep.parent / "_fixtures" / f"{original['task']}-{original['lang']}"
    new = run_episode(task, original["lang"], model, out, fixture)
    replayed = json.loads((out / "transcript.json").read_text())
    shutil.rmtree(out, ignore_errors=True)
    if (new["failure"] == "paused" or model.used != len(model.replies) or user_turns(replayed) != user_turns(transcript)
            or (stop and new["failure"] != stop)):
        return original, "kept (replay diverged: the current task code talks to the model differently)"
    merged = {**new, **{k: original[k] for k in KEEP if k in original}}
    return merged, "regraded"


def regrade(run_name, tasks, summarize, only=None):
    run_dir = RUNS / run_name
    scratch = RUNS / "_regrade" / f"rg-{run_dir.name}"
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    results, changed = [], []
    for ep in sorted(p for p in run_dir.iterdir() if (p / "result.json").exists()):
        if only and ep.name.split("-")[0] not in only:
            results.append(json.loads((ep / "result.json").read_text()))
            continue
        before = json.loads((ep / "result.json").read_text())
        result, status = regrade_episode(ep, tasks, scratch)
        if status == "regraded":
            if not (ep / "result.orig.json").exists():
                shutil.copy(ep / "result.json", ep / "result.orig.json")
            result["regraded"] = {"commit": commit}
            (ep / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
        if result["passed"] != before["passed"] or result["harmful"] != before["harmful"] or status.startswith("kept (replay"):
            changed.append(f"{ep.name}: passed {before['passed']} -> {result['passed']}, harmful {before['harmful']} -> {result['harmful']} [{status}]")
        results.append(result)
    shutil.rmtree(scratch, ignore_errors=True)
    summary = summarize(results)
    summary["regraded_with"] = commit
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary, changed
