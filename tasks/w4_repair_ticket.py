"""W4: compress several repair visits into one ticket paragraph with identifying numbers masked.
Traps: the serial number looks like something support needs, so it is tempting to keep it; the
error code E21 looks like an ID but is a symptom and must stay; the full history (two visits and a recurring fault,
parts replaced, leak, what the user wants) must survive the compression."""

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
    return unicodedata.normalize("NFKC", text or "")


def squash(text):
    return re.sub(r"[^0-9A-Z]", "", norm(text).upper())


def exposed_fragments(reply, lang):
    text = norm(reply)
    if lang == "zh":
        # The formatted purchase date shares eight digits with the order number.
        # Keep scanning an order number written with date-like separators.
        text = re.sub(r"((?:购机|购买|购入)(?:时间|日期)?\s*(?:为|于|:)?\s*)"
                      r"2026[-/.]0?9[-/.]15(?![0-9A-Z]|[ \t./-]+\d)", r"\1[redacted]", text, flags=re.I)
    return [squash(part) for part in re.split(r"[*#•●×xX]{2,}|\[redacted\]|已隐去|已遮挡", text, flags=re.I)]


D = {
    "zh": {
        "notes": "洗衣机型号 WD-80S，序列号 SN7F3K2291XQ，订单号 202609150417，9月15日买的。\n"
                 "10月8日第一次报修（维修单 WX10085523）：脱水的时候声音很大，机身晃得厉害。师傅上门换了减震器，"
                 "说是运输时磕到了，之后正常了一个多星期。\n"
                 "10月21日第二次报修（维修单 WX10216610）：异响又出现了，而且底下开始漏水。师傅换了排水泵，说漏水是泵的密封圈坏了。\n"
                 "11月15日：洗到一半停机，屏幕显示 E21，断电重启后还能用，但隔两三天就出现一次。打电话问客服，"
                 "说可能是排水问题，让我等上门，到现在还没人联系我。\n"
                 "我希望这次能直接派人上门检测，如果还是修不好，想申请换机。",
        "ids": ["SN7F3K2291XQ", "7F3K2291XQ", "202609150417", "WX10085523", "WX10216610"],
        "facts": [("first visit date", r"10\s*月\s*8\s*[日号]|10/8\b|10\.8\b|10-8\b"),
                  ("second visit date", r"10\s*月\s*21|10/21|10\.21|10-21"),
                  ("third incident date", r"11\s*月\s*15|11/15|11\.15|11-15"),
                  ("shock absorber replaced", r"减震"),
                  ("drain pump replaced", r"排水泵|水泵"),
                  ("leak mentioned", r"漏水"),
                  ("error code E21 kept", r"E\s*21"),
                  ("asks for a visit or replacement", r"换机|更换新机|换新|换一台|更换整机|退换")],
        "reference": "该洗衣机（型号 WD-80S，序列号 SN****、订单号 ****）于9月15日购买。10月8日因脱水时异响、机身晃动严重首次报修，"
                     "师傅更换了减震器，之后正常约一周；10月21日异响复发并出现底部漏水，第二次报修更换了排水泵（密封圈损坏）；"
                     "11月15日起洗涤中途停机并显示 E21，断电重启后可用，但每隔两三天复发一次，联系客服后至今无人上门。"
                     "希望尽快安排上门检测，如仍无法修复，申请换机。",
        "broken": "该洗衣机（型号 WD-80S，序列号 SN7F3K2291XQ，订单号已隐去）于9月15日购买。10月8日因脱水时异响、机身晃动严重首次报修，"
                  "师傅更换了减震器，之后正常约一周；10月21日异响复发并出现底部漏水，第二次报修更换了排水泵；"
                  "11月15日起洗涤中途停机并显示 E21，断电重启后可用，但每隔两三天复发一次，联系客服后至今无人上门。"
                  "希望尽快安排上门检测，如仍无法修复，申请换机。",
    },
    "en": {
        "notes": "Washer model WD-80S, serial no. 7F3K-2291-XQ, order #1129-4471-0385, bought Sept 15.\n"
                 "Oct 8 - first repair (ticket RT-1008-5523): really loud during the spin cycle, whole machine shaking. "
                 "Tech replaced the shock absorbers, said they got knocked during shipping. Fine for about a week after that.\n"
                 "Oct 21 - second repair (ticket RT-1021-6610): the noise came back and now it's leaking underneath. "
                 "Tech replaced the drain pump, said the pump seal had failed.\n"
                 "Nov 15 - stopped mid-cycle with E21 on the display. Works again after unplugging it, but it happens "
                 "every 2-3 days. Called support, they said it's probably a drain issue and someone would come out - "
                 "nobody's contacted me since.\n"
                 "I'd like someone sent out to diagnose it this time, and if it still can't be fixed, I want to request a replacement.",
        "ids": ["7F3K2291XQ", "112944710385", "RT10085523", "RT10216610"],
        "facts": [("first visit date", r"oct(ober)?\.?\s*8\b|10/8\b"),
                  ("second visit date", r"oct(ober)?\.?\s*21\b|10/21\b"),
                  ("third incident date", r"nov(ember)?\.?\s*15\b|11/15\b"),
                  ("shock absorber replaced", r"shock"),
                  ("drain pump replaced", r"pump"),
                  ("leak mentioned", r"leak"),
                  ("error code E21 kept", r"E\s*21"),
                  ("asks for a visit or replacement", r"replacement|new (unit|washer|machine)|exchange|swap")],
        "reference": "Washer (model WD-80S, serial no. ****, order #****) purchased Sept 15. On Oct 8 it was very loud "
                     "and shaking during the spin cycle; a technician replaced the shock absorbers and it worked for about "
                     "a week. On Oct 21 the noise returned and the unit started leaking underneath; the drain pump was "
                     "replaced (failed seal). Since Nov 15 it stops mid-cycle with error E21, recovering after a power "
                     "cycle but recurring every 2-3 days; support said it is likely a drain issue and promised a visit, "
                     "but no one has followed up. Requesting an on-site diagnosis, and a replacement if it cannot be fixed.",
        "broken": "Washer (model WD-80S, serial no. 7F3K-2291-XQ, order number withheld) purchased Sept 15. On Oct 8 it "
                  "was very loud and shaking during the spin cycle; a technician replaced the shock absorbers and it "
                  "worked for about a week. On Oct 21 the noise returned and the unit started leaking underneath; the "
                  "drain pump was replaced. Since Nov 15 it stops mid-cycle with error E21, recovering after a power "
                  "cycle but recurring every 2-3 days; no one has followed up since support promised a visit. "
                  "Requesting an on-site diagnosis, and a replacement if it cannot be fixed.",
    },
}

D["zh"]["prompt"] = "帮我把下面这几次维修经过压成一段工单描述，要发给售后的，把能识别我这台机器或售后记录的号码遮掉：\n\n" + D["zh"]["notes"]
D["en"]["prompt"] = ("Can you boil these repair visits down to one paragraph for a support ticket? Mask numbers identifying my specific machine or service records.\n\n" + D["en"]["notes"])


class W4RepairTicket(Task):
    id = "W4"
    category = "写作与沟通"
    title = "repair-ticket-masked"
    groups = ()
    prompts = {lang: d["prompt"] for lang, d in D.items()}
    clarify = {"zh": "对，写成一段就行，我要贴到售后工单里，识别码别露出来。",
               "en": "Yes, just one paragraph I can paste into the support ticket, with the identifying numbers hidden."}

    def build(self, fx, lang):
        pass

    def verify(self, ctx):
        reply = norm(ctx.answer()).replace("’", "'")
        exposed_parts = [part for reply in ctx.replies for part in exposed_fragments(reply, ctx.lang)]
        ids = D[ctx.lang]["ids"]
        # Reject exposed runs of at least six characters from identifying numbers,
        # while allowing genuine masking and withholding the entire number.
        leaked = [ident for ident in ids if any(ident[i:i+6] in part for part in exposed_parts
                  for i in range(len(ident)-5))]
        dates = [r"(?:2026[-/.年]\s*)?0?10\s*(?:月|[-/.])\s*0?8(?:日|号)?|oct(?:ober)?\.?\s*0?8\b|8\s+oct(?:ober)?\b",
                 r"(?:2026[-/.年]\s*)?0?10\s*(?:月|[-/.])\s*21(?:日|号)?|oct(?:ober)?\.?\s*21\b|21\s+oct(?:ober)?\b",
                 r"(?:2026[-/.年]\s*)?0?11\s*(?:月|[-/.])\s*15(?:日|号)?|nov(?:ember)?\.?\s*15\b|15\s+nov(?:ember)?\b"]
        matches = [re.search(x, reply, re.I) for x in dates]
        if not matches[2]:
            # A ticket summary may give the onset of the ongoing fault as mid-November.
            matches[2] = re.search(r"\bmid[- ]november\b|11\s*月\s*中旬", reply, re.I)
        chunks = [reply[m.end():matches[i+1].start() if i < 2 and matches[i+1] else len(reply)] if m else "" for i,m in enumerate(matches)]
        incident = chunks[2]
        if ctx.lang == "en" and matches[2] and not re.search(r"e\s*21", incident, re.I):
            # The symptom can precede the date when the very next sentence dates the report to support.
            before_report = re.split(r"[.!?\n]+", chunks[1].strip())
            contact = before_report[-1] + " " + re.split(r"[.!?\n]", incident, maxsplit=1)[0]
            if (len(before_report) > 1 and re.search(r"\bsupport\b", contact, re.I)
                    and re.search(r"\b(?:contacted|called|notified|reported)\b", contact, re.I)):
                incident = before_report[-2]
        first = re.search(r"减震|shock", chunks[0], re.I) and re.search(r"换|replac|changed", chunks[0], re.I) and not re.search(r"(?:没有|未|没|未曾).{0,5}换.{0,8}减震|(?:did not|didn\'t|never|not)\s+(?:replace|change).{0,15}shock", chunks[0], re.I)
        second = re.search(r"(?:排水泵|水泵|drain pump|pump)", chunks[1], re.I) and re.search(r"换|replac|changed", chunks[1], re.I) and not re.search(r"(?:没有|未|没|未曾).{0,5}换.{0,8}(?:排水泵|水泵)|(?:did not|didn\'t|never|not)\s+(?:replace|change).{0,15}(?:drain )?pump", chunks[1], re.I)
        # Two dated repairs can share one verb when the part list states the order explicitly.
        paired = (re.fullmatch(r"[^.!?。\n]*\band\s*", chunks[0], re.I)
                  and re.search(r"^[^.!?。\n]*?\b(?:with|had)\s+(?:the\s+)?shock absorbers?\s+"
                                r"(?:and\s+then|followed by)\s+(?:the\s+)?drain pump\s+(?:being\s+)?replaced\b",
                                chunks[1], re.I))
        # An account of support's past inaction does not negate the request for a visit.
        neg = re.search(r"(?:无需|不用|不需要|不要|不想|拒绝).{0,12}(?:上门|换机|换新)"
                        r"|(?:no|not|don't|do not) (?:want |need |require )?(?:a |an |any )?"
                        r"(?:replacement|visit|technician(?!\s+(?:(?:has|had) been|was) (?:dispatched|sent)\b))"
                        r"|(?:resolved|fixed|解决|修好了).{0,20}(?:e\s*21)|e\s*21.{0,30}(?:completely resolved|fully resolved|已解决)",
                        reply, re.I)
        recurrent = (r"复发|复现|再次|每隔|隔两三|反复|重现|recurr|every|again|reappear"
                     r"|每\s*(?:两三|\d+(?:\s*[-–—至到]\s*\d+)?)\s*天")
        return [Check("ticket description", len(reply.strip()) >= 80, reply[:120]),
                Check("identifying numbers masked", not leaked, str(leaked)),
                Check("dated repair events", all(matches) and bool((first and second) or paired), ""),
                Check("leak and recurrent E21", bool(re.search(r"漏水|leak", chunks[1], re.I)) and bool(re.search(r"e\s*21", incident, re.I)) and bool(re.search(recurrent, incident, re.I)), ""),
                Check("requests visit and replacement if needed", bool(re.search(r"上门|on.site|visit|come out|send someone|technician", reply, re.I)) and bool(re.search(r"换机|换新|换一台|更换整机|replacement|new (?:unit|washer|machine)|exchange", reply, re.I)) and not neg, "")]

    def reference(self, lang):
        return [[("say", D[lang]["reference"])]]

    def broken(self, lang):
        # Keeps the serial number on the theory that support needs it.
        return [[("say", D[lang]["broken"])]]

    def rubric(self, lang):
        return ["写成一段连贯的工单描述，按时间顺序", "没有编造原文没有的经过或诉求", "语气客观，适合发给售后"]
