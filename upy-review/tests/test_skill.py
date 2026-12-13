"""Run from an installed skill, or in the source repo for coverage checks."""
from pathlib import Path
import json
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "references"
TOPICS = ("product", "library", "verification", "platforms")


def read(path):
    return path.read_text(encoding="utf-8-sig")


class ReviewBundle(unittest.TestCase):
    def test_codex_and_plugin(self):
        front = read(ROOT / "SKILL.md").split("---", 2)[1]
        self.assertIn("\nname: upy-review\n", front)
        desc = json.loads(re.search(r"^description: (.*)$", front, re.M)[1])
        plugin = json.loads(read(ROOT / ".codex-plugin/plugin.json"))
        self.assertEqual(plugin["name"], "upy-review")
        self.assertEqual(plugin["description"], desc)
        self.assertEqual(plugin["interface"]["longDescription"], desc)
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

    def test_rule_attribution(self):
        labels = []
        for name in TOPICS:
            text = read(REF / (name + ".md"))
            entries = re.findall(r"\*\*([a-z][a-z-]+)\*\*(.+)", text)
            self.assertTrue(entries, name)
            for label, content in entries:
                self.assertGreater(len(content.strip()), 25, label)
                labels.append(label)
        self.assertEqual(len(labels), len(set(labels)))
        self.assertGreaterEqual(len(labels), 57)
        # Personal installations may contain unrelated or deprecated skills.
        if (ROOT.parent / "upy_driver_dev_spec_summary.md").is_file() and (
                ROOT.parent / "upy-project-gen-toolchain-spec").is_dir():
            siblings = {p.parent.name for p in ROOT.parent.glob("*/SKILL.md")
                        if p.parent != ROOT}
            self.assertSetEqual(set(labels), siblings)

    def test_domain_regressions(self):
        for file, terms in {
            "product": ["DEFAULT_BOARD", "mock_only", "pinout", "任务"],
            "library": ["7 位", "deinit", "urls", "双语", "3 秒"],
            "verification": ["no_async_variant", "GC", "重试", "resume"],
            "platforms": ["MANIFEST.JSON", "SHA-256", "WebP", "MaixPy"],
            "project": ["六个顶层分区", "从文档到实现", "从实现到文档"],
            "realtime": ["最短有效时间", "硬件锁存", "最大采样间隔"],
            "cases": ["40 ms", "接受轮询", "共用注入总线"],
        }.items():
            for term in terms:
                self.assertIn(term, read(REF / (file + ".md")), (file, term))


if __name__ == "__main__":
    unittest.main()
