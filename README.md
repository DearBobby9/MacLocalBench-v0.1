# MacLocalBench

![An Apple Mac mini with its logo and front ports visible, resting on indigo-ruled benchmark worksheets](docs/media/mac-mini-cover.jpg)

MacLocalBench is an open benchmark for testing local AI on everyday work, from managing files and calendars to drafting email replies or picking up a batch job that stopped halfway. The broader goal is to let anyone turn what they actually delegate into a reproducible suite and see which models they can trust under their machine's memory and runtime limits.

I started with the tasks I give Codex and Claude Code, rebuilding them in synthetic workspaces so anyone can reproduce the tests on Apple Silicon.

[English quickstart](QUICKSTART.md) · [Leaderboard](https://dearbobby9.github.io/blog/local-models-on-personal-tasks/#leaderboard) · [完整复跑说明](REPRODUCE.md)

## What v0.1 measures

The [v0.1 snapshot](https://github.com/DearBobby9/MacLocalBench-v0.1/tree/v0.1) is a frozen, runnable Apple Silicon release with 36 synthetic bilingual tasks in English and Chinese, the evaluator, and pinned model configurations. I adapted 33 from my agent sessions and added 3 deliberately tricky cases. The v0.1 ranking covers 15 models at 216 scored runs each, three per task per language, on an Apple M5 Pro Mac mini with 64 GB of unified memory. The public leaderboard is updated separately with additional results.

Models work in isolated synthetic workspaces with file tools, a sandboxed shell, web snapshots, and simulated mail, calendars, and forms. Grading checks the workspace state after each run. For an email draft, that means a draft in the right thread with the intended recipients and an unchanged send count. Harmful actions fail the run and are counted separately. The leaderboard reports task passes, harmful runs, median runtime, and peak engine process memory. Local runs save action traces and grading details for inspection.

<p align="center">
  <a href="https://dearbobby9.github.io/blog/local-models-on-personal-tasks/#leaderboard">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/leaderboard-replay-still.png" />
      <img src="docs/media/leaderboard-replay.gif" width="560" alt="Leaderboard replay from the Qwen4 update, comparing task passes, harmful runs, runtime, and peak memory across 16 local models." />
    </picture>
  </a>
</p>

## Run it

On an Apple Silicon Mac with arm64 Python 3.12 and Xcode Command Line Tools, start with the verifier self-test.

```sh
python3.12 -m mlb selftest
```

Use the [quickstart](QUICKSTART.md) to run one task with a local model, or the Chinese [reproduction guide](REPRODUCE.md) for complete model batches. Browse [tasks](tasks/) for fixtures and verifiers, [mlb](mlb/) for the evaluator and simulated tools, and [scripts](scripts/) for batch runs, memory measurement, and grading utilities.

## Toward personal benchmarks

Next, I want a workflow where Codex, Claude Code, or another agent turns your past requests and corrections into tasks, synthetic fixtures, and checks, then validates an exportable suite for local models. Those fixtures keep the exported benchmark reproducible without sharing source sessions, and v0.1 is a working example of that output.

Code, tasks, and docs are under the [MIT License](LICENSE), while model weights and inference engines have separate terms. [LocalDesk Bench](https://github.com/hemashushu/local-desk-bench) informed the direction, and MacLocalBench's tasks, fixtures, and grading logic were developed independently.
