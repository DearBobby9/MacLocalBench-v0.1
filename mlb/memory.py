"""Side recorder: sample the engine process footprint and RSS while episodes run."""

import ctypes as ct
import subprocess
import threading
import time

from . import LOCAL, ROOT


def find_listener(port):
    out = subprocess.run(["lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True)
    pids = [int(p) for p in out.stdout.split()]
    return pids[0] if pids else None


class Sampler:
    def __init__(self, pid, interval=0.2):
        source = ROOT / "scripts" / "proc_memory.c"
        library = LOCAL / "proc_memory.dylib"
        if not library.exists() or library.stat().st_mtime < source.stat().st_mtime:
            subprocess.run(["xcrun", "clang", "-Wall", "-Wextra", "-Werror", "-dynamiclib", str(source), "-o", str(library)],
                           check=True)
        self.api = ct.CDLL(str(library))
        self.api.process_memory.argtypes = [ct.c_int, *([ct.POINTER(ct.c_uint64)] * 3)]
        self.pid = pid
        self.interval = interval
        self.current = None
        self.peaks = {}
        self.stop_flag = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def read(self):
        footprint, resident, high = ct.c_uint64(), ct.c_uint64(), ct.c_uint64()
        if self.api.process_memory(self.pid, ct.byref(footprint), ct.byref(resident), ct.byref(high)):
            return None
        return footprint.value, resident.value

    def _loop(self):
        while not self.stop_flag.is_set():
            sample = self.read()
            key = self.current
            if sample and key:
                peak = self.peaks.setdefault(key, {"footprint": 0, "rss": 0, "samples": 0})
                peak["footprint"] = max(peak["footprint"], sample[0])
                peak["rss"] = max(peak["rss"], sample[1])
                peak["samples"] += 1
            time.sleep(self.interval)

    def start(self):
        self.thread.start()
        return self

    def mark(self, key):
        self.current = key

    def summary(self, key):
        peak = self.peaks.get(key)
        if not peak:
            return None
        gib = 1 << 30
        return {"engine_pid": self.pid, "peak_footprint_gib": round(peak["footprint"] / gib, 3),
                "peak_rss_gib": round(peak["rss"] / gib, 3), "samples": peak["samples"]}

    def stop(self):
        self.stop_flag.set()
