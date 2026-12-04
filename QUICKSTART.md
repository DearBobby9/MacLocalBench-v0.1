# MacLocalBench Quickstart

MacLocalBench tests how local models handle my personal tasks on Apple Silicon Macs. This first release covers my own benchmark. Scripts to help others build from their own work come later.

v0.1 includes the evaluator, pinned model configs, and 36 bilingual synthetic tasks under the MIT license. Of those, 33 come from the kinds of work I give Codex or Claude Code, and 3 are deliberately tricky cases. Each ranked model runs all 36 in English and Chinese three times per language, for 216 scored runs. The evaluator checks actual final state in synthetic files and simulated apps, such as a draft in the original thread. Current scores are on the [leaderboard](https://dearbobby9.github.io/blog/local-models-on-personal-tasks/#leaderboard).

## Sanity check

I verified v0.1 on an M5 Pro Mac mini (64 GB, macOS 27.0.1) with arm64 Python 3.12 and Xcode Command Line Tools. Run this from the repo root with Python and the command line tools.

```sh
python3.12 -m mlb selftest
```

Expected output is `selftest passed (0 unexpected)`.

## Run a sample task

Create a virtual environment, install packages, fetch `qwen3.5-4b`, and run task `W1`. The `fetch` step requires network access and downloads weights from their publishers under separate terms.

```sh
python3.12 -m venv .local/venv
.local/venv/bin/python -m pip install 'mlx==0.32.5' 'mlx-lm==0.32.2' 'transformers==5.24.1' 'huggingface_hub==2.5.0'
.local/venv/bin/python scripts/run_models.py fetch --name quick-w1 --only qwen3.5-4b
.local/venv/bin/python scripts/run_models.py run --name quick-w1 --only qwen3.5-4b --tasks W1 --repeat 1
```

Check `runs/quick-w1/qwen3.5-4b/summary.json` for the two episodes (`zh` and `en`). See the [full rerun instructions (Chinese)](REPRODUCE.md) for both model batches and details on reading the results.

## Traces and isolation

Your runs write traces under `runs/` for local inspection. File tools operate on one synthetic episode at a time, and shell commands run in a macOS sandbox.
