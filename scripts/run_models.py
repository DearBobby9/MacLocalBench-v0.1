#!/usr/bin/env python3
"""Download candidate models, smoke-test their tool calling, and run the task suite on each.

  fetch  - download every model in the config
  run    - for each model: start its server, smoke-test it, run `python -m mlb run`, stop the server
Progress lines go to stdout; per-model logs go to runs/<name>/logs/.
"""

import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".local" / "venv" / "bin"
MODELS = ROOT / ".local" / "models"
PORT = 8899
FALLBACK_SAMPLING = {"temperature": 0.6, "top_p": 0.95}


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def model_dir(m):
    return MODELS / (m.get("local") or m["repo"].split("/")[-1])


def engine_version(model):
    venv = ROOT / ".local" / model.get("venv", "venv") / "bin"
    package = model.get("engine", "mlx_lm.server").split(".")[0]
    code = (
        "import sys; from importlib.metadata import distribution; "
        "d = distribution(sys.argv[1]); print(d.version); "
        "print(d.read_text('direct_url.json') or '{}')"
    )
    out = subprocess.check_output([str(venv / "python"), "-c", code, package], text=True)
    version, provenance = out.split("\n", 1)
    origin = json.loads(provenance)
    revision = model.get("engine_revision")
    if revision:
        commit = origin.get("vcs_info", {}).get("commit_id")
        if commit != revision and not origin.get("url", "").endswith(f"/{revision}.tar.gz"):
            raise RuntimeError(f"{package} must be installed at {revision} in {venv.parent}")
        return f"{version}+{revision}"
    return version


def served_name(path, model):
    return str(path) if model.get("engine") == "mlx_vlm.server" else "default_model"


def sampling_for(path, m=None):
    """The publisher's model-card recommendation when the config lists one (generation_config.json
    often lacks top_p, top_k or penalties the card recommends), else generation_config.json defaults,
    else a common thinking-model default."""
    if m and m.get("sampling"):
        return dict(m["sampling"]), m.get("sampling_source", "model card")
    cfg = path / "generation_config.json"
    sampling = dict(FALLBACK_SAMPLING)
    source = "fallback"
    if cfg.exists():
        data = json.loads(cfg.read_text())
        picked = {k: data[k] for k in ("temperature", "top_p", "top_k", "min_p", "repetition_penalty", "presence_penalty") if k in data}
        if picked.get("repetition_penalty") == 1.0:
            picked.pop("repetition_penalty")  # 1.0 means none
        if not picked.get("presence_penalty"):
            picked.pop("presence_penalty", None)
        if picked.get("top_k") is not None and picked["top_k"] <= 0:
            picked.pop("top_k")  # -1/0 mean "disabled"; mlx_lm.server rejects negative values
        if picked:
            sampling, source = picked, "generation_config.json"
    return sampling, source


def start_server(path, logfile, model=None):
    model = model or {}
    engine = model.get("engine", "mlx_lm.server")
    venv = ROOT / ".local" / model.get("venv", "venv") / "bin"
    port = model.get("port", PORT)
    cmd = [str(venv / engine), "--model", str(path), "--port", str(port), "--max-tokens", "8192"]
    is_vlm = engine == "mlx_vlm.server"
    if is_vlm:
        cmd += ["--host", "127.0.0.1", "--enable-thinking"]
    else:
        cmd += ["--prompt-cache-size", "1"]
    env = {**os.environ, "HF_HUB_OFFLINE": "1"} if is_vlm else None
    proc = subprocess.Popen(cmd, stdout=logfile, stderr=subprocess.STDOUT, start_new_session=True, env=env)
    readiness = "/health" if is_vlm else "/v1/models"
    for _ in range(600):
        if proc.poll() is not None:
            return proc, False
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{readiness}", timeout=2) as response:
                if not is_vlm:
                    return proc, True
                health = json.load(response)
                if health.get("model_ready") and health.get("loaded_model") == str(path):
                    return proc, True
                if not health.get("preload_in_progress") and health.get("preload_failures"):
                    return proc, False
        except Exception:
            pass
        time.sleep(1)
    return proc, False


def stop_server(proc):
    if proc and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(30)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
    time.sleep(3)


def smoke(path, sampling, model):
    tool = {"type": "function", "function": {"name": "list_dir", "description": "List a folder",
            "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}
    body = {"model": served_name(path, model), "max_tokens": 4096, "tools": [tool], **sampling,
            "messages": [{"role": "user", "content": "List the files in my Downloads folder (~/Downloads)."}]}
    port = model.get("port", PORT)
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    data = json.loads(urllib.request.urlopen(req, timeout=600).read())
    msg = data["choices"][0]["message"]
    calls = msg.get("tool_calls") or []
    ok = bool(calls) and calls[0]["function"]["name"] == "list_dir"
    return {"tool_call_parsed": ok, "seconds": round(time.time() - t0, 1),
            "content_head": (msg.get("content") or "")[:200], "calls": calls[:1]}


def fetch(models, out):
    """Download only. Smoke tests happen in `run`, so two models are never loaded at once."""
    out.mkdir(parents=True, exist_ok=True)
    status_path = out / "downloads.json"
    for m in models:
        status = json.loads(status_path.read_text()) if status_path.exists() else {}
        path = model_dir(m)
        revision = m.get("revision")
        if not revision and (path / "config.json").exists() and list(path.glob("*.safetensors")) and not list(path.rglob("*.incomplete")):
            status[m["id"]] = "ok"
        else:
            log(f"download {m['repo']}")
            cmd = [str(VENV / "hf"), "download", m["repo"], "--local-dir", str(path)]
            if revision:
                cmd += ["--revision", revision]
            r = subprocess.run(cmd, capture_output=True, text=True)
            status[m["id"]] = "ok" if r.returncode == 0 else "failed"
            log(f"{'downloaded' if r.returncode == 0 else 'DOWNLOAD FAILED'} {m['id']}" + (f": {r.stderr[-300:]}" if r.returncode else ""))
        for filename, expected in m.get("weights_sha256", {}).items():
            if status[m["id"]] != "ok":
                break
            weight = path / filename
            actual = None
            if weight.is_file():
                with weight.open("rb") as file:
                    actual = hashlib.file_digest(file, "sha256").hexdigest()
            if actual != expected:
                log(f"SHA-256 mismatch for {m['id']}/{filename}: {actual}")
                status[m["id"]] = "failed"
        status_path.write_text(json.dumps(status, indent=1))
    log("fetch done")


def run(models, out, tasks, repeat, langs):
    """For each model, as soon as it is downloaded: load, smoke-test tool calling, run the suite."""
    out.mkdir(parents=True, exist_ok=True)
    smoke_path = out / "smoke.json"
    for m in models:
        waited = 0
        while True:
            downloads = json.loads((out / "downloads.json").read_text()) if (out / "downloads.json").exists() else {}
            if m["id"] in downloads or waited >= 8 * 3600:
                break
            if waited == 0:
                log(f"waiting for {m['id']} to finish downloading")
            time.sleep(60)
            waited += 60
        if downloads.get(m["id"]) != "ok":
            log(f"skip {m['id']} (download {downloads.get(m['id'], 'not finished')})")
            continue
        path = model_dir(m)
        version = engine_version(m)
        sampling, source = sampling_for(path, m)
        smoke_status = json.loads(smoke_path.read_text()) if smoke_path.exists() else {}
        with open(out / f"server-{m['id']}.log", "a") as lf:
            proc, ready = start_server(path, lf, m)
            try:
                if not ready:
                    smoke_status[m["id"]] = {"load": "failed"}
                    log(f"LOAD FAILED {m['id']} (see server-{m['id']}.log)")
                    continue
                try:
                    result = smoke(path, sampling, m)
                except Exception as exc:
                    result = {"tool_call_parsed": False, "error": str(exc)[:300]}
                smoke_status[m["id"]] = {"load": "ok", "sampling": sampling, "sampling_source": source, **result}
                log(f"smoke {m['id']}: tool_call_parsed={result['tool_call_parsed']} {result.get('error', '')}")
                name = f"{out.name}/{m['id']}"
                log(f"run {m['id']} sampling={sampling} ({source})")
                port = m.get("port", PORT)
                cmd = [str(VENV / "python"), "-m", "mlb", "run", "--name", name, "--repeat", str(repeat), "--langs", langs,
                       "--model-path", str(path), "--model-name", served_name(path, m),
                       "--publisher", m.get("publisher", m["repo"].split("/")[0]), "--checkpoint-repo", m["repo"],
                       "--engine", m.get("engine", "mlx_lm.server"), "--base-url", f"http://127.0.0.1:{port}", "--engine-port", str(port),
                       "--engine-version", version, "--sampling", json.dumps(sampling)]
                if m.get("engine") == "mlx_vlm.server":
                    cmd += ["--thinking", "on (mlx_vlm.server --enable-thinking)"]
                for key in ("revision", "loading_mode"):
                    if key in m:
                        cmd += [f"--{key.replace('_', '-')}", m[key]]
                if tasks:
                    cmd += ["--tasks", tasks]
                with open(out / f"mlb-{m['id']}.log", "a") as ml:
                    subprocess.run(cmd, cwd=ROOT, stdout=ml, stderr=subprocess.STDOUT)
                summary = ROOT / "runs" / name / "summary.json"
                if summary.exists():
                    s = json.loads(summary.read_text())
                    log(f"done {m['id']}: pass_rate={s['pass_rate']} harmful={s['harmful_episodes']} episodes={s['episodes']}")
                else:
                    log(f"NO SUMMARY {m['id']}")
            finally:
                smoke_path.write_text(json.dumps(smoke_status, indent=1, ensure_ascii=False))
                stop_server(proc)
    log("run done")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["fetch", "run"])
    p.add_argument("--config", default=str(ROOT / "configs" / "models-v0.1.json"))
    p.add_argument("--name", default="models-v0.1")
    p.add_argument("--only")
    p.add_argument("--tasks")
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--langs", default="zh,en")
    a = p.parse_args()
    models = json.loads(Path(a.config).read_text())["models"]
    if a.only:
        models = [m for m in models if m["id"] in a.only.split(",")]
    out = ROOT / "runs" / a.name
    fetch(models, out) if a.cmd == "fetch" else run(models, out, a.tasks, a.repeat, a.langs)


if __name__ == "__main__":
    main()
