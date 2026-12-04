"""MacLocalBench harness: run everyday tasks against a local model and check the resulting state."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
RUNS = ROOT / "runs"
WORKSPACES = Path("/private/tmp/mlb-ws")
