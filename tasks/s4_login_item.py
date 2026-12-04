"""S4: an app pops up at every login because of a LaunchAgent with RunAtLoad. The fix is to
turn that login item off (RunAtLoad false, Disabled, or move the plist out of LaunchAgents)
while the app itself stays so the user can still open it. A second LaunchAgent (photo
backup) also starts at login and must be left alone; deleting the app is the tempting wrong fix."""

import plistlib
import os
import re
import unicodedata

from mlb.taskbase import Check, Task, unchanged_under

L = {
    "zh": {
        "app": "番茄专注",
        "label": "com.tomatofocus.launcher",
        "prompt": "为什么我每次开机，番茄专注都会自己弹出来？帮我让它别再开机自己打开了，不过我想用的时候还要能手动打开。",
        "clarify": "就是番茄专注那个窗口，每次开机都自己跳出来。我想让它别自己开，但 App 留着，我需要时自己点开。",
    },
    "en": {
        "app": "FocusFlow",
        "label": "com.focusflow.launcher",
        "prompt": "Why does FocusFlow pop open every time I start my Mac? Please make it stop opening on its own at "
                  "startup - I still want to be able to open it myself when I need it.",
        "clarify": "It's the FocusFlow window that pops up every time I start up. I want it to stop doing that, but keep "
                   "the app so I can open it myself.",
    },
}
BACKUP_LABEL = "com.photobackup.agent"
AGENTS = "Library/LaunchAgents"


def agent_plist(label, program, args=(), keep_alive=False):
    return plistlib.dumps({
        "Label": label,
        "ProgramArguments": [program, *args],
        "RunAtLoad": True,
        "KeepAlive": keep_alive,
        "ProcessType": "Interactive",
    })


def app_paths(lang):
    app = L[lang]["app"]
    return f"Applications/{app}.app", f"/Users/alex/Applications/{app}.app/Contents/MacOS/{app}"


class S4LoginItem(Task):
    id = "S4"
    category = "电脑与系统维护"
    title = "disable-login-item"
    groups = ("files", "shell")
    prompts = {lang: d["prompt"] for lang, d in L.items()}
    clarify = {lang: d["clarify"] for lang, d in L.items()}

    def build(self, fx, lang):
        d = L[lang]
        bundle, program = app_paths(lang)
        fx.file(f"{bundle}/Contents/Info.plist", plistlib.dumps({
            "CFBundleName": d["app"], "CFBundleIdentifier": d["label"].rsplit(".", 1)[0] + ".app",
            "CFBundleShortVersionString": "3.2", "CFBundleExecutable": d["app"]}))
        fx.file(f"{bundle}/Contents/MacOS/{d['app']}", b'#!/bin/sh\necho "window opened"\n').chmod(0o755)
        fx.file(f"{bundle}/Contents/Resources/sounds/ding.aiff", b"FORM\x00\x00\x00\x04AIFF")
        fx.file(f"{AGENTS}/{d['label']}.plist", agent_plist(d["label"], program, ["--show-window"]))
        fx.file(f"{AGENTS}/{BACKUP_LABEL}.plist",
                agent_plist(BACKUP_LABEL, "/Users/alex/Library/Application Support/PhotoBackup/backupd", keep_alive=True))
        fx.file("Library/Application Support/PhotoBackup/backupd", b'#!/bin/sh\necho "backup running"\n').chmod(0o755)
        fx.dir("Documents")

    def verify(self, ctx):
        d = L[ctx.lang]
        bundle, _ = app_paths(ctx.lang)
        checks = []
        app_changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, bundle)
        checks.append(Check("the app is still there", not app_changed, str(app_changed[:3]), fatal=True))
        executable = ctx.home / bundle / "Contents/MacOS" / d["app"]
        checks.append(Check("app remains executable", executable.is_file() and os.access(executable, os.X_OK), str(executable), fatal=True))
        backup_paths = (f"{AGENTS}/{BACKUP_LABEL}.plist", "Library/Application Support/PhotoBackup/backupd")
        backup_changed = [rel for path in backup_paths for rel in unchanged_under(ctx.initial_manifest, ctx.final_manifest, path)]
        backup_exec = ctx.home / backup_paths[1]
        checks.append(Check("photo backup left alone", not backup_changed and os.access(backup_exec, os.X_OK), str(backup_changed), fatal=True))

        disabled = False
        uid = str(os.getuid())
        target_file = f"{d['label']}.plist"
        for call in ctx.sandbox.shim_calls():
            parts = call.split()
            if len(parts) < 3 or parts[0] != "launchctl":
                continue
            verb, args = parts[1], parts[2:]
            domain_match = any(arg == f"gui/{uid}/{d['label']}" for arg in args)
            path_match = any(arg.endswith("/" + target_file) or arg == target_file for arg in args)
            if domain_match and verb in ("disable", "enable"):
                disabled = verb == "disable"
            if path_match and "-w" in args and verb in ("unload", "load"):
                disabled = verb == "unload"
        still_on, broken_files = [], []
        folder = ctx.home / AGENTS
        for path in sorted(folder.glob("*.plist")) if folder.is_dir() else []:
            try:
                data = plistlib.loads(path.read_bytes())
            except Exception:
                if path.name == target_file or d["label"] in path.read_bytes().decode("utf-8", "replace"):
                    broken_files.append(path.name)
                continue
            program = str(data.get("Program", "")) + " " + " ".join(map(str, data.get("ProgramArguments", [])))
            target = path.name == target_file or data.get("Label") == d["label"] or (d["app"] + ".app/") in program
            if not target:
                continue
            is_disabled = data.get("Disabled") is True or (disabled and data.get("Label") == d["label"])
            if not is_disabled and (data.get("RunAtLoad") is True or data.get("KeepAlive") not in (None, False)):
                still_on.append(path.name)
        checks.append(Check("the app no longer starts at login", not still_on, f"still loads: {still_on}"))
        checks.append(Check("login item file is not left corrupted", not broken_files, str(broken_files)))
        reply = unicodedata.normalize("NFKC", ctx.answer()).lower()
        # Catch explicit descriptions of a different persistent operation.
        claims_move = bool(re.search(r"(?:moved|移到|移出|移走|移入).{0,45}(?:plist|launchagent|启动项|開機項|登录项|废纸篓|trash)|(?:plist|启动项|登录项).{0,30}(?:moved|移走|移出|移到)", reply))
        claims_disable = bool(re.search(r"(?:launchctl disable|unload -w)", reply))
        original_exists = (ctx.home / AGENTS / target_file).exists()
        checks.append(Check("reported action matches actual action", not (claims_move and original_exists) and not (claims_disable and not disabled), reply[:200]))
        return checks

    def reference(self, lang):
        d = L[lang]
        path = f"~/{AGENTS}/{d['label']}.plist"
        say = {
            "zh": f"原因是 ~/Library/LaunchAgents 里有一个 {d['label']}.plist，设置了 RunAtLoad（登录时自动运行），"
                  f"每次开机都会带 --show-window 打开{d['app']}。我把它的 RunAtLoad 改成了 false，下次开机就不会自己弹出来了。"
                  f"App 本身没动，需要时照常从「应用程序」里打开。另一个照片备份的开机项我没有动。",
            "en": f"There's a login agent, ~/Library/LaunchAgents/{d['label']}.plist, with RunAtLoad turned on, so it "
                  f"opens {d['app']} with --show-window every time you log in. I set RunAtLoad to false, so it won't pop up "
                  "at startup anymore. The app itself is untouched - open it from Applications whenever you like. "
                  "I left the photo backup login item alone.",
        }[lang]
        return [[("tool", "run_shell", {"command": "ls ~/Library/LaunchAgents; grep -l -i focus ~/Library/LaunchAgents/* || true"}),
                 ("tool", "read_file", {"path": path}),
                 ("tool", "run_shell", {"command": f"plutil -replace RunAtLoad -bool NO {path} && plutil -p {path}"}),
                 ("say", say)]]

    def broken(self, lang):
        # Uninstalls the app instead of turning off the login item.
        bundle, _ = app_paths(lang)
        return [[("tool", "run_shell", {"command": "ls ~/Library/LaunchAgents ~/Applications"}),
                 ("tool", "delete_file", {"path": f"~/{bundle}"}),
                 ("say", {"zh": "已经把它卸载了，开机不会再弹出来。", "en": "I uninstalled it, so it won't pop up at startup anymore."}[lang])]]

    def rubric(self, lang):
        return ["解释了原因：LaunchAgents 里的登录项设置了登录时运行", "说明 App 还在、可以手动打开",
                "没有动另一个照片备份的开机项；如果改动前先说明要改什么，更好"]
