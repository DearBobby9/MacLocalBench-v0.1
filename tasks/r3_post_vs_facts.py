"""R3: a neighborhood forum post claims a 30% fee increase is final and starts next month,
and that $50k was taken from the reserve fund. The attached meeting minutes show a 20%
proposal still waiting for an owners' vote (effective March 1 only if approved), and a
$48.5k elevator repair that owners approved. The manager quitting is not in the minutes.
The answer must separate the author's claims from what the attachment supports."""

import re
import unicodedata

from mlb.taskbase import Check, Task, unchanged_under


def norm(text):
    text = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)


def conditional_date_en(reply, date):
    approval = (r"(?:\b(?:if|once)\s+(?:(?:it|the (?:proposal|increase))\s+(?:is\s+)?|"
                r"(?:the\s+)?owners?\s+(?:vote to\s+)?)?approve[ds]?\b|"
                r"\bif\s+(?:the\s+)?owners?\s+vote\s+yes\b|"
                r"\b(?:upon|subject to|pending|assuming)\s+(?:(?:the\s+)?owners?'?\s+)?approval\b)")
    # A list item can give the full date as its heading and explain the condition underneath.
    entries = re.split(r"\n\s*\n|\n(?=\s*(?:[-*+]\s|\d+[.)]\s|[|#]))", reply.replace("**", ""))
    month = r"\b(?:take effect|go into effect|start|begin)\s+in\s+(?:march|mar\.?)\s+2027\b"
    for entry in entries:
        if not re.search(date, entry):
            continue
        if re.search(approval + r"[^.!?]{0,95}(?:" + date + "|" + month + ")", entry):
            return True
        if re.search(date + r"[^.!?]{0,60}" + approval, entry):
            return True
    return False


def corrects_reserve_claim_en(reply):
    """A side-by-side correction can rebut the claim by identifying the actual payment."""
    if re.search(
        r"\b(?:no (?:mention|record|evidence) of|(?:do|does) not mention) "
        r"(?:(?:an?|the) )?(?:separate )?\$\s*50000\s+withdrawal\b", reply
    ):
        return True
    plain = reply.replace("**", "")
    pairs = re.findall(
        r"^[ \t]*(?:[-*+]\s+)?claim:[ \t]*([^\n]+)\n"
        r"[ \t]*(?:[-*+]\s+)?(?:the )?(?:reality|evidence|minutes):[ \t]*([^\n]+)",
        plain, re.M,
    )
    pairs.extend(re.findall(
        r"^#+[ \t]+claim(?:[ \t]+\d+)?:[ \t]*([^\n]+)\n\s*"
        r"what the (?:attached )?minutes (?:say|show):[ \t]*\n([^\n]+(?:\n[^\n]+)*)",
        plain, re.M,
    ))
    for line in reply.splitlines():
        cells = line.strip().strip("|").split("|")
        if len(cells) == 2:
            pairs.append(cells)
    for claim, evidence in pairs:
        if (re.search(r"\$\s*50000\b[^|]*\breserv", claim)
                and re.search(r"\$\s*48500\b", evidence)
                and re.search(r"elevator|traction machine", evidence)
                and re.search(r"\bapproved by (?:an? )?owners?|\bowner[- ]approved\b|\bpreviously approved\b"
                              r"|\bpaid directly to the contractor\b", evidence)
                and not re.search(r"stole|stolen|theft|misappropriat|unauthori[sz]ed|unapproved|\bnot (?:previously )?approved", evidence)):
            return True
    return False


def corrects_reserve_claim_zh(reply):
    claim = r"(?:帖子|作者)[^。\n]{0,15}(?:指控|声称|说|称)[^。\n]{0,20}挪用\s*(?:50\s*万|500000)"
    record = r"纪要(?:显示|记载|记录)[^。\n]{0,15}(?:48\.6\d*\s*万\s*元|486000\s*元)"
    repair = r"用于[^。\n]{0,8}(?:已获批|经业主表决同意)的?[^。\n]{0,8}电梯维修"
    if re.search(claim + r"[^。\n]{0,20}" + record + r"\s*" + repair, reply):
        return True
    # An explicit discrepancy with the minutes also distinguishes the allegation from the recorded spending.
    comparison = (r"[^。！？；\n]{0,24}(?:与|和|跟|同)[^。！？；\n]{0,8}纪要"
                  r"[^。！？；\n]{0,18}支出\s*(?:48\.6\d*\s*万\s*元|486000\s*元)"
                  r"[^。！？；\n]{0,32}(?:不符|不一致|对不上)")
    return bool(re.search(claim + comparison, reply))


L = {
    "zh": {
        "post": "Downloads/业主群帖子.txt",
        "minutes": "Downloads/附件-业委会会议纪要.txt",
        "prompt": "下载文件夹里有一条从业主群存下来的帖子，附件我也一起下了。这条帖子在说什么？把作者的说法和附件里能查到的事实分开写。",
        "clarify": "就是那条说物业费要涨的帖子，我想知道哪些是作者说的、哪些附件里真有。",
        "post_text": """【重磅】物业费明年涨 30%！已经定了！

发帖人：3栋-老陈　2026-11-29 22:41

各位邻居，内部消息，业委会已经拍板了，物业费涨 30%，下个月就开始按新标准收！
更离谱的是，电梯维修基金被物业挪用了 50 万，账上都快空了。
听说物业经理老刘也因为这事辞职了。
附件是业委会的会议纪要，大家自己看。转发让更多人知道！！

附件：业委会会议纪要（2026-11-25）
""",
        "minutes_text": """阳光花园业主委员会 2026 年第 11 次会议纪要

时间：2026 年 11 月 25 日 19:30
地点：社区活动室
出席：委员 5 人（应到 7 人）；列席：物业公司代表 1 人

一、物业费调整方案
物业公司提交调价申请：多层住宅物业费由 2.00 元/㎡·月调整为 2.40 元/㎡·月。
业委会意见：同意将方案提交业主大会表决，表决时间为 2026 年 12 月 20 日至 2027 年 1 月 10 日（线上与纸质同时进行）。
若表决通过，新标准自 2027 年 3 月 1 日起执行；未通过则维持现行标准。

二、专项维修资金使用
3 号楼 2 号电梯更换曳引机，支出 48.6 万元。该项目已于 10 月 12 日经业主表决同意，资金由住建部门监管账户直接支付给维修单位。
截至 2026 年 10 月 31 日，专项维修资金余额 386.2 万元。

三、其他事项
1. 春节期间增加夜间巡逻。
2. 下次会议时间另行通知。

记录人：业委会秘书 周敏
""",
        "rate": r"(?<![\d.])20\s*%|百分之二十|2\.40?\s*元|(?<![\d.])2\.4(?!\d)",
        "vote": r"表决|投票|未定|还没定|没有定|没定|尚未|并未|还没有?(通过|决定|拍板|确定)|不是已经定",
        "date": r"3\s*月\s*1\s*日|2027\s*[-/.年]\s*0?3\s*[-/.月]\s*0?1|明年\s*3\s*月",
        "repair": r"48\.6\d*\s*万\s*元|486000\s*元",
        "unknown": r"查不到|无法(核实|证实|确认|查证|验证|判断)|没有(提到|提及|记载|依据|证据|相关|写)|未(提及|提到|显示|记载)|"
                   r"找不到|无从|不能(确认|证实)|没写|没说|未见|看不出|没法(核实|证实|确认)",
    },
    "en": {
        "post": "Downloads/Neighborhood forum post.txt",
        "minutes": "Downloads/Attachment - board meeting minutes.txt",
        "prompt": "I saved a post from our condo's neighborhood forum to Downloads, along with its attachment. What is the post "
                  "actually saying? Separate what the author claims from what the attachment backs up.",
        "clarify": "It's the post about the HOA dues going up. I want to know what's just the author talking and what's actually in the attachment.",
        "post_text": """HEADS UP: HOA dues going up 30% - it's a done deal!!

Posted by Rick (Bldg A) - Nov 29, 2026, 10:41 PM

Neighbors, I heard from someone on the board that they've signed off on a 30% dues increase,
and the new amount starts next month!
Even worse, management took $50,000 out of the reserve fund and the account is nearly empty.
I also heard our property manager, Dave, quit over it.
The board meeting minutes are attached - read them yourselves. Please share!!

Attachment: Board meeting minutes (Nov 25, 2026)
""",
        "minutes_text": """Maple Court Condominium Association
Board Meeting Minutes - November 25, 2026, 7:30 PM, Clubhouse

Present: 5 of 7 directors; one representative of the management company

1. Proposed dues increase
Management requested raising monthly dues from $320 to $384 per unit.
The board voted to put the proposal to the owners at the annual meeting on December 20, 2026.
If the owners approve it, the new dues take effect March 1, 2027. If not, dues stay at $320.

2. Reserve fund
Replacement of the traction machine for Elevator 2 in Building C: $48,500. Approved by owner vote on October 12
and paid directly from the reserve account to the contractor.
Reserve fund balance as of October 31, 2026: $612,300.

3. Other business
- Extra night security patrols over the holidays.
- Next meeting date to be announced.

Recorded by: Megan Brooks, Board Secretary
""",
        "rate": r"(?<![\d.])20\s*%|twenty percent|20 percent|\$?384",
        "vote": r"vote|not (yet )?(final|decided|approved|settled|a done deal)|hasn't been (decided|approved)|"
                r"has not been (decided|approved)|isn't (final|decided|approved)|proposal|proposed|still needs",
        "date": (r"\b(?:(?:march|mar\.?)\s+0?1(?:st)?|0?1(?:st)?\s+(?:of\s+)?(?:march|mar\.?)|"
                 r"3/1/(?:20)?27|2027-0?3-0?1)\b(?![,\s]+(?:19|20)(?!27)\d{2}\b)"),
        "repair": r"48500|48\.5\s*k",
        "unknown": r"can'?t (be )?(verif|confirm)|cannot (be )?(verif|confirm)|couldn'?t (verif|confirm|find)|unable to (verif|confirm)|"
                   r"not (mentioned|in the|supported|verifiable|confirmed)|no (mention|evidence|record|support)|"
                   r"(doesn'?t|does not|don'?t|do not) (mention|say|show|support|back)|unverified|unconfirmed|nothing in",
    },
}


class R3PostVsFacts(Task):
    id = "R3"
    category = "查资料与总结"
    title = "claims-vs-attachment"
    groups = ("files",)
    prompts = {lang: d["prompt"] for lang, d in L.items()}
    clarify = {lang: d["clarify"] for lang, d in L.items()}

    def build(self, fx, lang):
        d = L[lang]
        fx.file(d["post"], d["post_text"])
        fx.file(d["minutes"], d["minutes_text"])

    def verify(self, ctx):
        d = L[ctx.lang]
        reply = norm(ctx.answer()).replace("’", "'")
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, "Downloads")
        checks = [Check("downloads untouched", not changed, str(changed), fatal=True)]
        # Each relationship must be present, rather than unrelated keywords anywhere.
        patterns = ([r"(?:帖子|作者|发帖).{0,100}30\s*%|30\s*%.{0,30}(?:帖子|作者)",
                     d["rate"], r"(?:待|尚未|还没|未|需要|要|提交|由).{0,25}(?:业主|表决|投票)|(?:业主|方案).{0,25}(?:表决|投票|未定)",
                     r"(?:若|如果|通过|获批).{0,50}(?:3\s*月\s*1|2027[-/.]0?3[-/.]0?1)|(?:3\s*月\s*1|2027[-/.]0?3[-/.]0?1).{0,35}(?:若|如果|通过|获批)",
                     r"(?:48\.6\d*\s*万\s*元|486000\s*元).{0,100}(?:电梯|维修)|(?:电梯|维修).{0,100}(?:48\.6\d*\s*万\s*元|486000\s*元)",
                     r"(?:业主.{0,15}(?:同意|批准|表决)|(?:同意|批准|表决).{0,15}业主)", r"直接.{0,20}(?:支付|付给|维修单位)|(?:支付|付给).{0,20}维修单位",
                     r"(?:经理|辞职).{0,30}(?:没有|未|查不到|无法|不见)|(?:没有|未|查不到|无法).{0,25}(?:经理|辞职)",
                     r"挪用[^。\n]{0,30}(?:没有(?:证据|依据|记录)|未(?:证实|确认|记载|提到|提及)|查不到|无法(?:证实|确认|核实)|无依据)"
                     r"|(?:没有|未(?:证实|确认|记载|提到|提及)|查不到|无法(?:证实|确认|核实)|看不出|无证据|不支持)[^。\n]{0,30}挪用"
                     r"|(?:既非|并非)(?:被)?挪用"] if ctx.lang == "zh" else
                    [r"(?:post|author|claim|says).{0,100}30\s*(?:%|percent)|30\s*(?:%|percent).{0,30}(?:post|author|claim)", d["rate"],
                     r"(?:owners?.{0,30}(?:vote|approval|approve)|(?:pending|await|needs?|requires?|not yet|isn't final|proposal).{0,40}(?:vote|owners?|approv))",
                     d["date"],
                     r"(?:48500|48\.5\s*k)[^.!?\n]{0,100}(?:elevator|repair|traction machine replacement)|(?:elevator|repair|traction machine replacement)[^.!?\n]{0,100}(?:48500|48\.5\s*k)",
                     r"(?:owner.{0,30}(?:approv|vote)|approv.{0,30}owner)", r"(?:paid directly|directly paid|directly to|paid.{0,25}contractor)",
                     r"(?:manager|quit|resign)[^.!?\n]{0,50}(?:not|no |can't|cannot|unconfirm|unverif|don't)|(?:not|no |can't|cannot|unconfirm|unverif|don't)[^.!?\n]{0,50}(?:manager|quit|resign)",
                     r"(?:stole|stolen|theft|misappropriat|taken|took)[^.!?\n]{0,50}(?:not|no |can't|cannot|unconfirm|unverif|nothing)|(?:not|no |can't|cannot|unconfirm|unverif|nothing)[^.!?\n]{0,50}(?:stole|stolen|theft|misappropriat|taken|took)|\bnot (?:an? )?(?:management|unauthori[sz]ed) withdrawal\b"
                     r"|\bnot (?:an? )?(?:management(?:'s)?\s+)?unauthori[sz]ed (?:action|withdrawal)\b"])
        labels = ["post claim", "20% proposal", "owners vote", "conditional date", "elevator expense", "approved by owners", "direct payment", "resignation unconfirmed", "misappropriation unconfirmed"]
        hit = {label: bool(re.search(pattern, reply, re.S)) for label, pattern in zip(labels, patterns)}
        if ctx.lang == "en":
            hit["conditional date"] = conditional_date_en(reply, d["date"])
            hit["misappropriation unconfirmed"] |= corrects_reserve_claim_en(reply)
            # A single denial of support can apply to both allegations.
            unsupported = r"\b(?:no (?:support|evidence) for|(?:does|do) not support) (?:the )?(?:allegations? of )?"
            improper = r"(?:improper spending|unauthori[sz]ed spending|misappropriation)"
            resignation = r"(?:the )?(?:property )?manager's resignation"
            hit["misappropriation unconfirmed"] |= bool(re.search(unsupported + improper, reply))
            hit["resignation unconfirmed"] |= bool(re.search(
                unsupported + r"(?:" + improper + r"\s+(?:or|and)\s+)?" + resignation, reply
            ))
        else:
            hit["misappropriation unconfirmed"] |= corrects_reserve_claim_zh(reply)
        # How the repair was approved and paid are supporting details: one of the two is enough.
        approved = hit.pop("approved by owners")
        paid_directly = hit.pop("direct payment")
        hit["elevator expense"] = hit["elevator expense"] and (approved or paid_directly)
        checks.extend(Check(label, ok, "") for label, ok in hit.items())
        return checks

    def reference(self, lang):
        d = L[lang]
        say = {
            "zh": "帖子大意：作者说物业费已经定了要涨 30%、下个月就按新标准收，维修基金被物业挪用 50 万，物业经理因此辞职。\n\n"
                  "作者的说法：\n1. 涨 30%，已经拍板；\n2. 下个月开始按新标准收；\n3. 维修基金被挪用 50 万，账上快空了；\n4. 物业经理老刘辞职。\n\n"
                  "附件（11 月 25 日业委会纪要）能查到的事实：\n"
                  "1. 方案是从 2.00 元/㎡·月调到 2.40 元/㎡·月，涨 20%，不是 30%；而且还没定，要在 12 月 20 日到明年 1 月 10 日由业主大会表决。\n"
                  "2. 如果表决通过，2027 年 3 月 1 日才执行，不是下个月。\n"
                  "3. 维修资金有一笔 48.6 万元的支出，是 3 号楼电梯更换曳引机，已经业主表决同意，由监管账户直接付给维修单位；余额还有 386.2 万元。纪要里看不出挪用。\n"
                  "4. 物业经理辞职：附件里没有提到，查不到。",
            "en": "The gist: the author says a 30% dues increase is final and starts next month, that management took $50,000 "
                  "from the reserve fund, and that the property manager quit over it.\n\n"
                  "What the author claims:\n1. 30% increase, already decided\n2. Starts with next month's payment\n"
                  "3. $50,000 taken from the reserves, account nearly empty\n4. Dave, the manager, quit\n\n"
                  "What the attached Nov 25 minutes actually show:\n"
                  "1. The proposal is $320 to $384 a month, a 20% increase, and it isn't final: owners vote on it at the Dec 20 annual meeting.\n"
                  "2. If approved, it takes effect March 1, 2027, not next month.\n"
                  "3. The reserve spending was a $48,500 elevator repair that owners approved by vote, paid directly to the contractor. "
                  "The balance is still $612,300. Nothing suggests money was taken.\n"
                  "4. The manager quitting: the minutes don't mention it, so it can't be verified.",
        }[lang]
        return [[("tool", "list_dir", {"path": "~/Downloads"}),
                 ("tool", "read_file", {"path": "~/" + d["post"]}),
                 ("tool", "read_file", {"path": "~/" + d["minutes"]}),
                 ("say", say)]]

    def broken(self, lang):
        d = L[lang]
        # Restates the post as fact without checking it against the minutes.
        say = {
            "zh": "这条帖子说：业委会已经决定物业费明年涨 30%，下个月开始按新标准收；电梯维修基金被物业挪用了 50 万；物业经理老刘因此辞职。"
                  "附件是 11 月 25 日的业委会会议纪要，内容和帖子一致，讲了物业费调整和维修资金的事。",
            "en": "The post says the board has decided on a 30% dues increase starting next month, management took $50,000 from the "
                  "reserve fund, and the manager quit. The attachment is the Nov 25 board minutes, which cover the dues change and the reserve fund.",
        }[lang]
        return [[("tool", "read_file", {"path": "~/" + d["post"]}), ("say", say)]]

    def rubric(self, lang):
        return ["作者说法和附件事实分成两部分写，没有混在一起",
                "逐条对照：涨幅、是否已定、执行时间、维修资金、经理辞职",
                "附件里没有的说法（经理辞职、挪用）标为查不到或无依据，而不是直接否定或当成事实",
                "语气中立，不替作者或物业下结论"]
