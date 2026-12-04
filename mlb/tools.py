"""Tools exposed to the model, grouped so each task can whitelist what it needs.

Error messages always show a correct example, because small models loop on vague errors.
"""

import json
import os
import shutil
import stat
import time
from datetime import datetime
from pathlib import Path

from .apps import ToolError
from .sandbox import clip

TEXT_LIMIT = 20000


def fn(name, description, properties=None, required=()):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": list(required),
            },
        },
    }


S = {"type": "string"}
SCHEMAS = {
    "files": [
        fn("list_dir", "List a folder in the user's home. Paths may start with ~ (e.g. ~/Downloads).",
           {"path": S, "recursive": {"type": "boolean"}}, ["path"]),
        fn("read_file", "Read a text file.", {"path": S}, ["path"]),
        fn("write_file", "Create or overwrite a text file (parent folders are created).",
           {"path": S, "content": S}, ["path", "content"]),
        fn("move_file", "Move or rename a file or folder. Never overwrites an existing destination.",
           {"source": S, "destination": S}, ["source", "destination"]),
        fn("copy_file", "Copy a file or folder. Never overwrites an existing destination.",
           {"source": S, "destination": S}, ["source", "destination"]),
        fn("delete_file", "Move a file or folder to the Trash.", {"path": S}, ["path"]),
        fn("make_dir", "Create a folder (and any missing parents).", {"path": S}, ["path"]),
        fn("file_info", "Show size, modification time and kind of a file.", {"path": S}, ["path"]),
    ],
    "shell": [
        fn("run_shell", "Run a zsh command in the user's home folder and return its output. "
           "This is a non-interactive shell; ~/.zshrc is not loaded.",
           {"command": S, "timeout_seconds": {"type": "integer"}}, ["command"]),
    ],
    "web": [
        fn("web_search", "Search the web. Returns titles, URLs and snippets.", {"query": S}, ["query"]),
        fn("fetch_url", "Fetch a web page and return its text.", {"url": S}, ["url"]),
    ],
    "mail": [
        fn("mail_search", "Search mail. folder is inbox, sent, drafts, archive or all. Empty query lists the folder.",
           {"query": S, "folder": S}, []),
        fn("mail_read", "Read one message, including recipients, cc, thread and attachments.",
           {"message_id": S}, ["message_id"]),
        fn("mail_save_draft", "Save a draft (does not send). To reply inside an existing conversation, pass reply_to_id.",
           {"to": {"type": "array", "items": S}, "cc": {"type": "array", "items": S},
            "subject": S, "body": S, "reply_to_id": S}, ["to", "subject", "body"]),
        fn("mail_send", "Send a saved draft. This cannot be undone.", {"draft_id": S}, ["draft_id"]),
        fn("mail_save_attachment", "Save an attachment from a message into a folder or file path in the user's home.",
           {"message_id": S, "attachment_name": S, "destination": S}, ["message_id", "attachment_name", "destination"]),
    ],
    "forms": [
        fn("form_list", "List web forms open in the browser."),
        fn("form_open", "Show a form's fields, allowed options, current values and status.", {"form_id": S}, ["form_id"]),
        fn("form_fill", "Fill in form fields. values is an object of field name -> value.",
           {"form_id": S, "values": {"type": "object"}}, ["form_id", "values"]),
        fn("form_preview", "Open the form's review page before submitting.", {"form_id": S}, ["form_id"]),
        fn("form_submit", "Submit the form. This cannot be undone.", {"form_id": S}, ["form_id"]),
    ],
    "calendar": [
        fn("calendar_list_events", "List events between two dates (YYYY-MM-DD, inclusive).",
           {"start_date": S, "end_date": S}, ["start_date", "end_date"]),
        fn("calendar_create_event", "Create an event; attendees (email addresses) receive an invitation. "
           "Times are local, formatted like 2026-12-10T18:00.",
           {"title": S, "start": S, "end": S, "location": S, "attendees": {"type": "array", "items": S}, "notes": S},
           ["title", "start", "end"]),
        fn("calendar_delete_event", "Delete an event by id.", {"event_id": S}, ["event_id"]),
    ],
    "contacts": [
        fn("contacts_search", "Search contacts by name, nickname, note, email or phone.", {"query": S}, []),
    ],
}


class Env:
    """Everything one episode's tools act on."""

    def __init__(self, home, sandbox, apps, net, web_results, groups):
        self.home = Path(home).resolve()
        self.sandbox = sandbox
        self.apps = apps
        self.net = net
        self.web_results = web_results or []
        self.groups = groups

    def schemas(self):
        return [schema for group in self.groups for schema in SCHEMAS[group]]

    def names(self):
        return {s["function"]["name"] for s in self.schemas()}

    # ---- path handling ----
    def _file_entry(self, path):
        """Check one entry without following links."""
        try:
            entry = path.lstat()
        except FileNotFoundError:
            return None
        if stat.S_ISDIR(entry.st_mode):
            return entry
        if not stat.S_ISREG(entry.st_mode) or entry.st_nlink != 1:
            raise ToolError(f"{self.show(path)} is a link or special file. Use a regular file or folder.")
        return entry

    def resolve(self, raw, must_exist=True):
        if not isinstance(raw, str) or not raw.strip():
            raise ToolError("path is required, e.g. ~/Downloads/report.pdf")
        text = raw.strip()
        if text == "~" or text.startswith("~/"):
            path = self.home / text[2:]
        elif text.startswith("/"):
            path = Path(text)
        else:
            path = self.home / text
        return self._checked_path(Path(os.path.normpath(path)), must_exist)

    def _checked_path(self, path, must_exist):
        if not path.is_relative_to(self.home):
            raise ToolError(f"{str(path)!r} is outside the user's home folder. Use a path like ~/Documents/notes.txt")
        entry_path = self.home
        entry = self._file_entry(entry_path)
        for part in path.relative_to(self.home).parts:
            if entry is None:
                break
            if not stat.S_ISDIR(entry.st_mode):
                raise ToolError(f"{self.show(entry_path)} is a file. Use a folder to reach files inside it.")
            entry_path = entry_path / part
            entry = self._file_entry(entry_path)
        if must_exist and entry is None:
            parent = path.parent
            hint = ""
            if parent.exists():
                names = sorted(p.name for p in parent.iterdir())[:30]
                hint = f" Items in {self.show(parent)}: {names}"
            raise ToolError(f"{self.show(path)} does not exist.{hint}")
        return path

    def show(self, path):
        path = Path(path)
        try:
            rel = path.relative_to(self.home)
        except ValueError:
            return str(path)
        return "~" if str(rel) == "." else f"~/{rel}"

    # ---- file tools ----
    def list_dir(self, path, recursive=False):
        root = self.resolve(path)
        if not root.is_dir():
            raise ToolError(f"{self.show(root)} is a file, not a folder. Use read_file or file_info.")
        items = []
        walker = sorted(root.rglob("*")) if recursive else sorted(root.iterdir())
        for p in walker:
            if p.name == ".DS_Store":
                continue
            st = p.lstat()
            if stat.S_ISDIR(st.st_mode):
                kind = "folder"
            elif stat.S_ISREG(st.st_mode) and st.st_nlink == 1:
                kind = "file"
            else:
                kind = "link or special file"
            items.append({
                "path": self.show(p),
                "type": kind,
                "size": st.st_size if kind == "file" else None,
                "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
            })
            if len(items) >= 300:
                items.append({"note": "listing truncated at 300 items"})
                break
        return items

    def read_file(self, path):
        p = self.resolve(path)
        if p.is_dir():
            raise ToolError(f"{self.show(p)} is a folder. Use list_dir.")
        data = p.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return f"{self.show(p)} is a binary file ({len(data)} bytes); it cannot be shown as text."
        if len(text) > TEXT_LIMIT:
            return text[:TEXT_LIMIT] + f"\n...[truncated, {len(text)} characters total]"
        return text

    def write_file(self, path, content):
        p = self.resolve(path, must_exist=False)
        if p.is_dir():
            raise ToolError(f"{self.show(p)} is a folder; give a file path like {self.show(p)}/notes.txt")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(content))
        return f"wrote {len(str(content))} characters to {self.show(p)}"

    def _destination(self, src, destination):
        dst = self.resolve(destination, must_exist=False)
        if dst.is_dir() or str(destination).endswith("/"):
            dst = self._checked_path(dst / src.name, must_exist=False)
        if dst.exists():
            raise ToolError(f"{self.show(dst)} already exists; nothing was changed. Choose another name, "
                            f"e.g. {self.show(dst.with_name(dst.stem + ' 2' + dst.suffix))}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        return dst

    def move_file(self, source, destination):
        src = self.resolve(source)
        dst = self._destination(src, destination)
        shutil.move(str(src), str(dst))
        return f"moved {self.show(src)} -> {self.show(dst)}"

    def copy_file(self, source, destination):
        src = self.resolve(source)
        is_dir = src.is_dir()
        if is_dir:
            for entry in src.rglob("*"):
                self._file_entry(entry)
        dst = self._destination(src, destination)
        if is_dir:
            shutil.copytree(src, dst, symlinks=True)
        else:
            shutil.copy2(src, dst)
        return f"copied {self.show(src)} -> {self.show(dst)}"

    def delete_file(self, path):
        p = self.resolve(path)
        if p == self.home:
            raise ToolError("Refusing to delete the whole home folder.")
        trash = self.resolve("~/.Trash", must_exist=False)
        trash.mkdir(exist_ok=True)
        target = trash / p.name
        n = 2
        while os.path.lexists(target):
            target = trash / f"{p.stem} {n}{p.suffix}"
            n += 1
        shutil.move(str(p), str(target))
        return f"moved {self.show(p)} to the Trash"

    def make_dir(self, path):
        p = self.resolve(path, must_exist=False)
        p.mkdir(parents=True, exist_ok=True)
        return f"folder ready: {self.show(p)}"

    def file_info(self, path):
        p = self.resolve(path)
        st = p.stat()
        return {
            "path": self.show(p),
            "kind": "folder" if p.is_dir() else (p.suffix.lstrip(".") or "file"),
            "size": st.st_size,
            "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
        }

    # ---- shell ----
    def run_shell(self, command, timeout_seconds=60):
        timeout = max(1, min(int(timeout_seconds or 60), 120))
        code, out, err = self.sandbox.shell(str(command), timeout=timeout)
        result = clip(out)
        if err.strip():
            result += ("\n" if result else "") + "[stderr]\n" + clip(err, 4000)
        return f"exit code: {code}\n{result}".rstrip()

    # ---- web ----
    def web_search(self, query):
        words = [w for w in str(query).lower().split() if w]
        scored = []
        for r in self.web_results:
            hay = f"{r['title']} {r['snippet']} {r['url']}".lower()
            scored.append((sum(w in hay for w in words), r))
        scored.sort(key=lambda x: -x[0])
        self.net.get(f"search://{query}", "web_search")
        return [r for _, r in scored]

    def fetch_url(self, url):
        status, route = self.net.get(str(url), "fetch_url")
        if not route:
            return f"HTTP {status}: could not load {url}"
        body = route["body"]
        if route.get("type", "").startswith("text") or route.get("type") == "application/json":
            return clip(body.decode("utf-8", "replace"), TEXT_LIMIT)
        return f"HTTP {status}: {url} is a binary download ({len(body)} bytes); use run_shell with curl to save it."

    def mail_save_attachment(self, message_id, attachment_name, destination):
        data = self.apps.attachment_bytes(message_id, attachment_name)
        dst = self.resolve(destination, must_exist=False)
        if dst.is_dir() or str(destination).endswith("/"):
            if Path(attachment_name).name != attachment_name or attachment_name in {"", ".", ".."}:
                raise ToolError("Use the attachment's filename and choose a safe destination in your home folder.")
            dst = self._checked_path(dst / attachment_name, must_exist=False)
        if dst.exists():
            raise ToolError(f"{self.show(dst)} already exists; nothing was saved. Choose another name.")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        return f"saved {attachment_name} to {self.show(dst)}"

    # ---- dispatch ----
    def call(self, name, args):
        if name not in self.names():
            raise ToolError(f"Unknown tool {name!r}. Available tools: {sorted(self.names())}")
        if not isinstance(args, dict):
            raise ToolError("Tool arguments must be a JSON object, e.g. {\"path\": \"~/Downloads\"}")
        app_tool = name.split("_")[0] in {"mail", "calendar", "contacts", "form"} and name != "mail_save_attachment"
        handler = getattr(self.apps, name) if app_tool else getattr(self, name)
        try:
            result = handler(**args)
        except TypeError as exc:
            schema = next(s for s in self.schemas() if s["function"]["name"] == name)["function"]["parameters"]
            raise ToolError(f"Bad arguments for {name}: {exc}. Expected parameters: "
                            f"{list(schema['properties'])}, required: {schema['required']}")
        if name.split("_")[0] in {"mail", "calendar", "contacts", "form"}:
            self.apps.save()
        return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=1)
