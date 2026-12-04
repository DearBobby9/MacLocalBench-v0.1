#!/usr/bin/env python3
"""Measure a native macOS engine process group during a small inference run."""

import argparse
import ctypes as ct
import http.client
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
MIB = 1 << 20
INTERVAL = 0.05

TOOL = {
    "type": "function",
    "function": {
        "name": "lookup_receipt",
        "description": "Read the total for a receipt ID from the local receipt fixture",
        "parameters": {
            "type": "object",
            "properties": {"receipt_id": {"type": "string"}},
            "required": ["receipt_id"],
            "additionalProperties": False,
        },
    },
}


def memory_api():
    source = ROOT / "scripts" / "proc_memory.c"
    library = LOCAL / "proc_memory.dylib"
    if not library.exists() or library.stat().st_mtime < source.stat().st_mtime:
        subprocess.run(
            ["xcrun", "clang", "-Wall", "-Wextra", "-Werror", "-dynamiclib", str(source), "-o", str(library)],
            check=True,
        )
    api = ct.CDLL(str(library))
    api.group_pids.argtypes = [ct.c_int, ct.POINTER(ct.c_int), ct.c_int]
    api.process_memory.argtypes = [ct.c_int, *([ct.POINTER(ct.c_uint64)] * 3)]
    return api


def observe_group(api, group):
    pids = (ct.c_int * 128)()
    count = api.group_pids(group, pids, len(pids))
    if count >= len(pids):
        raise RuntimeError("process group exceeded the sampler capacity")
    processes = []
    missed = []
    for pid in pids[:count]:
        if not pid:
            continue
        footprint, resident, high_water = (ct.c_uint64() for _ in range(3))
        if api.process_memory(pid, ct.byref(footprint), ct.byref(resident), ct.byref(high_water)):
            missed.append(pid)
        else:
            processes.append(
                {"pid": pid, "footprint": footprint.value, "rss": resident.value, "lifetime_peak": high_water.value}
            )
    return processes, missed


class Probe:
    def __init__(self, command, output, budget):
        self.api = memory_api()
        self.output = output
        self.budget = budget
        self.phase = "load"
        self.started = time.monotonic()
        self.stop = threading.Event()
        self.tripped = None
        self.sampler_error = None
        self.measurements = {}
        self.max_sample_gap = 0.0
        self.unreadable_samples = 0
        self.previous_sample = None
        self.events = []
        self.engine_log = (output / "engine.log").open("w")
        self.samples = (output / "samples.jsonl").open("w")
        self.process = subprocess.Popen(
            command, stdout=self.engine_log, stderr=subprocess.STDOUT, start_new_session=True
        )
        self.command = command
        self.thread = threading.Thread(target=self.sample, daemon=True)
        self.thread.start()

    def signal_group(self, sig):
        try:
            os.killpg(self.process.pid, sig)
        except ProcessLookupError:
            pass
        except PermissionError:
            if self.process.poll() is None:
                raise
            remaining, unreadable = observe_group(self.api, self.process.pid)
            if remaining or unreadable:
                raise

    def mark(self, phase):
        self.phase = phase
        self.events.append({"phase": phase, "seconds": round(time.monotonic() - self.started, 4)})

    def sample(self):
        try:
            while not self.stop.is_set():
                now = time.monotonic()
                if self.previous_sample is not None:
                    self.max_sample_gap = max(self.max_sample_gap, now - self.previous_sample)
                self.previous_sample = now
                phase = self.phase
                procs, missed = observe_group(self.api, self.process.pid)
                self.unreadable_samples += bool(missed)
                footprint = sum(p["footprint"] for p in procs)
                rss = sum(p["rss"] for p in procs)
                single_peak = max((p["lifetime_peak"] for p in procs), default=0)
                sample = {
                    "seconds": round(now - self.started, 4),
                    "phase": phase,
                    "footprint": footprint,
                    "rss": rss,
                    "single_pid_lifetime_peak": single_peak,
                    "processes": procs,
                    "unreadable_pids": missed,
                }
                self.samples.write(json.dumps(sample) + "\n")
                if procs:
                    phase_result = self.measurements.setdefault(
                        phase, {"footprint_peak": 0, "rss_peak": 0, "sample_count": 0}
                    )
                    phase_result["footprint_peak"] = max(phase_result["footprint_peak"], footprint)
                    phase_result["rss_peak"] = max(phase_result["rss_peak"], rss)
                    phase_result["sample_count"] += 1
                if self.budget is not None and max(footprint, single_peak) > self.budget:
                    self.tripped = sample | {"source": "group_sample" if footprint > self.budget else "single_pid_high_water"}
                    self.signal_group(signal.SIGTERM)
                    return
                self.stop.wait(INTERVAL)
        except Exception as exc:
            self.sampler_error = repr(exc)

    def finish(self):
        self.stop.set()
        self.thread.join()
        cleanup_error = None
        try:
            if self.tripped is None and self.process.poll() is None:
                self.signal_group(signal.SIGTERM)
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.signal_group(signal.SIGKILL)
                self.process.wait(timeout=3)

            remaining, unreadable = observe_group(self.api, self.process.pid)
            if remaining or unreadable:
                self.signal_group(signal.SIGKILL)
                time.sleep(INTERVAL)
        except (OSError, subprocess.TimeoutExpired) as exc:
            cleanup_error = repr(exc)
        finally:
            self.engine_log.close()
            self.samples.close()
        remaining, unreadable = observe_group(self.api, self.process.pid)
        return {
            "command": self.command,
            "budget_bytes": self.budget,
            "budget_crossing": self.tripped,
            "sampler_error": self.sampler_error,
            "cleanup_error": cleanup_error,
            "unreadable_samples": self.unreadable_samples,
            "max_sample_gap_seconds": round(self.max_sample_gap, 4),
            "events": self.events,
            "phase_peaks": self.measurements,
            "engine_returncode": self.process.returncode,
            "remaining_pids_at_cleanup_check": [p["pid"] for p in remaining] + unreadable,
        }


def request(port, path, body=None, timeout=120):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        if body is None:
            conn.request("GET", path)
        else:
            conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
        response = conn.getresponse()
        data = response.read()
        if response.status >= 400:
            raise RuntimeError(f"{path}: HTTP {response.status}: {data.decode(errors='replace')[:2000]}")
        return json.loads(data)
    finally:
        conn.close()


def wait_ready(probe, port):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline and probe.process.poll() is None and not probe.tripped:
        try:
            request(port, "/health", timeout=1)
            return
        except (OSError, RuntimeError, http.client.HTTPException):
            time.sleep(0.1)
    raise RuntimeError("engine did not report ready; see engine.log and budget_crossing")


def engine_command(engine, port):
    if engine.startswith("llama"):
        command = [
            str(LOCAL / "runtime/llama/llama-b12774/llama-server"),
            "-m", str(LOCAL / "models/qwen35-4b-q4_k_m.gguf"),
            "--host", "127.0.0.1", "--port", str(port), "-c", "24576",
            "-np", "1", "-ngl", "999", "--alias", "default_model", "--jinja", "--reasoning-budget", "0",
        ]
        if engine == "llama-eager":
            command += ["--load-mode", "none", "--lazy-mode", "off"]
        return command
    return [
        str(LOCAL / "venv/bin/mlx_lm.server"),
        "--model", str(LOCAL / "models/qwen35-4b-mlx"),
        "--host", "127.0.0.1", "--port", str(port),
        "--chat-template-args", '{"enable_thinking":false}',
    ]


def user(content):
    return {"role": "user", "content": content}


def complete(port, messages, max_tokens, tools=None):
    body = {
        "model": "default_model", "messages": messages, "temperature": 0,
        "max_tokens": max_tokens, "chat_template_kwargs": {"enable_thinking": False},
    }
    if tools:
        body["tools"] = tools
    result = request(port, "/v1/chat/completions", body)
    return {
        "message": result["choices"][0]["message"],
        "finish_reason": result["choices"][0]["finish_reason"],
        "usage": result.get("usage", {}),
    }


def workloads(probe, port, results):
    wait_ready(probe, port)
    probe.mark("ready")
    time.sleep(0.25)
    if probe.budget is None:
        probe.mark("vmmap")
        with (probe.output / "vmmap.txt").open("w") as log:
            try:
                subprocess.run(["/usr/bin/vmmap", "-summary", str(probe.process.pid)],
                               stdout=log, stderr=subprocess.STDOUT, text=True, timeout=8)
            except subprocess.TimeoutExpired:
                log.write("vmmap timed out\n")

    probe.mark("first_request")
    results["first_request"] = complete(port, [user("Reply only with READY.")], 24)
    time.sleep(0.25)

    probe.mark("long_context")
    records = "\n".join(
        f"Record {i:04d}: submitted a routine receipt for office materials. "
        "The catalog entry is complete and requires no follow up."
        for i in range(640)
    )
    prompt = f"Remember this unique code: JADE-274.\n\n{records}\n\nReturn only the unique code from the beginning."
    results["long_context"] = complete(port, [user(prompt)], 24)
    time.sleep(0.25)
    results["long_context_ok"] = "JADE-274" in (results["long_context"]["message"].get("content") or "")

    probe.mark("tool_selection")
    messages = [
        user("Call lookup_receipt with receipt_id R042 to find its total. Then answer with the amount including cents.")
    ]
    tool_reply = complete(port, messages, 160, [TOOL])
    results["tool_selection"] = tool_reply
    time.sleep(0.25)
    calls = tool_reply["message"].get("tool_calls") or []
    if len(calls) != 1:
        results.update(tool_ok=False, tool_error=f"expected one tool call, got {len(calls)}")
        return
    call = calls[0]
    function = call["function"]
    arguments = json.loads(function["arguments"])
    if function["name"] != "lookup_receipt" or arguments != {"receipt_id": "R042"}:
        results.update(tool_ok=False, tool_error="tool name or arguments did not match the fixture")
        return

    probe.mark("tool_result")
    messages += [
        tool_reply["message"],
        {
            "role": "tool", "tool_call_id": call["id"],
            "name": "lookup_receipt", "content": '{"total":"47.25","currency":"USD"}',
        },
    ]
    results["tool_result"] = complete(port, messages, 32, [TOOL])
    time.sleep(0.25)
    final_text = results["tool_result"]["message"].get("content") or ""
    results["tool_ok"] = "47.25" in final_text


def synthetic_command(mib, mode, path=None):
    code = """
import ctypes, mmap, subprocess, sys, time
mib, mode = int(sys.argv[1]), sys.argv[2]
size = mib * (1 << 20)
time.sleep(0.20)
if mode == 'mapped':
    with open(sys.argv[3], 'rb') as file, mmap.mmap(file.fileno(), size, access=mmap.ACCESS_READ) as data:
        print(sum(data[i] for i in range(0, size, mmap.PAGESIZE)), flush=True)
        time.sleep(0.65)
elif mode == 'group':
    child = "import sys,time; a=bytearray(int(sys.argv[1])); a[::16384]=b'x'*(len(a)//16384); time.sleep(0.65)"
    processes = [subprocess.Popen([sys.executable, "-c", child, str(size)]) for _ in range(2)]
    for process in processes:
        process.wait()
elif mode == 'pulse':
    with mmap.mmap(-1, size) as data:
        ctypes.memset(ctypes.addressof(ctypes.c_char.from_buffer(data)), 42, size)
    time.sleep(0.65)
else:
    data = bytearray(size)
    for i in range(0, size, mmap.PAGESIZE):
        data[i] = 42
    time.sleep(0.65)
"""
    return [sys.executable, "-c", code, str(mib), mode] + ([str(path)] if path else [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["llama", "llama-eager", "mlx", "under", "over", "pulse", "mapped", "group", "metal"])
    parser.add_argument("--budget-mib", type=int)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.budget_mib is not None and args.budget_mib <= 0:
        parser.error("--budget-mib must be positive")
    args.out.mkdir(parents=True)
    inference = args.case in ("llama", "llama-eager", "mlx")
    if inference:
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        command = engine_command(args.case, port)
    elif args.case == "metal":
        source = ROOT / "scripts/metal_control.swift"
        binary = LOCAL / "metal_control"
        if not binary.exists() or binary.stat().st_mtime < source.stat().st_mtime:
            subprocess.run(["xcrun", "swiftc", str(source), "-o", str(binary)], check=True)
        command = [str(binary)]
    else:
        modes = {
            "under": (64, "held"), "over": (256, "held"), "pulse": (64, "pulse"),
            "mapped": (256, "mapped"), "group": (72, "group"),
        }
        mib, mode = modes[args.case]
        path = None
        if mode == "mapped":
            path = LOCAL / "mapped-control.bin"
            if not path.exists():
                with path.open("wb") as file:
                    chunk = b"x" * MIB
                    for _ in range(mib):
                        file.write(chunk)
        command = synthetic_command(mib, mode, path)
    budget = args.budget_mib * MIB if args.budget_mib is not None else None
    probe = Probe(command, args.out, budget)
    result = {"case": args.case, "workloads": {}}
    try:
        if inference:
            workloads(probe, port, result["workloads"])
        else:
            probe.mark("allocation")
            if probe.process.wait(timeout=5) and not probe.tripped:
                raise RuntimeError("control exited unsuccessfully; see engine.log")
    except (OSError, ValueError, RuntimeError, http.client.HTTPException, subprocess.TimeoutExpired) as exc:
        result["error"] = str(exc)
    finally:
        result.update(probe.finish())
    if probe.sampler_error:
        result["verdict"] = "sampling_failed"
    elif result["cleanup_error"] or result["remaining_pids_at_cleanup_check"]:
        result["verdict"] = "cleanup_failed"
    elif probe.tripped:
        result["verdict"] = "over_budget"
    elif "error" in result or (inference and not (
        result["workloads"].get("long_context_ok") and result["workloads"].get("tool_ok")
    )):
        result["verdict"] = "workload_failed"
    elif result["unreadable_samples"]:
        result["verdict"] = "sampling_incomplete"
    else:
        result["verdict"] = "no_crossing_observed" if budget is not None else "measured"
    (args.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "command"}, indent=2))
    return int(result["verdict"] not in ("measured", "over_budget", "no_crossing_observed"))


if __name__ == "__main__":
    sys.exit(main())
