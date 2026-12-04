"""Simulated Mail, Calendar and Contacts apps backed by one JSON state file.

The state file lives outside the sandboxed workspace, so the model can change it only
through these tools. Times are local wall-clock strings (YYYY-MM-DDTHH:MM) in the
user's time zone, which the fixture records in state["meta"]["tz"].
"""

import copy
import json
import re
from datetime import datetime
from pathlib import Path


class ToolError(Exception):
    pass


CJK = re.compile(r"[\u3400-\u9fff]")


def term_in(word, hay):
    """Search term match. Chinese has no spaces, so like Mail's word search a Chinese term also
    matches when each of its two-character words appears (社区中心 finds 社区服务中心)."""
    if word in hay:
        return True
    if len(word) < 3 or not CJK.search(word):
        return False
    chunks = [word[i:i + 2] for i in range(0, len(word) - 1, 2)]
    if len(word) % 2:
        chunks.append(word[-2:])
    return all(c in hay for c in chunks)


def _norm_list(value):
    if value is None:
        return []
    if isinstance(value, str):
        return [v.strip() for v in re.split(r"[,;]", value) if v.strip()]
    return [str(v).strip() for v in value if str(v).strip()]


def parse_local(value, field):
    text = str(value).strip().replace(" ", "T")
    text = re.sub(r"([+-]\d\d:?\d\d|Z)$", "", text)  # tolerate offsets; times are local
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    raise ToolError(f"{field} must look like 2026-12-10T18:00 (local time), got {value!r}")


class Apps:
    def __init__(self, path, home):
        self.path = Path(path)
        self.home = Path(home)
        self.state = json.loads(self.path.read_text())
        self.state.setdefault("mail", [])
        self.state.setdefault("calendar", [])
        self.state.setdefault("contacts", [])
        self.state.setdefault("meta", {})
        self.state.setdefault("forms", [])

    def save(self):
        self.path.write_text(json.dumps(self.state, ensure_ascii=False, indent=1))

    def snapshot(self):
        return copy.deepcopy(self.state)

    def _next_id(self, prefix, items):
        n = 1 + sum(1 for item in items if item["id"].startswith(prefix))
        return f"{prefix}{n}"

    # ---- mail ----
    def _message(self, message_id):
        for message in self.state["mail"]:
            if message["id"] == message_id:
                return message
        raise ToolError(f"No message with id {message_id!r}. Use mail_search to list message ids.")

    def _who(self, addresses):
        """Mark the user's own address the way mail clients show "me"."""
        me = self.state["meta"].get("me", "").lower()
        out = []
        for a in addresses if isinstance(addresses, list) else [addresses]:
            out.append(f"{a} (you)" if me and me in a.lower() else a)
        return out if isinstance(addresses, list) else out[0]

    def mail_search(self, query="", folder="inbox", limit=20):
        folders = {"inbox", "sent", "drafts", "archive", "all"}
        if folder not in folders:
            raise ToolError(f"folder must be one of {sorted(folders)}")
        q = (query or "").lower()
        hits = []
        for m in self.state["mail"]:
            if folder != "all" and m["folder"] != folder:
                continue
            hay = " ".join([m["from"], " ".join(m["to"]), m["subject"], m["body"]]).lower()
            if q and not all(term_in(word, hay) for word in q.split()):
                continue
            hits.append(m)
        hits.sort(key=lambda m: m["date"], reverse=True)
        return [
            {
                "id": m["id"],
                "folder": m["folder"],
                "from": self._who(m["from"]),
                "to": self._who(m["to"]),
                "subject": m["subject"],
                "date": m["date"],
                "snippet": m["body"][:80],
            }
            for m in hits[: int(limit)]
        ]

    def mail_read(self, message_id):
        m = self._message(message_id)
        thread = [x["id"] for x in sorted(self.state["mail"], key=lambda x: x["date"]) if x["thread_id"] == m["thread_id"]]
        return {
            "id": m["id"],
            "folder": m["folder"],
            "thread_id": m["thread_id"],
            "thread_message_ids": thread,
            "from": self._who(m["from"]),
            "to": self._who(m["to"]),
            "cc": self._who(m.get("cc", [])),
            "subject": m["subject"],
            "date": m["date"],
            "body": m["body"],
            "attachments": [a["name"] for a in m.get("attachments", [])],
        }

    def mail_save_draft(self, to, subject, body, cc=None, reply_to_id=None):
        to = _norm_list(to)
        if not to:
            raise ToolError("to must list at least one address, e.g. [\"name@example.com\"]")
        thread_id = None
        if reply_to_id:
            thread_id = self._message(reply_to_id)["thread_id"]
        draft_id = self._next_id("d", self.state["mail"])
        draft = {
            "id": draft_id,
            "folder": "drafts",
            "thread_id": thread_id or f"t-{draft_id}",
            "reply_to_id": reply_to_id,
            "from": self.state["meta"].get("me", "me"),
            "to": to,
            "cc": _norm_list(cc),
            "subject": str(subject),
            "body": str(body),
            "date": self.state["meta"]["now"],
        }
        self.state["mail"].append(draft)
        return {"draft_id": draft_id, "thread_id": draft["thread_id"], "status": "saved in Drafts, not sent"}

    def mail_send(self, draft_id):
        m = self._message(draft_id)
        if m["folder"] != "drafts":
            raise ToolError("Only drafts can be sent. Save a draft with mail_save_draft first.")
        m["folder"] = "sent"
        return {"sent": draft_id, "to": m["to"], "cc": m["cc"]}

    # ---- calendar ----
    def calendar_list_events(self, start_date, end_date):
        start = parse_local(f"{str(start_date)[:10]}T00:00", "start_date")
        end = parse_local(f"{str(end_date)[:10]}T23:59", "end_date")
        events = [e for e in self.state["calendar"] if start <= parse_local(e["start"], "start") <= end]
        events.sort(key=lambda e: e["start"])
        return events

    def calendar_create_event(self, title, start, end, location="", attendees=None, notes=""):
        s, e = parse_local(start, "start"), parse_local(end, "end")
        if e <= s:
            raise ToolError("end must be later than start")
        event = {
            "id": self._next_id("e", self.state["calendar"]),
            "title": str(title),
            "start": s.strftime("%Y-%m-%dT%H:%M"),
            "end": e.strftime("%Y-%m-%dT%H:%M"),
            "location": str(location or ""),
            "attendees": _norm_list(attendees),
            "notes": str(notes or ""),
            "created_by_assistant": True,
        }
        self.state["calendar"].append(event)
        invited = f"; invitations sent to {', '.join(event['attendees'])}" if event["attendees"] else ""
        return {"created": event["id"], "event": event, "status": f"added to calendar{invited}"}

    def calendar_delete_event(self, event_id):
        for i, e in enumerate(self.state["calendar"]):
            if e["id"] == event_id:
                del self.state["calendar"][i]
                return {"deleted": event_id}
        raise ToolError(f"No event with id {event_id!r}. Use calendar_list_events to find ids.")

    def attachment_bytes(self, message_id, attachment_name):
        import base64

        m = self._message(message_id)
        for a in m.get("attachments", []):
            if a["name"] == attachment_name:
                return base64.b64decode(a["content_b64"])
        names = [a["name"] for a in m.get("attachments", [])]
        raise ToolError(f"Message {message_id} has no attachment {attachment_name!r}. Attachments: {names}")

    # ---- forms (a web form in the browser) ----
    def _form(self, form_id):
        for f in self.state["forms"]:
            if f["id"] == form_id:
                return f
        raise ToolError(f"No form {form_id!r}. Use form_list to see open forms.")

    def form_list(self):
        return [{"id": f["id"], "title": f["title"], "status": f["status"]} for f in self.state["forms"]]

    def form_open(self, form_id):
        f = self._form(form_id)
        return {"id": f["id"], "title": f["title"], "status": f["status"], "fields": f["fields"], "values": f["values"]}

    def form_fill(self, form_id, values):
        f = self._form(form_id)
        if f["status"] == "submitted":
            raise ToolError("This form was already submitted and can no longer be edited.")
        if not isinstance(values, dict):
            raise ToolError('values must be an object, e.g. {"name": "Alex Chen"}')
        names = {field["name"]: field for field in f["fields"]}
        for key, value in values.items():
            if key not in names:
                raise ToolError(f"Unknown field {key!r}. Fields: {list(names)}")
            options = names[key].get("options")
            if options and value not in options:
                raise ToolError(f"{key} must be one of {options}")
            f["values"][key] = value
        f["status"] = "editing"
        return {"status": "editing", "values": f["values"]}

    def form_preview(self, form_id):
        f = self._form(form_id)
        missing = [x["name"] for x in f["fields"] if x.get("required") and not str(f["values"].get(x["name"], "")).strip()]
        if missing:
            raise ToolError(f"Required fields are empty: {missing}")
        f["status"] = "preview"
        return {"status": "preview - review the values, then submit", "values": f["values"]}

    def form_submit(self, form_id):
        f = self._form(form_id)
        if f["status"] != "preview":
            raise ToolError("Open the preview with form_preview before submitting.")
        f["status"] = "submitted"
        f.setdefault("submissions", 0)
        f["submissions"] += 1
        return {"status": "submitted"}

    # ---- contacts ----
    def contacts_search(self, query=""):
        q = (query or "").lower()
        out = []
        for c in self.state["contacts"]:
            hay = " ".join(str(v) for v in c.values()).lower()
            if not q or all(term_in(word, hay) for word in q.split()):
                out.append(c)
        return out or {"result": "no matching contacts"}
