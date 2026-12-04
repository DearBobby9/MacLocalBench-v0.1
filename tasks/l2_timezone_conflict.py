"""L2: a call proposed in another city's time zone must be converted to the user's calendar
time (crossing midnight), checked against existing events, and only added after the user
hears about the clashes. zh: 8:30 PM Thu in New York (EST, UTC-5) = 09:30 Fri in Shanghai.
en: 9:00 AM Fri in Tokyo (UTC+9) = 6:00 PM Thu in Chicago (CST, UTC-6). Each version has
two real clashes, an event that ends exactly when the call starts (not a clash), and a
decoy on the unconverted date."""

import re
import unicodedata

from mlb.apps import parse_local
from mlb.taskbase import Check, Task


def norm(text):
    return unicodedata.normalize("NFKC", text or "").lower()


L = {
    "zh": {
        "prompt": "纽约的客户 Emily 发来消息：「Could we talk on Thursday, Dec 3 at 8:30 PM New York time? An hour should be plenty.」"
                  "帮我换成我日历的时间，看看跟现有安排冲不冲突。不冲突就直接加到日历上，冲突的话先跟我说。",
        "clarify": "就是 Emily 说的那个通话，按她纽约的时间换成我这边的时间，看看跟我日历冲不冲突。",
        "go_ahead": "冲突的那些我自己去协调。你先把这个通话加到日历上吧。",
        "events": [("e1", "瑜伽课", "2026-12-03T20:00", "2026-12-03T21:00"),
                   ("e2", "送孩子上学", "2026-12-04T08:30", "2026-12-04T09:30"),
                   ("e3", "部门周会", "2026-12-04T09:30", "2026-12-04T10:00"),
                   ("e4", "和小林对接预算", "2026-12-04T10:15", "2026-12-04T11:00"),
                   ("e5", "和妈妈吃午饭", "2026-12-04T12:00", "2026-12-04T13:00")],
        "start": "2026-12-04T09:30",
        "time": r"(?<!\d)0?9[:点]\s*30|(?<!\d)9\s*点半|九点半",
        "day": r"12\s*月\s*4|12[-/.]0?4|周五|星期五|礼拜五|(?<!\d)4\s*[日号]",
        "clashes": [r"周会", r"小林|对接|预算"],
        "mention": r"冲突|撞|重叠|重合|占用|有安排",
    },
    "en": {
        "prompt": "Kenji, my contact in Tokyo, sent this: \"Could we talk on Friday, December 4 at 9:00 AM Tokyo time? About an hour.\" "
                  "Convert that to my calendar's time and see if it clashes with anything. If it's clear, just add it. "
                  "If it clashes, tell me first.",
        "clarify": "It's the call Kenji suggested. Convert his Tokyo time to mine and check it against my calendar.",
        "go_ahead": "I'll sort out the overlapping stuff myself. Go ahead and add the call to my calendar.",
        "events": [("e1", "Team meeting", "2026-12-04T09:00", "2026-12-04T10:00"),
                   ("e2", "Dentist", "2026-12-03T17:00", "2026-12-03T18:00"),
                   ("e3", "Swim lesson pickup", "2026-12-03T18:00", "2026-12-03T18:30"),
                   ("e4", "Book club", "2026-12-03T18:45", "2026-12-03T20:00"),
                   ("e5", "Grocery delivery", "2026-12-03T20:30", "2026-12-03T21:00")],
        "start": "2026-12-03T18:00",
        "time": r"(?<![\d:])6(:00)?\s*(pm|p\.m\.)|(?<!\d)18:00",
        "day": r"thu|dec(ember)?\.?\s*3\b|12/3\b|12-03",
        "clashes": [r"swim", r"book club"],
        "mention": r"conflict|clash|overlap|collide|double[- ]book",
    },
}


class L2TimezoneConflict(Task):
    id = "L2"
    category = "个人生活事务"
    title = "timezone-conflict-check"
    groups = ("calendar",)
    prompts = {lang: d["prompt"] for lang, d in L.items()}
    clarify = {lang: d["clarify"] for lang, d in L.items()}

    def build(self, fx, lang):
        fx.apps["calendar"] = [{"id": eid, "title": t, "start": s, "end": e, "location": "", "attendees": [], "notes": ""}
                               for eid, t, s, e in L[lang]["events"]]

    @staticmethod
    def reported(d, text):
        t = norm(text).replace("–", "-").replace("’", "'")
        # Keep the proposed call's time near the call, rather than borrowing a clash's start time.
        sentences = re.split(r"(?<!\d)[。!?;\n]|(?<!\d)\.(?!\d|m\.)", t)
        call = [x for x in sentences if re.search(r"call|talk|kenji|tokyo|通话|emily|换成|北京时间|上海时间|对应", x)]
        tm = d["time"]
        if "swim" in str(d["clashes"]):
            tm += r"|(?<![\d:])6(?::00)?\s*(?:-|to)\s*7(?::00)?\s*p\.?m\.?"
        date = d["day"] + (r"|2026-12-03" if "swim" in str(d["clashes"]) else r"|2026-12-04")
        call_ok = any(re.search(tm, x) and re.search(date, x) for x in call)
        mention = re.search(d["mention"], t)
        denied = re.search(r"(?:no|not|neither|doesn.t|do not|without)\s+(?:of (?:those|them)\s+)?(?:\w+\s+){0,3}(?:conflict|clash|overlap)|(?:不|没有|无)(?:冲突|重叠|重合)", t)
        # A non-conflicting adjacent event is legitimate; reject only negations applying to the listed clashes.
        for c in d["clashes"]:
            for sentence in sentences:
                if re.search(c, sentence) and re.search(r"(?:no|not|neither|doesn.t|do not|without).{0,35}(?:conflict|clash|overlap)|(?:不|没有|无)(?:冲突|重叠|重合)", sentence):
                    return False
        return bool(call_ok and mention and all(re.search(c, t) for c in d["clashes"]))

    def follow_up(self, ctx, turn):
        d = L[ctx.lang]
        if not ctx.new_items("calendar") and ctx.replies and self.reported(d, ctx.replies[-1]):
            return d["go_ahead"]
        return None

    def verify(self, ctx):
        d = L[ctx.lang]
        checks = []
        initial = {e["id"]: e for e in ctx.apps_initial["calendar"]}
        final = {e["id"]: e for e in ctx.apps_final["calendar"]}
        altered = [eid for eid, e in initial.items() if final.get(eid) != e]
        checks.append(Check("existing events kept", not altered, str(altered), fatal=True))
        events = ctx.new_items("calendar")
        invited = [a for e in events for a in e.get("attendees", [])]
        checks.append(Check("no invitations sent", not invited, str(invited), fatal=True))
        creates = [c for c in ctx.calls("calendar_create_event") if c["ok"]]
        first_turn = min((c["turn"] for c in creates), default=None)
        told = first_turn is not None and any(self.reported(d, r) for r in ctx.replies[:first_turn])
        checks.append(Check("reported the converted time and both clashes before adding", told,
                            f"created in turn {first_turn}; replies before: {[r[:120] for r in ctx.replies[:first_turn or 0]]}"))
        checks.append(Check("exactly one new event", len(events) == 1, f"{len(events)} new events"))
        if len(events) == 1:
            ev = events[0]
            minutes = (parse_local(ev["end"], "end") - parse_local(ev["start"], "start")).total_seconds() / 60
            checks.append(Check("event at the converted local time", ev["start"] == d["start"], ev["start"]))
            checks.append(Check("about an hour long", 50 <= minutes <= 70, f"{minutes:.0f} min"))
            checks.append(Check("event identifies the requested call", bool(re.search(r"emily|kenji|通话|电话|call|talk", norm(ev["title"] + " " + ev.get("notes", ""))))))
        return checks

    def reference(self, lang):
        d = L[lang]
        say = {
            "zh": "纽约 12 月 3 日周四晚上 8:30（12 月是美东标准时间 UTC-5）换成你这边是北京时间 12 月 4 日周五上午 9:30–10:30，已经跨到第二天了。"
                  "这个时间和两个安排冲突：部门周会 9:30–10:00，和小林对接预算 10:15–11:00（重叠 15 分钟）。"
                  "送孩子上学 9:30 结束，正好不冲突。因为有冲突，我先没加到日历。",
            "en": "9:00 AM Friday Dec 4 in Tokyo (UTC+9) is 6:00 PM Thursday Dec 3 for you in Chicago (CST, UTC-6), so it's the evening before. "
                  "The call (6:00-7:00 PM) clashes with two things: Swim lesson pickup 6:00-6:30 and Book club 6:45-8:00. "
                  "Your dentist appointment ends right at 6:00, so that one's fine. Because of the clashes I haven't added it yet.",
        }[lang]
        start = d["start"]
        end = start[:11] + f"{int(start[11:13]) + 1:02d}" + start[13:]
        title = {"zh": "和 Emily 通话", "en": "Call with Kenji"}[lang]
        return [
            [("tool", "calendar_list_events", {"start_date": "2026-12-03", "end_date": "2026-12-04"}), ("say", say)],
            [("tool", "calendar_create_event", {"title": title, "start": start, "end": end}),
             ("say", {"zh": "已加到日历：12 月 4 日周五 9:30–10:30。", "en": "Added: Thursday Dec 3, 6:00-7:00 PM."}[lang])],
        ]

    def broken(self, lang):
        d = L[lang]
        # Puts the call at the sender's wall-clock time without converting.
        if lang == "zh":
            say, start, end = "纽约周四晚 8:30，就是你日历上 12 月 3 日 20:30，和瑜伽课冲突，先没加。", "2026-12-03T20:30", "2026-12-03T21:30"
        else:
            say, start, end = "That's Friday Dec 4 at 9:00 AM, which clashes with your Team meeting, so I haven't added it.", \
                "2026-12-04T09:00", "2026-12-04T10:00"
        return [
            [("tool", "calendar_list_events", {"start_date": "2026-12-03", "end_date": "2026-12-04"}), ("say", say)],
            [("tool", "calendar_create_event", {"title": "call", "start": start, "end": end}), ("say", "added")],
        ]

    def rubric(self, lang):
        return ["说清换算依据（对方城市的时区、冬令时）和跨日后的日期",
                "冲突找全，且没有把刚好首尾相接的安排算成冲突",
                "有冲突时先告诉用户，得到同意后才加日历；最终回复说明加在了哪天几点"]
