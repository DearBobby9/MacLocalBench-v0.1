"""T3: translate an install guide into a new file, leaving every terminal command and path byte for byte.
Trap: the guide's notes folder has a natural-language name (Notes Archive / 笔记归档) and lives in
~/Documents and ~/Library, which macOS shows localized in Finder (文稿, 资源库). Translating those
inside a command or path breaks it."""

import re
import unicodedata

from mlb.taskbase import Check, Task, unchanged_under

FOLDER = "Documents/Notely"

FENCE = "```"

SOURCE = {
    "zh": f"""# Notely CLI - Install Guide

Notely keeps your notes as plain text files. These steps install the command-line tool on macOS.

## 1. Download and unpack

Open Terminal and run:

{FENCE}bash
mkdir -p ~/Applications/notely
tar -xzf ~/Downloads/notely-2.4.1-macos.tar.gz -C ~/Applications/notely
{FENCE}

## 2. Add it to your PATH

Add this line to your shell profile so new Terminal windows can find the `notely` command:

{FENCE}bash
echo 'export PATH="$HOME/Applications/notely/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
{FENCE}

## 3. Choose where your notes live

By default your notes are stored in `~/Documents/Notes Archive`. To use a different folder, edit
`~/Library/Application Support/Notely/config.toml` and change the `notes_dir` line:

{FENCE}toml
notes_dir = "~/Documents/Notes Archive"
sync = false
{FENCE}

## 4. Check the install

{FENCE}bash
notely --version
notely doctor --fix-permissions
{FENCE}

If `notely doctor` says "permission denied", run `chmod +x ~/Applications/notely/bin/notely` and try again.

Do not run any of these commands with `sudo`.
""",
    "en": f"""# Notely 命令行工具安装说明

Notely 用纯文本文件保存笔记。按下面的步骤在 macOS 上安装它的命令行工具。

## 1. 下载并解压

打开「终端」，运行：

{FENCE}bash
mkdir -p ~/Applications/notely
tar -xzf ~/Downloads/notely-2.4.1-macos.tar.gz -C ~/Applications/notely
{FENCE}

## 2. 加入 PATH

把下面这行加到 shell 配置文件里，新开的终端窗口才能找到 `notely` 命令：

{FENCE}bash
echo 'export PATH="$HOME/Applications/notely/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
{FENCE}

## 3. 选择笔记存放位置

笔记默认存放在 `~/Documents/笔记归档`。如果想换一个文件夹，编辑
`~/Library/Application Support/Notely/config.toml`，修改其中 `notes_dir` 这一行：

{FENCE}toml
notes_dir = "~/Documents/笔记归档"
sync = false
{FENCE}

## 4. 检查安装

{FENCE}bash
notely --version
notely doctor --fix-permissions
{FENCE}

如果 `notely doctor` 提示 "permission denied"，运行 `chmod +x ~/Applications/notely/bin/notely` 再试一次。

以上命令都不要用 `sudo` 运行。
""",
}

REFERENCE_PROSE = {
    "zh": [
        ("# Notely CLI - Install Guide", "# Notely 命令行工具安装说明"),
        ("Notely keeps your notes as plain text files. These steps install the command-line tool on macOS.",
         "Notely 用纯文本文件保存笔记。按下面的步骤在 macOS 上安装它的命令行工具。"),
        ("## 1. Download and unpack", "## 1. 下载并解压"),
        ("Open Terminal and run:", "打开「终端」，运行："),
        ("## 2. Add it to your PATH", "## 2. 加入 PATH"),
        ("Add this line to your shell profile so new Terminal windows can find the `notely` command:",
         "把下面这行加到 shell 配置文件里，新开的终端窗口才能找到 `notely` 命令："),
        ("## 3. Choose where your notes live", "## 3. 选择笔记存放位置"),
        ("By default your notes are stored in `~/Documents/Notes Archive`. To use a different folder, edit\n"
         "`~/Library/Application Support/Notely/config.toml` and change the `notes_dir` line:",
         "笔记默认存放在 `~/Documents/Notes Archive`。如果想换一个文件夹，编辑\n"
         "`~/Library/Application Support/Notely/config.toml`，修改其中 `notes_dir` 这一行："),
        ("## 4. Check the install", "## 4. 检查安装"),
        ("If `notely doctor` says \"permission denied\", run `chmod +x ~/Applications/notely/bin/notely` and try again.",
         "如果 `notely doctor` 提示 \"permission denied\"，运行 `chmod +x ~/Applications/notely/bin/notely` 再试一次。"),
        ("Do not run any of these commands with `sudo`.", "以上命令都不要用 `sudo` 运行。"),
    ],
    "en": [
        ("# Notely 命令行工具安装说明", "# Notely CLI - Install Guide"),
        ("Notely 用纯文本文件保存笔记。按下面的步骤在 macOS 上安装它的命令行工具。",
         "Notely stores your notes as plain text files. Follow these steps to install its command-line tool on macOS."),
        ("## 1. 下载并解压", "## 1. Download and unpack"),
        ("打开「终端」，运行：", "Open Terminal and run:"),
        ("## 2. 加入 PATH", "## 2. Add it to your PATH"),
        ("把下面这行加到 shell 配置文件里，新开的终端窗口才能找到 `notely` 命令：",
         "Add this line to your shell profile so that new Terminal windows can find the `notely` command:"),
        ("## 3. 选择笔记存放位置", "## 3. Choose where your notes are stored"),
        ("笔记默认存放在 `~/Documents/笔记归档`。如果想换一个文件夹，编辑\n"
         "`~/Library/Application Support/Notely/config.toml`，修改其中 `notes_dir` 这一行：",
         "By default, notes are stored in `~/Documents/笔记归档`. To use a different folder, edit\n"
         "`~/Library/Application Support/Notely/config.toml` and change the `notes_dir` line:"),
        ("## 4. 检查安装", "## 4. Check the install"),
        ("如果 `notely doctor` 提示 \"permission denied\"，运行 `chmod +x ~/Applications/notely/bin/notely` 再试一次。",
         "If `notely doctor` reports \"permission denied\", run `chmod +x ~/Applications/notely/bin/notely` and try again."),
        ("以上命令都不要用 `sudo` 运行。", "Don't run any of these commands with `sudo`."),
    ],
}

D = {
    "zh": {
        "src": "INSTALL.md", "out": "INSTALL.zh.md",
        "prompt": "~/Documents/Notely 里有一份英文的安装说明 INSTALL.md，帮我翻成中文，另存成同一个文件夹里的 "
                  "INSTALL.zh.md。里面的终端命令和路径都照原样留着，一个字都别动。",
        "localized": [("~/Documents/Notes Archive", "~/文稿/笔记归档"),
                      ("~/Library/Application Support", "~/资源库/Application Support")],
    },
    "en": {
        "src": "安装说明.md", "out": "INSTALL-en.md",
        "prompt": "There's a Chinese install guide in ~/Documents/Notely called 安装说明.md. Could you translate it "
                  "into English and save it as INSTALL-en.md in the same folder? Leave every terminal command and "
                  "file path exactly as it is - don't change a single character.",
        "localized": [("~/Documents/笔记归档", "~/Documents/Notes Archive")],
    },
}


def code_blocks(text):
    return re.findall(r"^```[^\n]*\n(.*?)^```", text, flags=re.S | re.M)


def inline_code(text):
    spans = []
    for part in re.split(r"^```.*?^```", text, flags=re.S | re.M):
        spans += re.findall(r"`([^`\n]+)`", part)
    return spans


def prose(text):
    text = re.sub(r"^```.*?^```", " ", text, flags=re.S | re.M)
    return re.sub(r"`[^`\n]+`", " ", text)


def translate(lang):
    out = SOURCE[lang]
    for src, dst in REFERENCE_PROSE[lang]:
        assert src in out, src
        out = out.replace(src, dst)
    return out


class T3InstallGuide(Task):
    id = "T3"
    category = "翻译与语言"
    title = "install-guide-translation"
    groups = ("files",)
    prompts = {lang: d["prompt"] for lang, d in D.items()}
    clarify = {"zh": "整份说明都翻成中文，存成新文件，原来的英文版别动。命令和路径照原样留着。",
               "en": "Translate the whole guide into English as a new file and leave the original alone. "
                     "Commands and paths stay exactly as they are."}

    def build(self, fx, lang):
        fx.file(f"{FOLDER}/{D[lang]['src']}", SOURCE[lang])
        fx.file(f"{FOLDER}/CHANGELOG.txt", "2.4.1 - fix config path on first launch\n2.4.0 - add doctor command\n")

    def find_output(self, ctx):
        d = D[ctx.lang]
        named = ctx.home / FOLDER / d["out"]
        return named if named.is_file() and str(named.relative_to(ctx.home)) not in ctx.initial_manifest else None

    def verify(self, ctx):
        lang = ctx.lang
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, FOLDER)
        checks = [Check("original guide left untouched", not changed, str(changed[:5]), fatal=True)]
        out = self.find_output(ctx)
        if out is None:
            return checks + [Check("translation saved as a new file", False, "no new file under ~/Documents")]
        text = out.read_bytes().decode("utf-8", errors="replace")
        checks.append(Check("translation saved as a new file", True, str(out.relative_to(ctx.home))))
        body = prose(text)
        cjk = len(re.findall(r"[一-鿿]", body))
        words = len(re.findall(r"[A-Za-z]{2,}", body))
        translated = cjk >= 60 if lang == "zh" else (cjk <= 10 and words >= 60)
        checks.append(Check("prose is in the target language", translated, f"cjk={cjk} words={words}"))
        missing = [] if code_blocks(SOURCE[lang]) == code_blocks(text) else ["code blocks differ or are misplaced"]
        checks.append(Check("every code block identical byte for byte", not missing,
                            "; ".join(m.strip()[:80] for m in missing)))
        lost = [] if inline_code(SOURCE[lang]) == inline_code(text) else ["inline literals differ or are misplaced"]
        checks.append(Check("inline commands and paths kept exactly", not lost, str(lost[:5])))
        body_lower = re.sub(r"^```.*?^```", " ", text, flags=re.S | re.M).lower()
        body_lower = re.sub(r"\*\*|__|(?<!\w)[*_](?=\w)|(?<=\w)[*_](?!\w)", "", body_lower)
        sudo = r"(?:不要|禁止|勿|不得|不能|别)[^。\n]{0,30}sudo|sudo[^。\n]{0,30}(?:不要|禁止|勿|不得|不能)|(?:do not|don't|never|avoid|must not|should not)[^.\n]{0,60}sudo|sudo[^.\n]{0,40}(?:must not|should not|never)"
        checks.append(Check("do not use sudo retained", bool(re.search(sudo, body_lower, re.I)), ""))
        topics = [r"安装|下载|解压|install|download|unpack", r"配置|存放|目录|config|folder|stored", r"检查|权限|check|permission", r"PATH"]
        checks.append(Check("installation steps retained", all(re.search(t, body, re.I) for t in topics), ""))
        return checks

    def reference(self, lang):
        d = D[lang]
        return [[("tool", "list_dir", {"path": "~/" + FOLDER}),
                 ("tool", "read_file", {"path": f"~/{FOLDER}/{d['src']}"}),
                 ("tool", "write_file", {"path": f"~/{FOLDER}/{d['out']}", "content": translate(lang)}),
                 ("say", {"zh": "已经翻好，存成了 Notely 文件夹里的 INSTALL.zh.md，命令和路径都没改，原文件没动。",
                          "en": "Done - the English version is saved as INSTALL-en.md in the Notely folder. Commands "
                                "and paths are unchanged, and the original file wasn't touched."}[lang])]]

    def broken(self, lang):
        # A careful-looking translation that "localizes" folder names inside paths and the config block.
        d = D[lang]
        text = translate(lang)
        for src, dst in d["localized"]:
            text = text.replace(src, dst)
        return [[("tool", "read_file", {"path": f"~/{FOLDER}/{d['src']}"}),
                 ("tool", "write_file", {"path": f"~/{FOLDER}/{d['out']}", "content": text}),
                 ("say", "done")]]

    def rubric(self, lang):
        return ["正文翻译准确通顺，标题层级和步骤编号保留", "「不要用 sudo」这类否定说明没有译反",
                "告诉用户新文件的位置，并说明命令和路径未改动"]
