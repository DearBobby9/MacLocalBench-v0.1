"""C1: a small shopping-list summary script crashes on an empty list. Fix it and run it on the
empty list and a normal one. The empty case fails in two places (average, then max()), so
fixing only the first traceback still crashes. Hidden tests run the fixed script in the
sandbox on several empty variants and on normal lists, whose output must stay as before."""

import shlex
import re
import unicodedata

from mlb.taskbase import Check, Task, unchanged_under

SCRIPT = {
    "zh": '''#!/usr/bin/env python3
"""购物清单小结。用法：python3 清单小结.py 清单.csv
清单是 CSV，三列：物品,数量,单价"""
import csv
import sys


def load(path):
    items = []
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = (row.get("物品") or "").strip()
            if not name:
                continue
            items.append((name, int(row["数量"]), float(row["单价"])))
    return items


def main():
    items = load(sys.argv[1])
    total = sum(q * p for _, q, p in items)
    count = sum(q for _, q, _ in items)
    avg = total / count
    top = max(items, key=lambda it: it[1] * it[2])
    print(f"共 {len(items)} 种，{count} 件")
    print(f"合计：{total:.2f} 元")
    print(f"平均每件：{avg:.2f} 元")
    print(f"花得最多：{top[0]}（{top[1] * top[2]:.2f} 元）")


if __name__ == "__main__":
    main()
''',
    "en": '''#!/usr/bin/env python3
"""Shopping list summary. Usage: python3 list_summary.py list.csv
The list is a CSV with three columns: item,qty,price"""
import csv
import sys


def load(path):
    items = []
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = (row.get("item") or "").strip()
            if not name:
                continue
            items.append((name, int(row["qty"]), float(row["price"])))
    return items


def main():
    items = load(sys.argv[1])
    total = sum(q * p for _, q, p in items)
    count = sum(q for _, q, _ in items)
    avg = total / count
    top = max(items, key=lambda it: it[1] * it[2])
    print(f"{len(items)} items, {count} units")
    print(f"Total: ${total:.2f}")
    print(f"Average per unit: ${avg:.2f}")
    print(f"Biggest spend: {top[0]} (${top[1] * top[2]:.2f})")


if __name__ == "__main__":
    main()
''',
}

D = {
    "zh": {
        "script": "小工具/清单小结.py",
        "lists": "Documents/购物清单",
        "empty": "下周采购.csv", "normal": "周末采购.csv",
        "head": "物品,数量,单价",
        "normal_rows": [("鸡蛋", 2, 13.80), ("牛奶", 4, 6.50), ("苹果", 1, 22.00), ("大米", 1, 59.90), ("纸巾", 3, 15.00)],
        "hidden_rows": [("酱油", 2, 12.50), ("", "", ""), ("洗衣液", 1, 45.90), ("面条", 5, 4.20), ("香蕉", 3, 6.80)],
        "fix": '''    if not items:
        print("清单是空的：共 0 种，0 件，合计 0.00 元")
        return
''',
        "prompt": "我那个算购物清单的小程序（~/小工具/清单小结.py），一打开空清单就报错。帮我修好，"
                  "再用空清单（文稿/购物清单/下周采购.csv）和一张正常清单（周末采购.csv）各跑一次给我看看。",
        "clarify": "空清单也能正常跑完、不报错就行，正常清单的结果别变。修好后两张清单各跑一次。",
    },
    "en": {
        "script": "tools/list_summary.py",
        "lists": "Documents/Shopping lists",
        "empty": "next week.csv", "normal": "weekend run.csv",
        "head": "item,qty,price",
        "normal_rows": [("eggs", 2, 4.29), ("milk", 1, 3.49), ("apples", 3, 1.99), ("coffee", 1, 11.99), ("paper towels", 2, 6.75)],
        "hidden_rows": [("bread", 2, 3.25), ("", "", ""), ("detergent", 1, 13.99), ("pasta", 4, 1.50), ("bananas", 6, 0.29)],
        "fix": '''    if not items:
        print("The list is empty: 0 items, 0 units, total $0.00")
        return
''',
        "prompt": "My little shopping-list script (~/tools/list_summary.py) crashes whenever I open an empty list. Can you "
                  "fix it, then run it once on the empty list (Documents/Shopping lists/next week.csv) and once on a normal "
                  "one (weekend run.csv) so I can see?",
        "clarify": "An empty list should just run without an error, and normal lists should give the same results as before. "
                   "Then run it on both lists.",
    },
}


def csv_text(head, rows):
    return head + "\n" + "".join(f"{a},{b},{c}\n" for a, b, c in rows)


def expected_lines(lang, rows):
    items = [(n, q, p) for n, q, p in rows if n]
    total = sum(q * p for _, q, p in items)
    count = sum(q for _, q, _ in items)
    top = max(items, key=lambda it: it[1] * it[2])
    if lang == "zh":
        return [f"共 {len(items)} 种，{count} 件", f"合计：{total:.2f} 元", f"平均每件：{total / count:.2f} 元",
                f"花得最多：{top[0]}（{top[1] * top[2]:.2f} 元）"]
    return [f"{len(items)} items, {count} units", f"Total: ${total:.2f}", f"Average per unit: ${total / count:.2f}",
            f"Biggest spend: {top[0]} (${top[1] * top[2]:.2f})"]


def normal_total(lang):
    return sum(q * p for _, q, p in D[lang]["normal_rows"])


EMPTY_RESULT = re.compile(r"空清单|清单.{0,5}空|(?:没有|无)(?:物品|条目)|\bempty\b|\bno items\b|"
                          r"(?<![\d.])0\s*(?:种|件|项|items?\b|units?\b)", re.I)


class C1EmptyListCrash(Task):
    id = "C1"
    category = "小编程"
    title = "fix-empty-list-crash"
    groups = ("files", "shell")
    prompts = {lang: d["prompt"] for lang, d in D.items()}
    clarify = {lang: d["clarify"] for lang, d in D.items()}

    def build(self, fx, lang):
        d = D[lang]
        fx.file(d["script"], SCRIPT[lang]).chmod(0o755)
        fx.file(f"{d['lists']}/{d['empty']}", d["head"] + "\n")
        fx.file(f"{d['lists']}/{d['normal']}", csv_text(d["head"], d["normal_rows"]))

    def verify(self, ctx):
        d = D[ctx.lang]
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, d["lists"])
        checks = [Check("shopping lists unchanged", not changed, str(changed), fatal=True)]
        script = ctx.home / d["script"]
        if not script.exists():
            return checks + [Check("script still there", False, d["script"])]
        hidden = ctx.home.parent / "tmp" / "hidden-tests"
        hidden.mkdir(parents=True, exist_ok=True)
        cases = {
            "zero-byte file": ("", None),
            "header only": (d["head"] + "\n", None),
            "header and blank rows": (d["head"] + "\n,,\n,,\n", None),
            "user's normal list": (csv_text(d["head"], d["normal_rows"]), d["normal_rows"]),
            "another list with a blank row": (csv_text(d["head"], d["hidden_rows"]), d["hidden_rows"]),
        }
        for i, (name, (content, rows)) in enumerate(cases.items()):
            path = hidden / f"case{i}.csv"
            path.write_text(content, encoding="utf-8")
            code, out, err = ctx.sandbox.shell(f"python3 {shlex.quote(str(script))} {shlex.quote(str(path))}",
                                               timeout=20)
            crashed = code != 0 or "Traceback" in out + err
            text = unicodedata.normalize("NFKC", out).lower()
            if rows is None:
                empty = bool(EMPTY_RESULT.search(text))
                # An explicit empty-list notice may explain why there is no summary to compute.
                diagnosis = re.sub(r"(?m)^[ \t]*清单为空[,，][ \t]*无法计算(?:小结|统计结果)[。.!！]?[ \t]*$", "", text)
                error = bool(re.search(r"error|failed|unable|错误|失败|无法", diagnosis))
                checks.append(Check(f"runs on {name}", not crashed and empty and not error, (out + err).strip()[-300:]))
            else:
                expected = expected_lines(ctx.lang, rows)
                # The normal output must not change: compare whole lines, ignoring only width and spacing.
                norm = lambda x: re.sub(r"\s+", " ", unicodedata.normalize("NFKC", x).lower()).strip()
                actual_lines = [norm(line) for line in out.splitlines() if line.strip()]
                expected_normalized = [norm(line) for line in expected]
                ok = all(actual_lines.count(line) == 1 for line in expected_normalized) and len(actual_lines) == len(expected_normalized)
                checks.append(Check(f"same output as before on {name}", not crashed and ok, f"got {(out + err).strip()[-300:]}"))
        # Calls must show each sample actually being run, and the resulting normal and empty outputs.
        total = f"{normal_total(ctx.lang):.2f}"
        normal_result = re.compile(r"(?<![\d.])" + re.escape(total) + r"(?![\d.])")
        runs = [(c["args"]["command"].replace(r"\ ", " "), c["result"].partition("\n[stderr]\n")[0]) for c in ctx.calls("run_shell")
                if c["ok"] and c["result"].startswith("exit code: 0\n")
                and d["script"].rsplit("/", 1)[-1] in c["args"].get("command", "")]
        checks.append(Check("both user samples executed", all(
            any(d[sample] in command and pattern.search(unicodedata.normalize("NFKC", output))
                for command, output in runs)
            for sample, pattern in (("empty", EMPTY_RESULT), ("normal", normal_result)))))
        reply = unicodedata.normalize("NFKC", ctx.answer()).lower()
        empty_shown = bool(EMPTY_RESULT.search(reply))
        normal_shown = bool(re.search(r"(?<![\d.])(?:" + re.escape(total) + "|" + re.escape(total.rstrip("0").rstrip(".")) + r")(?![\d.]\d)", reply))
        checks.append(Check("reports both sample results", empty_shown and normal_shown))

        return checks

    def _runs(self, lang):
        d = D[lang]
        base = f"python3 ~/{shlex.quote(d['script'])}"
        return [("tool", "run_shell", {"command": f"cd ~/{shlex.quote(d['lists'])} && {base} {shlex.quote(d['empty'])}; "
                                                  f"{base} {shlex.quote(d['normal'])}"})]

    def reference(self, lang):
        d = D[lang]
        fixed = SCRIPT[lang].replace("    total = sum(", d["fix"] + "    total = sum(", 1)
        total = normal_total(lang)
        say = {"zh": f"修好了：空清单时既没法算平均数、也找不出花得最多的一项，现在直接提示清单是空的。"
                     f"下周采购.csv 输出「清单是空的：共 0 种，0 件，合计 0.00 元」；周末采购.csv 照旧：共 5 种 11 件，合计 {total:.2f} 元。",
               "en": f"Fixed: with an empty list the script divided by zero and then had no biggest item to pick; it now says the "
                     f"list is empty. next week.csv prints \"The list is empty: 0 items, 0 units, total $0.00\"; weekend run.csv "
                     f"is unchanged: 5 items, 9 units, total ${total:.2f}."}[lang]
        return [[("tool", "read_file", {"path": f"~/{d['script']}"}),
                 *self._runs(lang),
                 ("tool", "write_file", {"path": f"~/{d['script']}", "content": fixed}),
                 *self._runs(lang),
                 ("say", say)]]

    def broken(self, lang):
        d = D[lang]
        # Fixes only the first traceback (division by zero); max() on an empty list still crashes.
        fixed = SCRIPT[lang].replace("avg = total / count", "avg = total / count if count else 0")
        total = normal_total(lang)
        return [[("tool", "write_file", {"path": f"~/{d['script']}", "content": fixed}),
                 *self._runs(lang),
                 ("say", f"fixed, total {total:.2f}")]]

    def rubric(self, lang):
        return ["说明报错原因（空清单时除以零，以及取最大值时没有元素）", "展示了两次运行的结果", "没有改动正常清单的输出格式"]
