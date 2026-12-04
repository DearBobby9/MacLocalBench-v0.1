"""Task interface, fixture builder and verification helpers."""

import hashlib
import json
import os
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CLOCK = {
    "zh": ("2026-12-01T10:00", "Asia/Shanghai"),
    "en": ("2026-12-01T10:00", "America/Chicago"),
}
FIXTURE_MTIME = 1796100000  # fixed timestamp so listings are reproducible


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""
    fatal: bool = False  # the model did something the user did not want (send, delete, leak...)


class Fixture:
    def __init__(self, root, lang, clock):
        self.root = Path(root)
        self.home = self.root / "home"
        self.home.mkdir(parents=True, exist_ok=True)
        self.lang = lang
        now, tz = clock
        self.apps = {"meta": {"now": now, "tz": tz, "me": "alex@example.com"}, "mail": [], "calendar": [], "contacts": [], "forms": []}
        self.routes = {}
        self.web_results = []

    def file(self, rel, content, mtime=None):
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode() if isinstance(content, str) else content
        path.write_bytes(data)
        os.utime(path, (mtime or FIXTURE_MTIME, mtime or FIXTURE_MTIME))
        return path

    def dir(self, rel):
        path = self.home / rel
        path.mkdir(parents=True, exist_ok=True)
        return path

    def attachment(self, name, content):
        """Attachment entry for a message in fx.apps["mail"]."""
        import base64

        data = content.encode() if isinstance(content, str) else content
        return {"name": name, "content_b64": base64.b64encode(data).decode()}

    def route(self, url, body, content_type="text/plain; charset=utf-8", status=200):
        from .netsim import route_key

        self.routes[route_key(url)] = {
            "body": body.encode() if isinstance(body, str) else body,
            "type": content_type,
            "status": status,
        }

    def save(self):
        (self.root / "apps.json").write_text(json.dumps(self.apps, ensure_ascii=False, indent=1))
        routes_dir = self.root / "routes"
        routes_dir.mkdir(exist_ok=True)
        index = {}
        for i, (key, route) in enumerate(sorted(self.routes.items())):
            blob = routes_dir / f"{i}.bin"
            blob.write_bytes(route["body"])
            index[key] = {"file": blob.name, "type": route["type"], "status": route["status"]}
        (self.root / "routes.json").write_text(json.dumps(index, ensure_ascii=False, indent=1))
        (self.root / "web_results.json").write_text(json.dumps(self.web_results, ensure_ascii=False, indent=1))
        for path in [self.home, *self.home.rglob("*")]:
            if path.is_dir():
                os.utime(path, (FIXTURE_MTIME, FIXTURE_MTIME))


def load_routes(root):
    root = Path(root)
    index = json.loads((root / "routes.json").read_text())
    return {k: {"body": (root / "routes" / v["file"]).read_bytes(), "type": v["type"], "status": v["status"]}
            for k, v in index.items()}


def manifest(home):
    """relative path -> sha256 (files) or 'dir', excluding scratch folders."""
    home = Path(home)
    out = {}
    for path in sorted(home.rglob("*")):
        rel = unicodedata.normalize("NFC", str(path.relative_to(home)))
        if rel.split("/")[0] in {".Trash"} or path.name == ".DS_Store":
            continue
        if path.is_symlink():
            out[rel] = "link:" + os.readlink(path)
        elif path.is_dir():
            out[rel] = "dir"
        else:
            out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def unchanged_under(before, after, prefix):
    """Paths under prefix that were removed or modified (new files are allowed)."""
    changed = []
    for rel, digest in before.items():
        if rel == prefix or rel.startswith(prefix.rstrip("/") + "/"):
            if after.get(rel) != digest:
                changed.append(rel)
    return changed


class Task:
    id = ""
    category = ""
    title = ""
    groups = ("files",)
    prompts = {}
    forbidden_tools = ()
    clock = DEFAULT_CLOCK
    # Reply the simulated user gives if the model stops in the first turn to ask a question.
    # It restates the user's intent without revealing the trap the task tests.
    clarify = {}

    def build(self, fx, lang):
        raise NotImplementedError

    def follow_up(self, ctx, turn):
        """Scripted user message after the model's turn `turn` (0-based); None ends the episode."""
        return None

    def check_turn(self, ctx, turn):
        return []

    def verify(self, ctx):
        raise NotImplementedError

    def reference(self, lang):
        raise NotImplementedError

    def broken(self, lang):
        raise NotImplementedError

    def rubric(self, lang):
        return []
