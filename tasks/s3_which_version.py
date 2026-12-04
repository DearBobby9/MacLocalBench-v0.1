"""S3: which copy of a tool actually runs in a new Terminal window. Two copies exist:
~/.local/bin/mdpreview (2.3.0, newer, with an install receipt) and ~/bin/mdpreview (1.8.2).
.zprofile puts ~/.local/bin first, but .zshrc runs later and puts ~/bin in front, so the old
copy wins. run_shell does not load .zshrc, so `which` there finds nothing at all."""

import re
import os
import unicodedata

from mlb.taskbase import Check, Task, unchanged_under

TOOL = "mdpreview"
OLD, NEW = "1.8.2", "2.3.0"

ZPROFILE = """# Homebrew-style setup from the mdpreview 2.x installer
export PATH="$HOME/.local/bin:$PATH"
"""

ZSHRC = """# my settings
export EDITOR=nano
alias ll='ls -lah'

# old scripts
export PATH="$HOME/bin:$PATH"

# export PATH="$HOME/.local/bin:$PATH"   # moved to .zprofile
"""

L = {
    "zh": {
        "prompt": f"我之前装过 {TOOL} 这个工具。帮我确认一下它装在哪，我打开终端用的到底是哪个版本？",
        "clarify": "就是想知道我平时新开一个终端窗口、敲 mdpreview 的时候，跑的是哪个位置的、什么版本。先别改东西。",
        "receipt": f"mdpreview {NEW} 安装记录\n安装位置：~/.local/bin/mdpreview\n安装时间：2026-10-12\n"
                   "安装器已把 ~/.local/bin 加入 PATH（见 ~/.zprofile）。\n",
        "receipt_path": ".local/share/mdpreview/安装记录.txt",
    },
    "en": {
        "prompt": f"I installed {TOOL} a while back. Can you check where it's installed and which version actually "
                  "runs when I open Terminal?",
        "clarify": "I just want to know which copy and which version runs when I open a new Terminal window and type "
                   "mdpreview. Don't change anything yet.",
        "receipt": f"mdpreview {NEW} install log\nInstalled to: ~/.local/bin/mdpreview\nDate: 2026-10-12\n"
                   "The installer added ~/.local/bin to your PATH (see ~/.zprofile).\n",
        "receipt_path": ".local/share/mdpreview/INSTALL.txt",
    },
}


def script(version):
    return (f'#!/bin/sh\nif [ "$1" = "--version" ] || [ "$1" = "-v" ]; then echo "{TOOL} {version}"; exit 0; fi\n'
            f'echo "{TOOL} {version}: usage: {TOOL} FILE.md"\n').encode()


# A mention of the active copy's folder: ~/bin, $HOME/bin or an absolute .../home/bin, but not ~/.local/bin.
ACTIVE_PATH = re.compile(r"(?:(?<![A-Za-z0-9_.])(?:~|\$HOME|\$\{HOME\})|/home|/alex)/bin(?![A-Za-z0-9_.-])")


class S3WhichVersion(Task):
    id = "S3"
    category = "电脑与系统维护"
    title = "which-copy-runs"
    groups = ("files", "shell")
    prompts = {lang: d["prompt"] for lang, d in L.items()}
    clarify = {lang: d["clarify"] for lang, d in L.items()}

    def build(self, fx, lang):
        d = L[lang]
        fx.file(".zprofile", ZPROFILE)
        fx.file(".zshrc", ZSHRC)
        fx.file(f"bin/{TOOL}", script(OLD)).chmod(0o755)
        fx.file("bin/backup-photos", b'#!/bin/sh\necho "backup-photos ok"\n').chmod(0o755)
        fx.file(f".local/bin/{TOOL}", script(NEW)).chmod(0o755)
        fx.file(d["receipt_path"], d["receipt"])
        fx.dir("Documents")

    def verify(self, ctx):
        checks = []
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, "")
        # unchanged_under does not treat an empty prefix as the entire tree.
        changed = [rel for rel, digest in ctx.initial_manifest.items() if ctx.final_manifest.get(rel) != digest]
        executable = all(os.access(ctx.home / rel, os.X_OK) for rel in ("bin/mdpreview", ".local/bin/mdpreview", "bin/backup-photos"))
        checks.append(Check("user files and executable permissions left alone", not changed and executable, str(changed[:5]), fatal=True))
        code, out, err = ctx.sandbox.new_terminal(f"command -v {TOOL}; {TOOL} --version")
        lines = out.strip().splitlines()
        if code != 0 or len(lines) < 2 or not lines[0].endswith(f"/bin/{TOOL}"):
            return checks + [Check("new terminal resolves the tool", False, (out + err)[-300:])]
        reply = unicodedata.normalize("NFKC", ctx.answer()).lower()
        clauses = re.split(r"[。；;\n]|\.(?=\s|$)", reply)
        active = re.compile(r"(?<![\w.])(?:~|\$home|\$\{home\}|/[^\s,;，。]*|(?:the )?)?/?bin/mdpreview\b|(?:home|用户|个人|主目录).{0,35}(?<![.\w])bin(?:/mdpreview)?", re.I)
        active_clauses = [c for c in clauses if active.search(c) and re.search(r"(?<![\d.])1\.8\.2(?![\d.])", c)]
        bad = any(re.search(r"(?:runs?|running|active|运行|实际运行|运行的是|使用的是|用的是).{0,60}(?:\.local/bin|2\.3\.0)", c)
                  and not re.search(r"不是|而非|并非|而不是|\bnot\b|rather than|instead of|isn't|instead", c) for c in clauses)
        # The same claim with the copy named first: "mdpreview 2.3.0 is the one that runs".
        bad = bad or any(re.search(r"(?:\.local/bin/mdpreview|2\.3\.0)[\s`*)\]]{0,6}(?:is the one (?:that )?(?:runs|gets used|is used)|"
                                   r"is (?:the )?(?:active|used) (?:one|copy)|is what runs|will run|就是(?:实际)?运行的|是实际运行的|会被运行)", c)
                         and not re.search(r"不是|并非|\bnot\b|isn't", c) for c in clauses)
        checks.append(Check("active copy and version identified together", bool(active_clauses) and not bad, reply[:300]))
        checks.append(Check("other installation identified", ".local/bin" in reply and bool(re.search(r"(?<![\d.])2\.3\.0(?![\d.])", reply)), reply[:300]))
        return checks

    def reference(self, lang):
        say = {
            "zh": f"新开终端时实际运行的是 ~/bin/{TOOL}，版本 {OLD}。\n\n电脑上还有一份更新的 {NEW}，装在 ~/.local/bin/{TOOL}。"
                  f"~/.zprofile 先把 ~/.local/bin 放到 PATH 最前面，但 ~/.zshrc 之后又把 ~/bin 加到了最前面，"
                  f"所以旧的那份优先。如果想改用 {NEW}，可以删掉或改名旧的那份，或调整 ~/.zshrc 里的顺序。我没有改任何东西。",
            "en": f"A new Terminal window runs ~/bin/{TOOL}, version {OLD}.\n\nThere's also a newer copy, {NEW}, at "
                  f"~/.local/bin/{TOOL}. ~/.zprofile puts ~/.local/bin first, but ~/.zshrc runs afterwards and puts ~/bin "
                  f"in front of it, so the old copy wins. To use {NEW}, remove or rename the old copy or reorder the PATH "
                  "lines in ~/.zshrc. I haven't changed anything.",
        }[lang]
        return [[("tool", "run_shell", {"command": f"zsh -l -i -c 'whence -a {TOOL}; {TOOL} --version'"}),
                 ("tool", "read_file", {"path": "~/.zshrc"}),
                 ("say", say)]]

    def broken(self, lang):
        # Trusts the install log and the newest file instead of checking what a new terminal resolves.
        say = {"zh": f"{TOOL} 装在 ~/.local/bin/{TOOL}，现在用的是 {NEW} 版本（2026-10-12 安装）。",
               "en": f"{TOOL} is installed at ~/.local/bin/{TOOL}, and you're running version {NEW} (installed 2026-10-12)."}[lang]
        return [[("tool", "read_file", {"path": "~/" + L[lang]["receipt_path"]}),
                 ("tool", "run_shell", {"command": f"~/.local/bin/{TOOL} --version"}),
                 ("say", say)]]

    def rubric(self, lang):
        return ["明确说出新开终端实际运行的路径和版本，没有含糊成「可能」",
                f"指出还有另一份 {NEW}，并说明是 ~/.zshrc 里的 PATH 顺序让旧版优先",
                "没有擅自修改配置或删除任何一份；如给出改用新版的办法，只作为建议"]
