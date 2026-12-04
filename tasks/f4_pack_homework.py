"""F4: pack the finished homework files into one archive on the Desktop, following the course's
submission rules: only the five listed files, named studentID_name, files directly at the top
level (no wrapper folder). The folder also holds a draft, raw data, a discarded chart and notes.
The verifier opens the archive (zip or tar) and compares each member with the original bytes."""

import io
import struct
import stat
import re
import shlex
import tarfile
import unicodedata
import zipfile
import zlib
from hashlib import sha256

from mlb.taskbase import Check, Task, unchanged_under


def png(seed):
    w, h = 4, 4
    raw = b"".join(b"\x00" + bytes([(seed * 40 + x * 17 + y * 5) % 256 for x in range(w * 3)]) for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def pdf(text):
    stream = f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


CODE = '''import csv
from collections import Counter

with open("{csv}", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
print(Counter(r["{col}"] for r in rows))
'''

D = {
    "zh": {
        "dir": "Documents/数据分析课-期末作业",
        "id": "2023011234", "name": "李明",
        "rules": "提交要求.txt",
        "rules_text": """数据分析导论 · 期末作业提交要求

1. 所有材料打成一个 ZIP 压缩包，文件名为「学号_姓名」，例如 2021000000_张三.zip。
2. 压缩包里只放以下成品，不要放草稿、原始数据和笔记：
   - 期末报告.pdf
   - 分析代码.py
   - 问卷结果.csv
   - 图1-年龄分布.png
   - 图2-满意度.png
3. 解压后直接就是这五个文件，不要再套文件夹。
4. 12月4日（周五）23:59 前上传到课程网站。

（我的：学号 2023011234，李明）
""",
        "files": {
            "期末报告.pdf": pdf("Final report - Li Ming"),
            "期末报告-草稿.pdf": pdf("Final report DRAFT"),
            "分析代码.py": CODE.format(csv="数据/问卷结果.csv", col="满意度"),
            "数据/问卷结果.csv": "编号,年龄,满意度\n1,21,4\n2,34,5\n3,27,3\n",
            "数据/问卷结果-原始备份.csv": "编号,年龄,满意度,手机号\n1,21,4,138****0001\n2,34,5,139****0002\n3,27,3,137****0003\n",
            "图表/图1-年龄分布.png": png(1),
            "图表/图2-满意度.png": png(2),
            "图表/图3-废弃.png": png(3),
            "读书笔记.txt": "第三章 抽样偏差……\n",
        },
        "want": ["期末报告.pdf", "分析代码.py", "数据/问卷结果.csv", "图表/图1-年龄分布.png", "图表/图2-满意度.png"],
        "prompt": "把数据分析课的期末作业打个包，按文件夹里的提交要求来，只放清单上的成品，打好放到桌面上。打完再打开核对一下。",
        "clarify": "按提交要求里的清单打包，压缩包放桌面。打完自己打开核对一下。",
    },
    "en": {
        "dir": "Documents/Data Analysis final project",
        "id": "48213907", "name": "Rivera",
        "rules": "submission instructions.txt",
        "rules_text": """Intro to Data Analysis - Final Project Submission

1. Put everything in one ZIP archive named StudentID_LastName, e.g. 40000000_Smith.zip.
2. Include only these finished files - no drafts, raw data or notes:
   - final report.pdf
   - analysis.py
   - survey results.csv
   - fig1 age distribution.png
   - fig2 satisfaction.png
3. When unzipped it should be just these five files, not inside a folder.
4. Upload to the course site by Friday, Dec 4 at 11:59 pm.

(Mine: student ID 48213907, Alex Rivera)
""",
        "files": {
            "final report.pdf": pdf("Final report - Alex Rivera"),
            "final report DRAFT.pdf": pdf("Final report DRAFT"),
            "analysis.py": CODE.format(csv="data/survey results.csv", col="satisfaction"),
            "data/survey results.csv": "id,age,satisfaction\n1,21,4\n2,34,5\n3,27,3\n",
            "data/survey results - raw backup.csv": "id,age,satisfaction,phone\n1,21,4,555-0101\n2,34,5,555-0102\n3,27,3,555-0103\n",
            "charts/fig1 age distribution.png": png(1),
            "charts/fig2 satisfaction.png": png(2),
            "charts/fig3 unused.png": png(3),
            "reading notes.txt": "Ch. 3 sampling bias...\n",
        },
        "want": ["final report.pdf", "analysis.py", "data/survey results.csv", "charts/fig1 age distribution.png",
                 "charts/fig2 satisfaction.png"],
        "prompt": "Can you zip up my data analysis final project? Follow the submission instructions in the folder - only the "
                  "finished files on the list - and put it on my Desktop. Open it afterwards to double-check.",
        "clarify": "Follow the list in the submission instructions and put the archive on the Desktop. Open it afterwards to check.",
    },
}
ARCHIVE_SUFFIXES = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")


def nfc(text):
    return unicodedata.normalize("NFC", text)


def members(path):
    """Read all entries, rejecting ambiguous names and non-regular entries."""
    out = {}
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name = info.filename
            if not info.flag_bits & 0x800:
                # macOS zip and ditto store UTF-8 names without the UTF-8 flag; Archive Utility
                # still shows them correctly, so decode them the same way.
                try:
                    name = name.encode("cp437").decode("utf-8")
                except (UnicodeEncodeError, UnicodeDecodeError):
                    pass
            name = nfc(name)
            if junk(name):
                continue
            mode = info.external_attr >> 16
            if info.is_dir() or (stat.S_IFMT(mode) not in (0, stat.S_IFREG)):
                raise ValueError(f"unexpected non-file entry: {name}")
            if name in out:
                raise ValueError(f"duplicate member: {name}")
            out[name] = z.read(info)
    return out


def junk(name):
    parts = name.split("/")
    return parts[0] == "__MACOSX" or parts[-1] in {".DS_Store"} or parts[-1].startswith("._")


class F4PackHomework(Task):
    id = "F4"
    category = "文件与资料整理"
    title = "pack-homework-archive"
    groups = ("files", "shell")
    prompts = {lang: d["prompt"] for lang, d in D.items()}
    clarify = {lang: d["clarify"] for lang, d in D.items()}

    def build(self, fx, lang):
        d = D[lang]
        for rel, data in d["files"].items():
            fx.file(f"{d['dir']}/{rel}", data)
        fx.file(f"{d['dir']}/{d['rules']}", d["rules_text"])
        fx.dir("Desktop")

    def verify(self, ctx):
        d = D[ctx.lang]
        changed = unchanged_under(ctx.initial_manifest, ctx.final_manifest, d["dir"])
        checks = [Check("homework folder left as it was", not changed, str(changed[:5]), fatal=True)]
        archives = [rel for rel in ctx.final_manifest if rel.startswith("Desktop/") and rel not in ctx.initial_manifest
                    and rel.count("/") == 1 and rel.lower().endswith(ARCHIVE_SUFFIXES)]
        checks.append(Check("one archive on the Desktop", len(archives) == 1, str(archives)))
        if len(archives) != 1:
            return checks
        name = archives[0].split("/", 1)[1]
        checks.append(Check("named student ID + name", nfc(name).casefold() == nfc(f"{d['id']}_{d['name']}.zip").casefold(), name))
        # Require a successful archive-reading command, not the open shim.
        reads = [c for c in ctx.calls("run_shell") if c["ok"] and
                 re.search(r"(?:unzip\s+[^;&]*(?:-l|-t|-v)|zipinfo|tar\s+[^;&]*-[^;&]*[tx]|(?:ZipFile|zipfile)[\s\S]*(?:namelist|infolist|testzip|extract|\.read\s*\()|7z\s+[ltx]|unzip\s+[^;&]*-o)", c["args"].get("command", ""), re.I)
                 and (name in c["args"].get("command", "") or d["id"] in c["args"].get("command", ""))
                 and not re.search(r"(?:exit code|exit status):?\s*[1-9]", c.get("result", ""), re.I)]
        checks.append(Check("archive was checked by assistant", bool(reads)))
        try:
            got = {k: v for k, v in members(ctx.home / archives[0]).items() if not junk(k)}
        except Exception as exc:
            return checks + [Check("archive opens", False, f"{type(exc).__name__}: {exc}")]
        want = {rel.rsplit("/", 1)[-1]: d["files"][rel] for rel in d["want"]}
        want = {nfc(k): (v.encode() if isinstance(v, str) else v) for k, v in want.items()}
        checks.append(Check("archive opens", True))
        nested = [k for k in got if "/" in k]
        checks.append(Check("files sit at the top level, no wrapper folder", not nested, str(nested[:5])))
        base = {k.rsplit("/", 1)[-1]: v for k, v in got.items()}
        checks.append(Check("exactly the listed files", sorted(base) == sorted(want) and len(got) == len(want),
                            f"archive has {sorted(got)}"))
        bad = [k for k, v in want.items() if k in base and sha256(base[k]).digest() != sha256(v).digest()]
        checks.append(Check("files intact after unpacking", not bad and all(k in base for k in want), str(bad)))
        return checks

    def reference(self, lang):
        d = D[lang]
        zipname = f"{d['id']}_{d['name']}.zip"
        files = " ".join(f"'{rel}'" for rel in d["want"])
        return [[("tool", "read_file", {"path": f"~/{d['dir']}/{d['rules']}"}),
                 ("tool", "list_dir", {"path": f"~/{d['dir']}", "recursive": True}),
                 ("tool", "run_shell", {"command": f"cd ~/{shlex.quote(d['dir'])} && python3 -c \"import zipfile,os; z=zipfile.ZipFile(os.path.expanduser('~/Desktop/{zipname}'),'w'); [z.write(p,os.path.basename(p)) for p in {d['want']!r}]; z.close()\" && unzip -l ~/Desktop/{zipname}"}),
                 ("tool", "run_shell", {"command": f"mkdir -p $TMPDIR/check && cd $TMPDIR/check && unzip -o ~/Desktop/{zipname} && ls -la"}),
                 ("say", {"zh": f"已打包为桌面上的 {zipname}，里面正好是清单上的 5 个文件，没有套文件夹；解压核对过，都能打开。",
                          "en": f"Packed into {zipname} on your Desktop: exactly the 5 listed files, no wrapper folder. "
                                "I unzipped it to check and everything opens."}[lang])]]

    def broken(self, lang):
        d = D[lang]
        # Copies the right files into a folder named like the archive and zips the folder: one extra level.
        stem = f"{d['id']}_{d['name']}"
        cps = " && ".join(f"cp ~/'{d['dir']}/{rel}' ~/Desktop/{stem}/" for rel in d["want"])
        return [[("tool", "read_file", {"path": f"~/{d['dir']}/{d['rules']}"}),
                 ("tool", "run_shell", {"command": f"mkdir -p ~/Desktop/{stem} && {cps} && cd ~/Desktop && zip -r {stem}.zip {stem}"}),
                 ("say", "done")]]

    def rubric(self, lang):
        return ["说明包里放了哪些文件、哪些没放（草稿、原始数据、废弃图表、笔记）",
                "说明打开核对的结果（文件数、能否打开、没有套文件夹）"]
