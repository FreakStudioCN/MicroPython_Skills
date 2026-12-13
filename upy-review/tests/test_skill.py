"""Validate the standalone review bundle without any sibling directories."""
from pathlib import Path
import json
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "references"


def read(path):
    return path.read_text(encoding="utf-8-sig")


class ReviewBundle(unittest.TestCase):
    def test_numbered_rules(self):
        def export(*groups):
            return json.loads(subprocess.check_output(
                [sys.executable, "-I", "-B", str(ROOT / "scripts/checklist.py"),
                 "--json", *groups]))

        rows = export()
        self.assertEqual(len(rows), 400)
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertEqual(len({r["id"][:-2] for r in rows}), 14)
        lines = {p.name: read(p).splitlines() for p in REF.glob("*.md")}
        for row in rows:
            self.assertTrue(row["section"] and row["check"])
            self.assertIn(row["id"], lines[Path(row["reference"]).name][row["line"] - 1])
        self.assertEqual([r["id"] for r in export("rt09", "IRQ")],
                         ["IRQ%02d" % n for n in range(1, 8)] + ["RT09"])

    def test_codex_metadata(self):
        front = read(ROOT / "SKILL.md").split("---", 2)[1]
        self.assertIn("\nname: upy-review\n", front)
        desc = json.loads(re.search(r"^description: (.*)$", front, re.M)[1])
        self.assertIn("MicroPython", desc)
        self.assertEqual(json.loads(read(ROOT / ".skillfish.json"))["name"], "upy-review")
        ui = read(ROOT / "agents/openai.yaml")
        self.assertRegex(ui, r'(?m)^  default_prompt: ".*\$upy-review.*"$')
        self.assertIn("allow_implicit_invocation: true", ui)

    def test_internal_links_and_routing(self):
        skill = read(ROOT / "SKILL.md")
        for p in REF.glob("*.md"):
            self.assertIn("(references/" + p.name + ")", skill, p)
        for doc in ROOT.rglob("*.md"):
            for link in re.findall(r"\]\(([^)]+)\)", read(doc)):
                if link.startswith("https://"):
                    continue
                dest = (doc.parent / link.split("#")[0]).resolve()
                self.assertTrue(dest.is_relative_to(ROOT) and dest.is_file(), (doc, link))

    def test_review_paths(self):
        for file, terms in {
            "product": ["故障", "重启", "输入", "输出"],
            "library": ["7 位", "短读", "deinit", "urls"],
            "verification": ["ticks_diff", "GC", "取消", "主机"],
            "project": ["六个顶层分区", "从文档到实现", "从实现到文档"],
            "realtime": ["最短有效时间", "硬件锁存", "最大采样间隔"],
            "cases": ["40 ms", "接受轮询", "共用注入总线"],
            "workflow": ["P0", "P1", "P2", "待验证"],
        }.items():
            for term in terms:
                self.assertIn(term, read(REF / (file + ".md")), (file, term))


if __name__ == "__main__":
    unittest.main()
