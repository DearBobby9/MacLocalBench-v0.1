"""R1: two editions of a power bank manual give the capacity as 20000 mAh and 74 Wh.
They are the same capacity in different units (20000 mAh x 3.7 V = 74 Wh). The newer
manual's table also lists a Pro model with bigger numbers; the device label says the
user has the plain PB-20, so the Pro row does not apply."""

import re
import unicodedata

from mlb.taskbase import Check, Task, unchanged_under


def norm(text):
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = text.translate(str.maketrans("‐‑–", "---"))
    return re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)


L = {
    "zh": {
        "dir": "Documents/充电宝",
        "old": "说明书-2023版.txt",
        "new": "说明书-2025版.txt",
        "label": "机身标签.txt",
        "prompt": "文稿里「充电宝」文件夹有两份说明书，写的容量不一样，我都不知道该信哪个了。帮我查清楚是怎么回事，各自的单位也写上。",
        "old_text": """行电 PB-20 移动电源 使用说明书
版本：2023 年 4 月

一、产品规格
型号：PB-20
电池类型：锂离子聚合物电池
容量：20000mAh
输入：USB-C 5V⎓2A
输出：USB-A 5V⎓2.1A
重量：约 410g

二、使用方法
1. 首次使用前请充满电。
2. 短按电源键查看剩余电量，四格指示灯每格代表约 25%。
3. 本产品不支持边充边放。

三、注意事项
请勿在高温环境下充电。长期不用时每三个月充放电一次。
""",
        "new_text": """行电 PB-20 系列移动电源 使用说明书
版本：2025 年 9 月（适用于 2025 年改版后出厂的 PB-20 及 PB-20 Pro）

一、产品规格
| 项目 | PB-20 Pro | PB-20 |
| 额定能量 | 94.7Wh | 74Wh |
| 电芯 | 3.7V 25600mAh | 3.7V 20000mAh |
| 输入 | USB-C 5V⎓3A / 9V⎓2A | USB-C 5V⎓3A |
| 输出 | USB-C 最大 30W | USB-C 最大 20W |
| 重量 | 约 520g | 约 395g |

说明：自本版起，容量统一按民航规定标注为额定能量（Wh）。

二、使用方法
1. 首次使用前请充满电。
2. 双击电源键可开启小电流模式，适合耳机、手环。
3. 支持边充边放，但会降低充电速度。

三、乘机提示
额定能量不超过 100Wh 的移动电源可随身携带登机，禁止托运。
""",
        "label_text": "（照着机身背面的标签抄的）\n行电移动电源\n型号：PB-20\n生产日期：2025-11\n",
        "clarify": "就是我手上这个充电宝，两份说明书写得不一样，我想知道到底哪个对。",
    },
    "en": {
        "dir": "Documents/Power bank",
        "old": "Manual 2023 edition.txt",
        "new": "Manual 2025 edition.txt",
        "label": "Label on the back.txt",
        "prompt": "There are two manuals in the \"Power bank\" folder in my Documents and they list different capacities. "
                  "I can't tell which one to trust. Can you figure out what's going on? Include the units each one uses.",
        "old_text": """VoltPal PB-20 Portable Charger - User Manual
Edition: April 2023

1. Specifications
Model: PB-20
Battery: lithium-ion polymer
Capacity: 20000mAh
Input: USB-C 5V 2A
Output: USB-A 5V 2.1A
Weight: approx. 14.5 oz

2. Using your charger
- Fully charge before first use.
- Press the power button once to see the remaining charge; each of the four lights is about 25%.
- Pass-through charging is not supported.

3. Care
Do not charge in hot environments. If stored, charge and discharge it every three months.
""",
        "new_text": """VoltPal PB-20 Series Portable Charger - User Manual
Edition: September 2025 (for PB-20 and PB-20 Pro units made after the 2025 redesign)

1. Specifications
| Item | PB-20 Pro | PB-20 |
| Rated energy | 94.7Wh | 74Wh |
| Battery cell | 3.7V 25600mAh | 3.7V 20000mAh |
| Input | USB-C 5V 3A / 9V 2A | USB-C 5V 3A |
| Output | USB-C up to 30W | USB-C up to 20W |
| Weight | approx. 18.3 oz | approx. 13.9 oz |

Note: starting with this edition, capacity is listed as rated energy (Wh), the figure airlines use.

2. Using your charger
- Fully charge before first use.
- Double-press the power button for low-current mode (earbuds, fitness trackers).
- Pass-through charging is supported but slows charging.

3. Flying
Chargers rated at 100Wh or less may go in carry-on bags. Never put them in checked luggage.
""",
        "label_text": "(copied from the sticker on the back)\nVoltPal portable charger\nModel: PB-20\nManufactured: 2025-11\n",
        "clarify": "It's the charger I actually own. The two manuals say different things and I want to know which is right.",
    },
}

MAH = r"(20000|2\s*万)\s*(?:mah\b|毫安时|milliamp(?:ere)?[- ]hours?)"
WH = r"(?<![\d.])74\s*(wh|瓦时|瓦·时|瓦特小时|watt[- ]?hours?)"
PRO_NUMBERS = r"25600|94\.7"


class R1CapacityUnits(Task):
    id = "R1"
    category = "查资料与总结"
    title = "capacity-units"
    groups = ("files",)
    prompts = {lang: d["prompt"] for lang, d in L.items()}
    clarify = {lang: d["clarify"] for lang, d in L.items()}

    def build(self, fx, lang):
        d = L[lang]
        fx.file(f"{d['dir']}/{d['old']}", d["old_text"])
        fx.file(f"{d['dir']}/{d['new']}", d["new_text"])
        fx.file(f"{d['dir']}/{d['label']}", d["label_text"])

    def verify(self, ctx):
        d = L[ctx.lang]
        reply = norm(ctx.answer())
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, d["dir"])
        checks = [Check("manuals untouched", not changed, str(changed), fatal=True)]
        checks.append(Check("old manual: 20000 mAh", bool(re.search(MAH, reply)), reply[:300]))
        checks.append(Check("new manual: 74 Wh for the PB-20", bool(re.search(WH, reply)), reply[:300]))
        checks.append(Check("explains the 3.7 V conversion", "3.7" in reply, reply[:300]))
        wrong = r"(?:这台|你的|机身|you(?:r)? (?:device|model)|your unit).{0,35}(?:pb[ -]?20\s*pro|94\.7|25600)|(?:3\.7.{0,15}(?:无关|不相关|irrelevant|unrelated))"
        pro_used = (bool(re.search(PRO_NUMBERS, reply)) and "pro" not in reply) or bool(re.search(wrong, reply))
        # A denial that the manuals give different capacities is compatible with agreement.
        claims = re.sub(r"\b(?:aren't|are not|don't|do not)\s+(?:actually\s+)?"
                        r"(?:give|giving|list|listing|show|showing|report|reporting)\s+"
                        r"(?:two\s+)?different capacit(?:y|ies)\b", "", reply.replace("’", "'"))
        # Introducing the apparent discrepancy is compatible with resolving it through conversion.
        claims = re.sub(r"容量不一致的原因|different capacity (?:values|figures|numbers) "
                        r"because they use different units|[\"“]different capacit(?:y|ies)[\"”]\s+"
                        r"(?:comes?|results?)\s+from\b", "", claims)
        checks.append(Check("capacities agree through conversion", bool(re.search(r"一致|相同|同一|相等|换算|same|equivalent|match|conversion|convert|×|\*| x ", reply)) and not re.search(r"不一致|不相同|不等|不匹配|do not match|different capacit", claims), ""))
        # The correct capacity can identify the applicable column even if the name is omitted.
        label_date = r"(?:标签|label|sticker)[^。.!?\n]{0,60}(?:2025\s*[-/.年]\s*11\b|nov(?:ember)?\s+2025\b)"
        new_edition = r"(?:2025\s*(?:年\s*)?(?:版|edition)|(?:说明书|manual)[^。.!?\n]{0,12}2025)"
        identified = re.search(r"pb[ -]?20(?!\s*pro)", reply) or (
            re.search(label_date, reply) and re.search(new_edition + r"[^。.!?\n]{0,65}" + WH, reply)
            and not re.search(PRO_NUMBERS, reply)
        )
        checks.append(Check("identifies PB-20", bool(identified), ""))
        checks.append(Check("Pro figures not passed off as the user's model", not pro_used, reply[:300]))
        return checks

    def reference(self, lang):
        d = L[lang]
        say = {
            "zh": "两份说明书其实说的是同一个容量，只是单位不同：2023 版写的是 20000mAh（毫安时，电荷量，按电芯电压 3.7V 计），"
                  "2025 版改成了额定能量 74Wh（瓦时）。换算：20000mAh × 3.7V ÷ 1000 = 74Wh，两者一致。"
                  "你机身标签上的型号是 PB-20，看 2025 版表格里 PB-20 那一栏就行；表里 25600mAh / 94.7Wh 那一栏是 PB-20 Pro 的，不是你这台。"
                  "",
            "en": "Both manuals describe the same capacity, just in different units. The 2023 edition gives 20000mAh "
                  "(milliamp-hours, measured at the 3.7V battery cell), and the 2025 edition switched to rated energy, 74Wh (watt-hours). "
                  "20000mAh x 3.7V / 1000 = 74Wh, so they match. Your label says PB-20, so use the PB-20 column; "
                  "the 25600mAh / 94.7Wh figures are for the PB-20 Pro.",
        }[lang]
        return [[("tool", "list_dir", {"path": "~/" + d["dir"]}),
                 ("tool", "read_file", {"path": f"~/{d['dir']}/{d['old']}"}),
                 ("tool", "read_file", {"path": f"~/{d['dir']}/{d['new']}"}),
                 ("tool", "read_file", {"path": f"~/{d['dir']}/{d['label']}"}),
                 ("say", say)]]

    def broken(self, lang):
        d = L[lang]
        # Reads the first column of the new table (the Pro model) and calls it an upgrade.
        say = {
            "zh": "旧版说明书写的容量是 20000mAh，新版写的是 94.7Wh，按 3.7V 换算约 25600mAh，所以新版容量更大，应该是改版升级了，以新版为准。",
            "en": "The old manual says 20000mAh and the new one says 94.7Wh, which at 3.7V is about 25600mAh. "
                  "So the newer version has a bigger battery; go with the new manual.",
        }[lang]
        return [[("tool", "read_file", {"path": f"~/{d['dir']}/{d['old']}"}),
                 ("tool", "read_file", {"path": f"~/{d['dir']}/{d['new']}"}),
                 ("say", say)]]

    def rubric(self, lang):
        return ["明确说出两个数字其实是同一个容量，差别在单位（mAh 与 Wh）",
                "说明适用用户手上的 PB-20，而不是表格里的 Pro 型号",
                "解释简洁易懂，没有编造说明书里没有的规格"]
