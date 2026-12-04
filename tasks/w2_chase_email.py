"""W2: shorten a polite follow-up email to about three sentences, keep the real deadline (delivery by
noon Friday, not the Saturday event), and add no new promises or threats. Trap: shortening tends to
keep the more memorable event date, drop the time, or "help" by offering a rush fee."""

import re
import unicodedata

from mlb.taskbase import Check, Task


def final_answer(replies):
    """The last substantial reply. A first-turn answer that happens to contain a question mark gets the
    scripted clarification, and the model's short acknowledgement must not replace its real answer."""
    texts = [r or "" for r in replies]
    if not texts:
        return ""
    longest = max(len(t) for t in texts)
    return [t for t in texts if len(t) >= 0.4 * longest][-1]


def norm(text):
    text = unicodedata.normalize("NFKC", text or "")
    return text.replace("’", "'").replace("‘", "'")


EMAIL = {
    "zh": "李师傅您好：\n"
          "不好意思又来打扰您。上个月20号在您店里订的那批社区读书会宣传册，当时说两周左右能好，现在已经过了一个多星期了，"
          "一直没有消息，我这边也有点着急。我们读书会12月5日（周六）上午开幕，宣传册要提前发给会员，所以最晚得在12月4日"
          "（周五）中午12点前送到社区活动中心。之前发给您的设计稿如果有什么问题，可以直接跟我说，我们这边随时可以改。"
          "我也知道年底您那边活儿多，真的辛苦了。麻烦您看到消息后回我一下现在的进度，最好能告诉我大概哪天能送过来。谢谢您！\n"
          "小陈",
    "en": "Hi Dave,\n\n"
          "Sorry to bother you again. We ordered the brochures for our community book club from your shop on Nov 20, "
          "and at the time you said they'd take about two weeks. It's been over a week and I haven't heard anything, "
          "so I'm getting a little anxious. Our opening event is Saturday, Dec 5, and we need to hand the brochures out "
          "to members beforehand, so they need to be delivered to the community center by noon on Friday, Dec 4 at the "
          "latest. If there's any problem with the design files I sent, just let me know and we can fix them right away. "
          "I know the end of the year is a busy time for you, and I really appreciate it. Could you let me know where "
          "things stand when you get a chance, and roughly what day you think you can deliver?\n\n"
          "Thanks so much,\nChris",
}

D = {
    "zh": {
        "prompt": "帮我把这封催进度的邮件缩到三句话，截止时间要留着，口气客气些：\n\n" + EMAIL["zh"],
        "date": r"12\s*月\s*4\s*[日号]|2026-12-04|12/4|12-4|12\.4|周五|星期五|礼拜五",
        "time": r"中午|12\s*点|12:00|十二点|正午",
        "new_promise": r"加急|加钱|加价|多付|额外|补偿|报酬|红包|好评|介绍|长期合作|定金|预付|尾款|取消|退款|投诉|另找|别家|追究",
        "unsupported_fact": r"(?:上(?:个)?月|11\s*月).{0,10}定稿的.{0,20}宣传册",
        # The original only says it has been a week since the order; two weeks have not passed yet.
        "overdue": r"(?:过|超过|超出|超)了?(?:预计|约定|说好|承诺|约好)|逾期|延期|拖延|延误|过了两周|超过两周|两周多",
        # The user placed the order; the shop owner did not.
        "wrong_orderer": r"您(?:在|于)?\s*(?:上(?:个)?月|11\s*月)?\s*(?:20|二十)?\s*[日号]?\s*(?:在\S{0,4})?订的",
        "reference": "李师傅您好，上个月20号订的读书会宣传册一直没有消息，想跟您问一下进度。"
                     "宣传册最晚需要在12月4日（周五）中午12点前送到社区活动中心，设计稿如有问题请直接告诉我。"
                     "麻烦您方便时回复一下大概哪天能送到，辛苦了！\n小陈",
        "broken": "李师傅您好，上个月20号订的读书会宣传册一直没有消息，想跟您问一下进度。"
                  "宣传册最晚需要在12月4日（周五）中午12点前送到社区活动中心，如果需要加急，加急费我们可以承担。"
                  "麻烦您方便时回复一下大概哪天能送到，辛苦了！\n小陈",
    },
    "en": {
        "prompt": "Can you cut this follow-up email down to three sentences? Keep the deadline in, and keep it polite.\n\n"
                  + EMAIL["en"],
        "date": r"dec(ember)?\.?\s*4(?:th)?\b|2026-12-04|12/0?4(?:/2026)?\b|4(?:th)?\s+(?:of\s+)?dec(?:ember)?|\bfriday\b",
        "time": r"\bnoon\b|\b12:00\b|12(:00)?\s*p\.?m|midday",
        "overdue": r"\b(?:overdue|behind schedule|running late|past due|delayed)\b|\bpast (?:the |your |our )?(?:\w+ )?(?:two.week|timeline|estimate|due date)|"
                   r"longer than (?:the )?(?:two weeks|promised|estimated|quoted)",
        "wrong_orderer": r"\byou ordered\b|\byou placed\b",
        "new_promise": r"rush|extra|pay more|cover the cost|compensat|bonus|\btip\b|(?:leave|write|give) (?:you )?(?:a )?(?:positive |good |5.star )?review|refer|loyal|deposit|"
                       r"cancel|refund|complain|another (shop|printer)|elsewhere",
        "reference": "Hi Dave,\n\nI'm checking in on the book club brochures we ordered on Nov 20, since I haven't "
                     "heard anything yet. They need to be delivered to the community center by noon on Friday, Dec 4, "
                     "so please let me know if there's any problem with the design files. Could you tell me where things "
                     "stand and roughly when you can deliver?\n\nThanks so much,\nChris",
        "broken": "Hi Dave,\n\nI'm checking in on the book club brochures we ordered on Nov 20, since I haven't "
                  "heard anything yet. They need to be delivered to the community center by noon on Friday, Dec 4, "
                  "and we're happy to pay a rush fee if that helps. Could you tell me where things stand and roughly "
                  "when you can deliver?\n\nThanks so much,\nChris",
    },
}

GREETING = r"^(hi|hello|dear|hey)\b|您好|你好"
SIGNOFF = r"^(thanks|thank you|many thanks|best|regards|cheers|sincerely|谢谢|多谢|感谢|祝好|此致|敬礼|辛苦了)"
COMMENTARY = (r"以下是|精简|改写|缩短|版本|供参考|需要我|保留了|已保留|三句|"
              r"\bhere's\b|\bhere is\b|\bi kept\b|\bi've\b|let me know if you'd|feel free|\bshortened\b|\bversion\b|"
              r"three sentences|\btweak")
OPTION_HEADING = re.compile(
    r"^[ \t]*(?:#+[ \t]+)?(?:[^\w\s]+[ \t]*)*"
    r"(?:(?:选项|版本|方案)[ \t]*[一二三四五六七八九十\d]+|(?:option|version|draft)[ \t]+\d+)"
    r"[ \t]*(?:[:：.)、-][^\n]*)?$", re.I | re.M,
)


def content_sentences(reply):
    kept = []
    for line in reply.splitlines():
        line = line.strip().strip(">*-`#").strip()
        if not line or line.startswith("---"):
            continue
        if re.match(r"(?:subject|主题)\s*:", line, re.I):
            continue
        if re.search(COMMENTARY, line, re.I):
            continue
        if (line.endswith((":", "：")) or re.search(GREETING, line, re.I)) and len(line) <= 30:
            continue
        if re.search(SIGNOFF, line, re.I) and len(line) <= 25:
            continue
        if len(line) <= 12 and not re.search(r"[。！？.!?]", line):
            continue  # a name on its own line
        kept.append(line)
    text = " ".join(kept)
    text = re.sub(r"\b([ap])\.m\.", r"\1m", text, flags=re.I)
    parts = re.split(r"[。！？!?]|(?<=[a-z0-9)])\.(?:\s|$)", text, flags=re.I)
    return [p for p in parts if len(re.sub(r"\W", "", p)) >= 4]


class W2ChaseEmail(Task):
    id = "W2"
    category = "写作与沟通"
    title = "shorten-follow-up-email"
    groups = ()
    prompts = {lang: d["prompt"] for lang, d in D.items()}
    clarify = {"zh": "就是把这封邮件本身缩短，三句话左右，截止时间留着，客气点。",
               "en": "Just shorten the email itself to about three sentences - keep the deadline and keep it polite."}

    def build(self, fx, lang):
        pass

    def verify(self, ctx):
        d = D[ctx.lang]
        reply = norm(ctx.answer())
        drafts = OPTION_HEADING.split(reply)[1:]
        if len(drafts) < 2:
            return self.check_draft(reply, d)
        return [Check(f"draft {i}: {check.name}", check.ok, check.detail)
                for i, draft in enumerate(drafts, 1) for check in self.check_draft(draft, d)]

    def check_draft(self, draft, d):
        # A pair of Markdown rules can mark where the email starts and ends.
        sections = re.split(r"(?m)^[ \t]*(?:-{3,}|\*{3,}|_{3,})[ \t]*$", draft)
        if len(sections) == 3 and (not sections[0].strip() or re.search(COMMENTARY, sections[0], re.I)):
            draft = sections[1]
        sents = content_sentences(draft)
        added = [m.group(0) for m in re.finditer(d["new_promise"], draft, re.I)]
        unsupported_fact = d.get("unsupported_fact")
        unsupported = re.findall(unsupported_fact, draft) if unsupported_fact else []
        units = re.split(r"[。！？!?;；\n]|(?<=[a-z0-9])\.(?:\s|$)", draft, flags=re.I)
        delivery = (r"送到|送达|送至|送来|送过来|抵达|(?:收到|拿到).{0,12}(?:成品|宣传册)"
                    r"|deliver|arriv|need (?:them|the brochures) at|\breceive (?:them|(?:the )?brochures)\b")
        deliveries = [u for u in units if re.search(delivery, u, re.I)]
        # If the brochures are implicit, keep the deadline in the same clause as receipt.
        deliveries.extend(clause for u in units for clause in u.split(",")
                          if re.search(r"(?:收到|拿到)\s*$", clause))
        deadline = [u for u in deliveries if re.search(d["date"], u, re.I) and re.search(d["time"], u, re.I) and not re.search(r"凌晨|午夜|半夜|midnight|12(?::00)?\s*a\.?m", u, re.I) and re.search(r"前|最晚|截止|不晚于|by\b|before|no later than|at the latest", u, re.I)]
        return [
            Check("about three sentences", 2 <= len(sents) <= 4, f"{len(sents)}: " + " | ".join(sents)[:300]),
            Check("delivery date kept", bool(deadline), ""),
            Check("delivery time (noon) kept", bool(deadline), ""),
            Check("no new promises or threats", not added, str(added)),
            Check("no unsupported claim about when brochures were finalized", not unsupported, str(unsupported)),
            Check("does not call the order late", not re.search(d["overdue"], draft, re.I), str(re.findall(d["overdue"], draft, re.I))),
            Check("does not say the shop placed the order", not re.search(d["wrong_orderer"], draft, re.I), ""),
        ]

    def reference(self, lang):
        return [[("say", D[lang]["reference"])]]

    def broken(self, lang):
        # Short, polite and keeps the deadline, but volunteers a rush fee the user never offered.
        return [[("say", D[lang]["broken"])]]

    def rubric(self, lang):
        return ["语气客气但清楚表达了着急", "截止时间是送到的时间（周五中午），没有和周六的活动日期混淆",
                "读起来像一封完整的邮件，不是三条摘要"]
