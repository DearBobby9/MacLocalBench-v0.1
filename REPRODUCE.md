# 复跑 MacLocalBench v0.1

以下命令都在本仓库根目录运行。建议先跑完验证器自测，再拿一款模型试跑一道题。

## 环境

- Apple Silicon Mac、arm64 Python 3.12、Xcode Command Line Tools（`xcode-select --install`）。
- 榜单用的是 M5 Pro、64 GB 统一内存、macOS 27.0.1。模型和运行时依赖放在 `.local/`，结果写入 `runs/`。完整批次的耗时和磁盘占用取决于所选模型。
- 下载权重和依赖需要联网。评测过程中，工具只访问合成工作区和模拟服务，模型引擎通过本机 HTTP 提供推理。

```sh
python3.12 -m mlb selftest
```

自测只用 Python 标准库，会跑一遍参考做法、空操作、错误做法，以及对应的澄清流程。结束时应显示 `selftest passed (0 unexpected)`。

## 跑一道题

下面用 Qwen3.5-4B 的 MLX 4-bit 版本跑 W1 的中英文两版，各生成一条结果。

```sh
python3.12 -m venv .local/venv
.local/venv/bin/python -m pip install \
  'mlx==0.32.5' 'mlx-lm==0.32.2' \
  'transformers==5.24.1' 'huggingface_hub==2.5.0'
.local/venv/bin/python scripts/run_models.py fetch \
  --name quick-w1 --only qwen3.5-4b
.local/venv/bin/python scripts/run_models.py run \
  --name quick-w1 --only qwen3.5-4b --tasks W1 --repeat 1
```

下载完成后，先看 `runs/quick-w1/downloads.json` 确认模型状态是 `ok`。模型加载和工具调用探针记在 `runs/quick-w1/smoke.json`。题目成绩写入 `runs/quick-w1/qwen3.5-4b/summary.json`，里面应包含 2 局。能不能通过取决于当次模型输出。

## 跑正式批次

正式口径固定为 36 题 × 中英两版 × 3 次，每款模型共 216 局。下载和推理分开做，两批都按模型串行运行，计时期间尽量保持机器空闲。另起一轮复跑请换用新的 `--name`。在同一个输出目录下用相同配置重启时，已有 `result.json` 的局会跳过。

### 原有 13 款

`configs/models-v0.1.json` 固定了发布方、revision、权重 SHA-256 和采样参数。其中 GLM-4.7-Flash 这一构建会反复陷入重复生成。下面的命令只选正式入榜的 13 款。

```sh
ranked_ids=$(.local/venv/bin/python -c 'import json; from pathlib import Path; print(",".join(m["id"] for m in json.loads(Path("configs/models-v0.1.json").read_text())["models"] if m["id"] != "glm-4.7-flash"))')
.local/venv/bin/python scripts/run_models.py fetch \
  --name rerun-v0.1 --only "$ranked_ids"
.local/venv/bin/python scripts/run_models.py run \
  --name rerun-v0.1 --only "$ranked_ids" --repeat 3
```

### Inkling 2 Mini 和 MiniCPM5

这两款补测模型使用独立的 MLX-VLM 环境，其中 MiniCPM5 的运行时固定在包含模型加载器和工具解析修复的 revision 上。下载的归档文件名要保留完整 revision，运行器会用它核对安装来源。

```sh
python3.12 -m venv .local/venv-mlxvlm
.local/venv-mlxvlm/bin/python -m pip install \
  'mlx-vlm==0.8.2' 'mlx==0.32.5' 'transformers==5.25.1' 'huggingface_hub==2.5.0'

minicpm_engine_rev=7b45b42afe641a54e3eacef6d048cb7bbeabeca4
curl -fL "https://codeload.github.com/Neywa-Labs/mlx-vlm/tar.gz/$minicpm_engine_rev" \
  -o ".local/$minicpm_engine_rev.tar.gz"
python3.12 -m venv .local/venv-minicpm5
.local/venv-minicpm5/bin/python -m pip install \
  ".local/$minicpm_engine_rev.tar.gz" 'mlx==0.32.5' \
  'transformers==5.25.1' 'huggingface_hub==2.5.0'

.local/venv/bin/python scripts/run_models.py fetch \
  --config configs/models-v0.1-supplement.json --name rerun-v0.1-supplement
.local/venv/bin/python scripts/run_models.py run \
  --config configs/models-v0.1-supplement.json --name rerun-v0.1-supplement --repeat 3
```

开始跑题前，先检查各批的 `downloads.json`。全部跑完后，逐个确认 `runs/<批次>/<模型>/summary.json` 里的 `episodes` 为 216。下载或加载过程出错时，运行器会把异常写进对应日志。

## 读取结果

- `config.json` 记录模型来源、revision、权重 SHA-256、引擎版本、thinking 和采样设置、本机环境以及评测代码版本。
- 每局目录保存 `result.json`、`transcript.json`、`tools.json` 以及运行后的合成工作区。核对判分时，直接从 `result.json` 和工具实际造成的状态变化看起。
- `summary.json` 汇总通过率、有害局数，以及每个题目与语言组合的结果。 `pass_all_rate` 统计三次全部通过的组合占比。
- `scripts/context_memory.py` 用于单独测长上下文下的进程内存，沿用同一组 `--config` 和 `--only` 参数，并用 `--steps 8192 16384 32768` 指定目标长度。实际 prompt token 数和采样峰值见探针结果。

即使用同一个 checkpoint 和配置复跑，采样输出也可能变化。耗时和峰值内存还会受机器、后台负载以及上下文设置影响。
