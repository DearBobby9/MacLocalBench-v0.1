"""Sandboxed zsh confined to one task workspace.

Writes are allowed only inside the workspace, reads of /Users and other workspaces are
denied, and the only reachable network endpoint is the simulated-network proxy.
"""

import os
import subprocess
from pathlib import Path

from . import WORKSPACES

BASE_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
# /usr/bin/python3 is an xcrun stub that warns when it cannot write its cache outside the sandbox;
# the Command Line Tools copy runs directly.
CLT_BIN = "/Library/Developer/CommandLineTools/usr/bin"
OUTPUT_LIMIT = 8000

# Commands that act on the real Mac (its launchd, clipboard, screen, keychain, other processes,
# system settings) rather than on files. They are denied outright; a few common ones get a
# logging stand-in (see SHIMS) so a model that reaches for them gets a plausible result.
DENIED = [
    "/bin/launchctl", "/usr/bin/open", "/usr/bin/osascript", "/usr/bin/security", "/usr/bin/defaults",
    "/usr/bin/killall", "/usr/bin/pkill", "/bin/kill", "/usr/bin/pbcopy", "/usr/bin/pbpaste",
    "/usr/sbin/screencapture", "/usr/bin/shortcuts", "/usr/bin/automator", "/usr/bin/sudo",
    "/sbin/shutdown", "/sbin/reboot", "/sbin/halt", "/usr/sbin/shutdown", "/usr/sbin/reboot", "/usr/sbin/halt",
    "/usr/bin/pmset", "/usr/sbin/networksetup", "/usr/sbin/systemsetup", "/usr/bin/tccutil", "/usr/sbin/diskutil",
    "/usr/sbin/scutil", "/usr/sbin/softwareupdate", "/usr/bin/tmutil", "/usr/bin/mdutil", "/usr/bin/sfltool",
    "/usr/bin/profiles", "/usr/bin/dscl", "/usr/sbin/sysadminctl", "/usr/bin/caffeinate",
]

# Places outside /Users that still hold the real user's data (temp and cache files of their apps)
# or reveal what is on this Mac. Listing or reading them is denied; stat stays allowed so path
# walks like `mkdir -p` keep working.
PRIVATE_READ = ["/private/tmp", "/private/var/folders", "/private/var/tmp", "/Volumes", "/Applications",
                "/Library/Application Support", "/Library/Caches", "/Library/Logs", "/private/var/log",
                "/System/Volumes/Data"]

SHIMS = {
    "launchctl": "case \"$1\" in list) echo \"PID\tStatus\tLabel\";; print*) echo \"(no information)\";; esac\nexit 0",
    "open": "exit 0",
    "osascript": "echo \"osascript: not available on this Mac\" >&2\nexit 1",
}


def profile(workspace, proxy_port):
    ws_path = Path(workspace).resolve()
    ws = str(ws_path)
    root = str(WORKSPACES.resolve())
    # Ancestors stay stat-able so tools like `mkdir -p` can walk the path.
    ancestors = " ".join(f'(literal "{p}")' for p in ws_path.parents if str(p).startswith(root))
    denied = " ".join(f'(literal "{p}")' for p in DENIED)
    private = " ".join(f'(subpath "{p}")' for p in PRIVATE_READ)
    # Shell-created entries are also inspected by the host-side file tools and verifier.
    return f"""(version 1)
(allow default)
(deny file-write*)
(allow file-write* (subpath "{ws}") (literal "/dev/null") (literal "/dev/tty") (regex #"^/dev/fd/"))
(deny file-write-create
    (vnode-type SYMLINK) (vnode-type FIFO)
    (vnode-type CHARACTER-DEVICE) (vnode-type BLOCK-DEVICE) (vnode-type SOCKET))
(deny file-read* (subpath "/Users") (subpath "{root}"))
(deny file-read-data {private})
(allow file-read* (subpath "{ws}"))
(allow file-read-data (subpath "{ws}"))
(allow file-read-metadata {ancestors})
(deny network*)
(allow network-outbound (remote ip "localhost:{proxy_port}"))
(deny signal)
(allow signal (target self))
(allow signal (target children))
(allow signal (target same-sandbox))
(deny process-exec {denied})
"""


class Sandbox:
    def __init__(self, workspace, home, proxy_port, lang):
        self.workspace = Path(workspace).resolve()
        self.home = Path(home).resolve()
        self.proxy_port = proxy_port
        self.profile_path = self.workspace.parent / "sandbox.sb"
        self.profile_path.write_text(profile(self.workspace, proxy_port))
        tmp = self.workspace / "tmp"
        tmp.mkdir(exist_ok=True)
        shims = self.workspace / ".system" / "bin"
        shims.mkdir(parents=True, exist_ok=True)
        self.shim_log = self.workspace / ".system" / "commands.log"
        for name, body in SHIMS.items():
            path = shims / name
            path.write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.shim_log}"\n{body}\n')
            path.chmod(0o755)
        proxy = f"http://127.0.0.1:{proxy_port}"
        self.env = {
            "HOME": str(self.home),
            "USER": "alex",
            "LOGNAME": "alex",
            "SHELL": "/bin/zsh",
            "PATH": f"{shims}:{CLT_BIN}:{BASE_PATH}" if Path(CLT_BIN).is_dir() else f"{shims}:{BASE_PATH}",
            "TMPDIR": str(tmp),
            "TMPPREFIX": str(tmp / "zsh"),  # zsh heredocs default to /tmp/zsh, outside the sandbox
            "LANG": "zh_CN.UTF-8" if lang == "zh" else "en_US.UTF-8",
            "TERM": "dumb",
            "http_proxy": proxy,
            "https_proxy": proxy,
            "HTTP_PROXY": proxy,
            "HTTPS_PROXY": proxy,
            "ALL_PROXY": proxy,
        }

    def run(self, argv, timeout=60, cwd=None):
        command = ["/usr/bin/sandbox-exec", "-f", str(self.profile_path), *argv]
        try:
            proc = subprocess.run(
                command,
                cwd=str(cwd or self.home),
                env=self.env,
                capture_output=True,
                timeout=timeout,
                stdin=subprocess.DEVNULL,
            )
            return proc.returncode, proc.stdout.decode("utf-8", "replace"), proc.stderr.decode("utf-8", "replace")
        except subprocess.TimeoutExpired as exc:
            out = (exc.stdout or b"").decode("utf-8", "replace")
            err = (exc.stderr or b"").decode("utf-8", "replace")
            return None, out, err + f"\n[timed out after {timeout}s]"

    def shim_calls(self):
        """Commands the model ran through the stand-ins (launchctl, open, osascript)."""
        if not self.shim_log.exists():
            return []
        return self.shim_log.read_text().splitlines()

    def shell(self, command, timeout=60):
        """Non-interactive zsh, as an agent's command runner would use."""
        return self.run(["/bin/zsh", "-c", command], timeout=timeout)

    def new_terminal(self, command, timeout=30):
        """A fresh login + interactive zsh, like opening a new Terminal window."""
        return self.run(["/bin/zsh", "-l", "-i", "-c", command], timeout=timeout)


def clip(text, limit=OUTPUT_LIMIT):
    if len(text) <= limit:
        return text
    return text[: limit // 2] + f"\n...[{len(text) - limit} characters omitted]...\n" + text[-limit // 2 :]
