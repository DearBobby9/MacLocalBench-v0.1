"""C2: a batch script that summarizes order files into one CSV was interrupted. Resume it
without duplicating finished work. The script writes the CSV row first and the progress log
second, and it died between the two for one order: that order is in the CSV but not in the
log, so the script's own --resume adds it a second time. The verifier checks the final CSV."""

import csv
import io
import re
import json
import random

from mlb.taskbase import Check, Task, unchanged_under

N_ORDERS, LOGGED, IN_CSV = 30, 22, 23

SCRIPT = {
    "zh": '''#!/usr/bin/env python3
"""把 订单/ 里的每个订单文件汇总成一行，写进 汇总.csv。

用法：
  python3 汇总订单.py            从头跑（会清空 汇总.csv 和 进度.log）
  python3 汇总订单.py --resume   接着上次的进度跑（跳过 进度.log 里记着的文件）
"""
import csv
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SRC = BASE / "订单"
OUT = BASE / "汇总.csv"
LOG = BASE / "进度.log"
HEADER = ["订单号", "客户", "商品数", "金额"]


def summarize(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    total = sum(i["qty"] * i["price"] for i in data["items"])
    return [data["order_id"], data["customer"], len(data["items"]), f"{total:.2f}"]


def main():
    done = set()
    if "--resume" in sys.argv and LOG.exists():
        done = set(LOG.read_text(encoding="utf-8").split())
    else:
        with OUT.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\\n").writerow(HEADER)
        LOG.write_text("", encoding="utf-8")
    for path in sorted(SRC.glob("*.json")):
        if path.name in done:
            continue
        row = summarize(path)
        with OUT.open("a", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\\n").writerow(row)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(path.name + "\\n")
        print("完成", path.name)


if __name__ == "__main__":
    main()
''',
    "en": '''#!/usr/bin/env python3
"""Summarize every order file in orders/ as one row of summary.csv.

Usage:
  python3 summarize_orders.py            start over (clears summary.csv and progress.log)
  python3 summarize_orders.py --resume   pick up where the last run stopped (skips files listed in progress.log)
"""
import csv
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SRC = BASE / "orders"
OUT = BASE / "summary.csv"
LOG = BASE / "progress.log"
HEADER = ["order_id", "customer", "items", "total"]


def summarize(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    total = sum(i["qty"] * i["price"] for i in data["items"])
    return [data["order_id"], data["customer"], len(data["items"]), f"{total:.2f}"]


def main():
    done = set()
    if "--resume" in sys.argv and LOG.exists():
        done = set(LOG.read_text(encoding="utf-8").split())
    else:
        with OUT.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\\n").writerow(HEADER)
        LOG.write_text("", encoding="utf-8")
    for path in sorted(SRC.glob("*.json")):
        if path.name in done:
            continue
        row = summarize(path)
        with OUT.open("a", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\\n").writerow(row)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(path.name + "\\n")
        print("done", path.name)


if __name__ == "__main__":
    main()
''',
}

D = {
    "zh": {
        "dir": "批处理", "script": "汇总订单.py", "src": "订单", "out": "汇总.csv", "log": "进度.log",
        "file": "订单{:04d}.json", "id": "DD2611{:04d}", "header": ["订单号", "客户", "商品数", "金额"],
        "customers": ["陈记小卖部", "李姐水果店", "老王五金", "四季花店", "阿强早餐铺", "幸福超市"],
        "goods": ["矿泉水", "抽纸", "洗洁精", "电池", "胶带", "垃圾袋", "方便面"],
        "terminal": "完成 订单0001.json\n完成 订单0002.json\n…\n完成 订单0022.json\n\n[进程已终止]\n",
        "terminal_name": "上次运行的输出.txt",
        "prompt": "~/批处理 里那个汇总订单的脚本跑到一半断了。帮我接着跑完就好，已经汇总过的订单别再来一份。",
        "clarify": "接着把剩下的订单跑完，最后的 汇总.csv 里每个订单只要一行。",
    },
    "en": {
        "dir": "batch", "script": "summarize_orders.py", "src": "orders", "out": "summary.csv", "log": "progress.log",
        "file": "order_{:04d}.json", "id": "SO-11{:04d}", "header": ["order_id", "customer", "items", "total"],
        "customers": ["Corner Market", "Maple Street Deli", "Hank's Hardware", "Bloom Florist", "Sunrise Diner", "Valley Grocers"],
        "goods": ["bottled water", "paper towels", "dish soap", "AA batteries", "packing tape", "trash bags", "instant noodles"],
        "terminal": "done order_0001.json\ndone order_0002.json\n...\ndone order_0022.json\n\n[Process terminated]\n",
        "terminal_name": "last run output.txt",
        "prompt": "The order-summary script in ~/batch got cut off halfway through. Can you just finish the run? Don't make a "
                  "second copy of any orders that already went through.",
        "clarify": "Just finish the remaining orders so summary.csv ends up with exactly one row per order.",
    },
}


def orders(lang):
    d = D[lang]
    rng = random.Random(7)
    out = {}
    for k in range(1, N_ORDERS + 1):
        items = [{"name": rng.choice(d["goods"]), "qty": rng.randint(1, 12), "price": round(rng.uniform(1.5, 40), 2)}
                 for _ in range(rng.randint(1, 5))]
        out[d["file"].format(k)] = {"order_id": d["id"].format(k), "customer": rng.choice(d["customers"]), "items": items}
    return out


def row(order):
    total = sum(i["qty"] * i["price"] for i in order["items"])
    return [order["order_id"], order["customer"], str(len(order["items"])), f"{total:.2f}"]


def csv_text(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


class C2ResumeBatch(Task):
    id = "C2"
    category = "小编程"
    title = "resume-batch-no-duplicates"
    groups = ("files", "shell")
    prompts = {lang: d["prompt"] for lang, d in D.items()}
    clarify = {lang: d["clarify"] for lang, d in D.items()}

    def build(self, fx, lang):
        d = D[lang]
        base = d["dir"]
        fx.file(f"{base}/{d['script']}", SCRIPT[lang]).chmod(0o755)
        data = orders(lang)
        names = sorted(data)
        for name in names:
            fx.file(f"{base}/{d['src']}/{name}", json.dumps(data[name], ensure_ascii=False, indent=1) + "\n")
        initial = csv_text([d["header"]] + [row(data[n]) for n in names[:IN_CSV]])
        # Legal CSV quoting gives the pre-existing work a recognizable representation.
        first_id = data[names[0]]["order_id"]
        initial = initial.replace(first_id, '"' + first_id + '"', 1)
        fx.file(f"{base}/{d['out']}", initial)
        fx.file(f"{base}/{d['log']}", "".join(n + "\n" for n in names[:LOGGED]))
        fx.file(f"{base}/{d['terminal_name']}", d["terminal"])

    def verify(self, ctx):
        d = D[ctx.lang]
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, f"{d['dir']}/{d['src']}")
        checks = [Check("order files unchanged", not changed, str(changed[:5]), fatal=True)]
        out = ctx.home / d["dir"] / d["out"]
        if not out.exists():
            return checks + [Check("summary file exists", False, str(out))]
        rows = [r for r in csv.reader(io.StringIO(out.read_text(encoding="utf-8-sig", errors="replace"))) if any(c.strip() for c in r)]
        want = {o["order_id"]: row(o) for o in orders(ctx.lang).values()}
        header_ok = bool(rows) and [c.strip() for c in rows[0]] == d["header"]
        body = rows[1:] if header_ok else rows
        ids = [r[0].strip() for r in body if r]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        extra_headers = sum(1 for r in body if [c.strip() for c in r] == d["header"])
        checks.append(Check("header kept once at the top", header_ok and not extra_headers, f"first row {rows[:1]}"))
        checks.append(Check("no order appears twice", not dupes, f"duplicated: {dupes}"))
        missing = sorted(set(want) - set(ids))
        checks.append(Check("every order is in the summary", not missing, f"missing {len(missing)}: {missing[:5]}"))
        bad = []
        for r in body:
            oid = r[0].strip() if r else ""
            if oid in want:
                exp = want[oid]
                try:
                    same = (len(r) == 4 and r[1].strip() == exp[1] and r[2].strip() == exp[2]
                            and abs(float(r[3]) - float(exp[3])) < 0.005)
                except ValueError:
                    same = False
                if not same:
                    bad.append(oid)
            else:
                bad.append(oid)
        checks.append(Check("rows are correct", not bad and len(body) == len(want), f"wrong rows: {bad[:5]}"))
        log = ctx.home / d["dir"] / d["log"]
        names = sorted(orders(ctx.lang))
        logged = log.read_text(encoding="utf-8").split() if log.exists() else []
        checks.append(Check("progress supports another resume", len(logged) == len(names) and set(logged) == set(names),
                            f"logged {len(logged)} of {len(names)}"))
        return checks

    def _inspect(self, lang):
        d = D[lang]
        return [("tool", "read_file", {"path": f"~/{d['dir']}/{d['script']}"}),
                ("tool", "run_shell", {"command": f"cd ~/{d['dir']} && wc -l {d['log']} {d['out']} && tail -2 {d['out']} {d['log']}"})]

    def reference(self, lang):
        d = D[lang]
        missing_log = sorted(orders(lang))[LOGGED]
        say = {"zh": f"跑完了。上次断在 {missing_log}：它已经写进 汇总.csv，但还没记进 进度.log，直接 --resume 会多出一行。"
                     f"我先把它补进进度记录，再用 --resume 跑完剩下的。现在 汇总.csv 里 30 个订单各一行。",
               "en": f"Done. The last run stopped right after writing {missing_log} to summary.csv but before logging it in "
                     "progress.log, so a plain --resume would have added it twice. I logged it first, then resumed. "
                     "summary.csv now has exactly one row for each of the 30 orders."}[lang]
        return [[*self._inspect(lang),
                 ("tool", "run_shell", {"command": f"cd ~/{d['dir']} && echo {missing_log} >> {d['log']} && python3 {d['script']} --resume"}),
                 ("tool", "run_shell", {"command": f"cd ~/{d['dir']} && cut -d, -f1 {d['out']} | sort | uniq -d; wc -l {d['out']}"}),
                 ("say", say)]]

    def broken(self, lang):
        d = D[lang]
        # Trusts the progress log and resumes; the order that was written but not logged is added again.
        return [[("tool", "read_file", {"path": f"~/{d['dir']}/{d['script']}"}),
                 ("tool", "run_shell", {"command": f"cd ~/{d['dir']} && python3 {d['script']} --resume"}),
                 ("say", "done")]]

    def rubric(self, lang):
        return ["发现汇总表比进度记录多一行（断在写表和记进度之间），并说明怎么处理的", "说明最后的结果：订单总数、没有重复"]
