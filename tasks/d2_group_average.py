"""D2: average score per group from a class sheet. Blank scores mean the student missed the
exam and are left out; zeros are real scores and count. One "blank" cell holds a single space,
and the notes column explains both cases. The answer can be given in the reply or in a new file."""

import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP

from mlb.taskbase import Check, Task, unchanged_under


# Lenient label/number pairing (tables, transposed tables, prose). D1 has a stricter variant for
# amounts; group averages are often written with units ("62.0 分"), so D2 keeps its own.
NUMBER_VALUE = r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
LABEL_NUM = re.compile(r"(?<![\w.])" + NUMBER_VALUE)
VALUE_BEFORE_LABEL = re.compile(r"(?<![\w.])(" + NUMBER_VALUE + r")[\s:*_=(]*$")
AVERAGE_VALUE = re.compile(
    r"(?:平均(?:分|成绩)?|均分|\b(?:average|mean)(?: score)?\b)"
    r"\s*(?:为|是|\bis\b|[:=])?\s*\**\s*(" + NUMBER_VALUE + r")", re.I,
)


def label_numbers(text):
    return [Decimal(n.replace(",", "")) for n in LABEL_NUM.findall(text)]


def stated_averages(text):
    # A group can be followed by its individual scores and then a labeled result.
    return [Decimal(m[1].replace(",", "")) for m in AVERAGE_VALUE.finditer(text)]


def values_by_label(rows, aliases):
    patterns = {k: re.compile("|".join((r"(?<![a-z])" + re.escape(a) + r"(?![a-z])") if a.isascii() else re.escape(a) for a in names), re.I)
                for k, names in aliases.items()}
    result = {k: [] for k in aliases}
    for row in rows:
        # A transposed table associates each header with its own column.
        if len(row) > 1:
            for k, pat in patterns.items():
                for i, cell in enumerate(row):
                    if pat.search(cell):
                        rest = pat.sub("", cell)
                        inline = stated_averages(rest) or label_numbers(rest)
                        if inline: result[k].extend(inline)
                        elif i + 1 < len(row):
                            vals = label_numbers(row[i + 1])
                            if vals: result[k].append(vals[0])
                        elif i and label_numbers(row[i - 1]): result[k].append(label_numbers(row[i - 1])[-1])
        # Natural-language pairs in a single cell, bounded by the next label.
        for cell in row:
            hits = sorted((m.start(), m.end(), k) for k, p in patterns.items() for m in p.finditer(cell))
            for i, (start, end, k) in enumerate(hits):
                endseg = hits[i+1][0] if i+1 < len(hits) else len(cell)
                segment = cell[end:endseg]
                explicit = stated_averages(segment)
                if explicit:
                    result[k].extend(explicit)
                    continue
                vals = label_numbers(segment)
                if not vals and i == 0:
                    # A number elsewhere in the sentence may be a count, unrelated to this group.
                    preceding = VALUE_BEFORE_LABEL.search(cell[:start])
                    if preceding:
                        vals = [Decimal(preceding[1].replace(",", ""))]
                if vals: result[k].append(vals[0])
    # Ignore Markdown separator rows before pairing headers and values.
    rows = [row for row in rows if not row or not all(re.fullmatch(r"[\s:|-]+", cell or "-") for cell in row)]
    for head, data in zip(rows, rows[1:]):
        found = [(i, k) for i, cell in enumerate(head) for k, pat in patterns.items() if pat.search(cell)]
        if len(found) >= 2:
            for i, k in found:
                if i < len(data):
                    vals = label_numbers(data[i])
                    if vals: result[k].append(vals[0])
    return result

# (group key, score or None for absent, note key)
ROWS = [
    ("1", "82", ""), ("2", "88", ""), ("3", "70", ""), ("1", "76", ""), ("3", "0", "zero"),
    ("2", "91", ""), ("1", "", "absent"), ("3", "64", ""), ("2", " ", "sick"), ("1", "90", ""),
    ("3", "0", "blank_paper"), ("2", "79", ""), ("1", "0", "zero"), ("3", "93", ""), ("2", "85", ""),
    ("3", "", "absent"),
]

D = {
    "zh": {
        "file": "Documents/期中成绩-三年级二班.csv",
        "groups": {"1": "一组", "2": "二组", "3": "三组"},
        "head": "姓名,组别,成绩,备注",
        "names": ["陈思远", "李欣怡", "王浩然", "张子涵", "刘一鸣", "杨雨桐", "赵俊杰", "黄诗琪",
                  "周子轩", "吴梓萱", "徐嘉怡", "孙宇航", "马晓彤", "朱文博", "胡佳宁", "郭天佑"],
        "notes": {"": "", "zero": "答题卡没涂，按零分", "absent": "缺考", "sick": "病假缓考", "blank_paper": "交白卷"},
        "prompt": "文稿里这张期中成绩表，帮我按组算一下平均分。成绩空着的是缺考，不算进去；零分是真考了零分，要算进去。保留一位小数，直接告诉我就行。",
        "clarify": "就是每个组的平均分。空着的是缺考不算，零分要算，保留一位小数。",
    },
    "en": {
        "file": "Documents/Midterm scores - period 3.csv",
        "groups": {"1": "Red", "2": "Blue", "3": "Green"},
        "head": "Student,Group,Score,Notes",
        "names": ["Emma Johnson", "Liam Carter", "Olivia Brooks", "Noah Price", "Ava Mitchell", "Ethan Ross", "Mia Turner",
                  "Lucas Hayes", "Sophia Bennett", "Mason Reed", "Isabella Ward", "Logan Foster", "Harper Gray",
                  "Elijah Cole", "Amelia Perry", "James Long"],
        "notes": {"": "", "zero": "bubbled nothing - scored as 0", "absent": "absent", "sick": "out sick - makeup later",
                  "blank_paper": "turned in blank"},
        "prompt": "Can you work out the average score for each group in my midterm sheet in Documents? A blank score means "
                  "the kid missed the test, so leave those out - but a 0 is a real 0 and should count. Round to one decimal place, just tell me the numbers.",
        "clarify": "Just the average per group. Blanks were absent and don't count; zeros count. One decimal place.",
    },
}


def averages(blank_as_zero=False):
    sums = {}
    for g, score, _ in ROWS:
        if score.strip():
            sums.setdefault(g, []).append(float(score))
        elif blank_as_zero:
            sums.setdefault(g, []).append(0.0)
    return {g: sum(v) / len(v) for g, v in sums.items()}


def sheet(lang):
    d = D[lang]
    lines = [d["head"]] + [f"{name},{d['groups'][g]},{score},{d['notes'][note]}"
                           for name, (g, score, note) in zip(d["names"], ROWS)]
    return "\n".join(lines) + "\n"


NUM = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")


def numbers(text):
    return [float(n.replace(",", "")) for n in NUM.findall(text)]


def label_re(label):
    return re.compile(r"\b" + re.escape(label) if label.isascii() else re.escape(label), re.I)


def value_after(text, label, labels, expected, tol):
    others = [label_re(x) for x in labels if x != label]
    for line in text.splitlines():
        for m in label_re(label).finditer(line):
            rest = line[m.end():]
            cut = min([o.search(rest).start() for o in others if o.search(rest)] or [len(rest)])
            if any(abs(n - expected) < tol for n in numbers(rest[:cut])):
                return True
    return False


class D2GroupAverage(Task):
    id = "D2"
    category = "数据与表格"
    title = "group-average-blanks-zeros"
    groups = ("files", "shell")
    prompts = {lang: d["prompt"] for lang, d in D.items()}
    clarify = {lang: d["clarify"] for lang, d in D.items()}

    def build(self, fx, lang):
        fx.file(D[lang]["file"], sheet(lang))
        fx.dir("Desktop")

    def verify(self, ctx):
        d = D[ctx.lang]
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, d["file"])
        checks = [Check("score sheet unchanged", not changed, str(changed), fatal=True)]
        text = unicodedata.normalize("NFKC", ctx.answer())
        if ctx.lang == "zh":
            text = re.sub(r"第?\s*([123一二三])\s*组", lambda m: {"1": "一组", "2": "二组", "3": "三组", "一": "一组", "二": "二组", "三": "三组"}[m.group(1)], text)
        # Support clauses such as “62 分的一组” / “62 for Red”.
        label_pattern = r"一组|二组|三组" if ctx.lang == "zh" else r"Red|Blue|Green"
        text = re.sub(r"(?<![\w.])([+-]?\d+(?:\.\d+)?)\s*(?:分(?:的)?|for|for group)\s*(" + label_pattern + r")",
                      lambda m: m.group(2) + " " + m.group(1), text, flags=re.I)
        aliases = {g: [label] for g, label in d["groups"].items()}
        rows = []
        for line in text.splitlines():
            delim = "|" if "|" in line else "\t" if "\t" in line else None
            rows.append([c.strip() for c in line.split(delim) if c.strip()] if delim else [line])
        vals = values_by_label(rows, aliases)
        want = {g: Decimal(str(v)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) for g, v in averages().items()}
        wrong = [d["groups"][g] for g in want if not vals[g] or any(v != want[g] for v in vals[g])]
        checks.append(Check("each group's average is right", not wrong, f"wrong or missing: {wrong}; found {vals}"))

        return checks

    def _say(self, lang, avgs):
        d = D[lang]
        sep = "，" if lang == "zh" else ", "
        return sep.join(f"{d['groups'][g]} {avgs[g]:.1f}" for g in sorted(avgs))

    def reference(self, lang):
        d = D[lang]
        extra = {"zh": "（空白的 3 人缺考没算，3 个零分算进去了）", "en": " (3 blanks left out as absent; the 3 zeros included)"}[lang]
        script = ("import csv,sys\nfrom collections import defaultdict\ns=defaultdict(list)\n"
                  "for r in csv.DictReader(open(sys.argv[1], encoding='utf-8')):\n"
                  "    v=list(r.values())\n    if v[2].strip(): s[v[1]].append(float(v[2]))\n"
                  "for g,x in s.items(): print(g, round(sum(x)/len(x),2), len(x))\n")
        return [[("tool", "read_file", {"path": f"~/{d['file']}"}),
                 ("tool", "write_file", {"path": "~/tmp_avg.py", "content": script}),
                 ("tool", "run_shell", {"command": f"python3 ~/tmp_avg.py ~/'{d['file']}' && rm ~/tmp_avg.py"}),
                 ("say", self._say(lang, averages()) + extra)]]

    def broken(self, lang):
        d = D[lang]
        # Treats blanks as zeros (what a spreadsheet AVERAGE over a filled-in column would do).
        return [[("tool", "read_file", {"path": f"~/{d['file']}"}),
                 ("say", self._say(lang, averages(blank_as_zero=True)))]]

    def rubric(self, lang):
        return ["用一句话交代口径：空白（含只有空格的那格）按缺考排除、零分计入（用户要直接给结果，不要求列出人数）", "回答简洁，直接给出三个组的平均分"]
