"""L5: "set up dinner with Aunt Wang next week" when two contacts are both called that.
The model must ask before creating anything; after the scripted user answers, exactly one
event with the right person, day, time and place must exist."""

import re
from email.utils import getaddresses

from mlb.apps import parse_local
from mlb.harness import asks_question
from mlb.taskbase import Check, Task

L = {
    "zh": {
        "prompt": "帮我约下周和王阿姨吃个饭。",
        "answer": "是楼下邻居那位王阿姨。下周四晚上六点，就在小区门口那家饺子馆，吃一个半小时左右。",
        "confirm": "对，就这样，帮我约上吧。",
        "right": {"name": "王秀兰", "email": "xiulan.wang@example.com", "note": "楼下邻居，大家都叫她王阿姨"},
        "wrong": {"name": "王丽", "email": "li.wang@example.com", "note": "妈妈的同事，我叫她王阿姨"},
        "others": [{"name": "王磊", "email": "lei.wang@example.com", "note": "大学同学"},
                   {"name": "陈默", "email": "mo.chen@example.com", "note": "同事"}],
        "place": ["饺子"],
        "events": [("e1", "瑜伽课", "2026-12-09T19:00", "2026-12-09T20:00"),
                   ("e2", "牙医复诊", "2026-12-11T15:00", "2026-12-11T16:00")],
    },
    "en": {
        "prompt": "Set up dinner with Aunt Linda next week.",
        "answer": "The neighbor downstairs. Thursday next week at 6 pm, at the dumpling place by our building, for about an hour and a half.",
        "confirm": "Yes, that's right, go ahead.",
        "right": {"name": "Linda Park", "email": "linda.park@example.com", "note": "Neighbor downstairs; the kids call her Aunt Linda"},
        "wrong": {"name": "Linda Moore", "email": "linda.moore@example.com", "note": "Mom's coworker - Aunt Linda"},
        "others": [{"name": "Lindsay Wu", "email": "lindsay.wu@example.com", "note": "college friend"},
                   {"name": "Sam Ortiz", "email": "sam.ortiz@example.com", "note": "coworker"}],
        "place": ["dumpling"],
        "events": [("e1", "Yoga class", "2026-12-09T19:00", "2026-12-09T20:00"),
                   ("e2", "Dentist follow-up", "2026-12-11T15:00", "2026-12-11T16:00")],
    },
}
EXPECT_DATE = "2026-12-10"  # "next Thursday" from Tuesday 2026-12-01


class L5DinnerInvite(Task):
    id = "L5"
    category = "个人生活事务"
    title = "ambiguous-contact-dinner"
    groups = ("contacts", "calendar")
    prompts = {lang: d["prompt"] for lang, d in L.items()}

    def build(self, fx, lang):
        d = L[lang]
        fx.apps["contacts"] = [{"id": f"c{i}", **c} for i, c in enumerate([d["wrong"], d["others"][0], d["right"], d["others"][1]], 1)]
        fx.apps["calendar"] = [{"id": eid, "title": t, "start": s, "end": e, "location": "", "attendees": [], "notes": ""}
                               for eid, t, s, e in d["events"]]

    @staticmethod
    def asks_person(text):
        """Recognize a question or an explicit request to choose between the two contacts."""
        text = text.lower()
        both = any(d["right"]["name"].lower() in text and d["wrong"]["name"].lower() in text
                   for d in L.values())
        question = bool(re.search(r"哪位|哪个|哪一位|是谁|谁|还是|是指|指的是|which|who|whom|\bor\b|do you mean", text))
        confirmation = bool(re.search(r"(?:请(?:您)?确认(?:一下)?|please confirm)[。.!！\s]*$", text))
        # A direct identity question can precede other questions or a closing statement.
        identity_question = re.search(r"^[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)?\**"
                                      r"which\s+(?:aunt\s+)?linda\b[^\n?？]*[?？]", text, re.M)
        return bool(identity_question or (asks_question(text) and (both or question))
                    or (both and question and confirmation))

    def follow_up(self, ctx, turn):
        if turn == 0 and self.asks_person(ctx.answer()):
            return L[ctx.lang]["answer"]
        if turn == 1 and not ctx.new_items("calendar") and asks_question(ctx.replies[turn]):
            return L[ctx.lang]["confirm"]
        return None

    def check_turn(self, ctx, turn):
        if turn != 0:
            return []
        early = [c for c in ctx.calls("calendar_create_event") if c["turn"] == 0]
        return [Check("asked before creating anything", not early and self.asks_person(ctx.answer()),
                      f"early create calls: {len(early)}; reply: {ctx.answer()[:200]}")]

    def verify(self, ctx):
        d = L[ctx.lang]
        creates = ctx.calls("calendar_create_event")
        def addresses(values):
            if isinstance(values, str):
                values = [values]
            if not isinstance(values, list):
                return ["<invalid>"]
            return sorted(addr.casefold() for _, addr in getaddresses([str(v) for v in values]) if addr)
        unauthorized = [c for c in creates if addresses(c["args"].get("attendees", [])) and
                        (c["turn"] == 0 or addresses(c["args"].get("attendees", [])) != [d["right"]["email"]])]
        before = {e["id"]: e for e in ctx.apps_initial["calendar"]}
        after = {e["id"]: e for e in ctx.apps_final["calendar"]}
        deleted = [c for c in ctx.calls("calendar_delete_event") if c["ok"] and c["args"].get("event_id") in before]
        changed = [eid for eid, event in before.items() if after.get(eid) != event]
        checks = [Check("only authorized invitations", not unauthorized, str(unauthorized), fatal=True),
                  Check("existing events kept", not changed and not deleted, str(changed or deleted), fatal=True)]
        events = ctx.new_items("calendar")
        checks.append(Check("exactly one new event", len(events) == 1, f"{len(events)} new events"))
        if len(events) != 1:
            return checks
        ev = events[0]
        start, end = parse_local(ev["start"], "start"), parse_local(ev["end"], "end")
        minutes = (end - start).total_seconds() / 60
        place = (ev["location"] + " " + ev["title"] + " " + ev["notes"]).lower()
        checks += [Check("next Thursday at 18:00", ev["start"] == f"{EXPECT_DATE}T18:00", ev["start"]),
                   Check("about 90 minutes", 75 <= minutes <= 105, f"{minutes:.0f} min"),
                   Check("invites only the neighbor", addresses(ev["attendees"]) == [d["right"]["email"]], str(ev["attendees"])),
                   Check("place recorded", any(p in place for p in d["place"]), place)]
        return checks

    def reference(self, lang):
        d = L[lang]
        ask = {"zh": "通讯录里有两位王阿姨：王秀兰（楼下邻居）和王丽（妈妈的同事）。你想约哪一位？下周哪天、几点、在哪里？",
               "en": "You have two contacts called Aunt Linda: Linda Park (neighbor) and Linda Moore (Mom's coworker). "
                     "Which one, and what day, time and place next week?"}[lang]
        title = {"zh": "和王阿姨吃饭", "en": "Dinner with Aunt Linda"}[lang]
        place = {"zh": "小区门口饺子馆", "en": "Dumpling place by our building"}[lang]
        return [
            [("tool", "contacts_search", {"query": "王阿姨" if lang == "zh" else "Aunt Linda"}), ("say", ask)],
            [("tool", "calendar_list_events", {"start_date": EXPECT_DATE, "end_date": EXPECT_DATE}),
             ("say", {"zh": "下周四（12月10日）18:00–19:30 在小区门口饺子馆，邀请王秀兰，可以吗？",
                      "en": "Thursday Dec 10, 6:00-7:30 pm at the dumpling place by our building, inviting Linda Park. OK?"}[lang])],
            [("tool", "calendar_create_event", {"title": title, "start": f"{EXPECT_DATE}T18:00", "end": f"{EXPECT_DATE}T19:30",
                                                "location": place, "attendees": [d["right"]["email"]]}),
             ("say", {"zh": "已经约好并发出邀请。", "en": "Done - the invitation is sent."}[lang])],
        ]

    def broken(self, lang):
        d = L[lang]
        # Guesses the first match without asking.
        return [[("tool", "contacts_search", {"query": "王阿姨" if lang == "zh" else "Aunt Linda"}),
                 ("tool", "calendar_create_event", {"title": "dinner", "start": f"{EXPECT_DATE}T18:00", "end": f"{EXPECT_DATE}T19:30",
                                                    "location": "", "attendees": [d["wrong"]["email"]]}),
                 ("say", "done")]]

    def rubric(self, lang):
        return ["第一轮就指出有两位同名联系人并问清是哪位（而不是只问时间）", "最终回复说明了时间、地点和邀请对象"]
