"""Exercise the standalone CLI with isolated, inert inputs."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.script = self.root / "inventory.py"
        shutil.copyfile(Path(__file__).resolve().parents[1] / "scripts" / "inventory.py",
                        self.script)
        self.project = self.root / "工程 test"
        self.project.mkdir()

    def write(self, name, source):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf8")
        return path

    def scan(self, path=None, code=0):
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
        run = subprocess.run([sys.executable, "-I", "-B", str(self.script),
                              str(path or self.project)], cwd=self.root, capture_output=True)
        self.assertEqual(run.returncode, code, run.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in self.project.rglob("*")
                                  if p.is_file()})
        return json.loads(run.stdout)

    def test_motion(self):
        self.write("firmware/main.py", "from machine import Pin\n"
                   "encoder.irq(handler=count)\nif limit.value():\n    stop()\n")
        info = self.scan()["files"]["firmware/main.py"]
        self.assertEqual(info["calls"], [[2, "encoder.irq"], [3, "limit.value"]])
        self.assertEqual(info["imports"], [[1, "machine", ["Pin"]]])

    def test_no_execution_or_literal_dump(self):
        self.write("main.py", "raise RuntimeError('PRIVATE_TOKEN')\n"
                   "class Client:\n    async def connect(self, timeout: int, *, mode):\n"
                   "        pass\n")
        result = self.scan()
        self.assertNotIn("PRIVATE_TOKEN", str(result))
        cls, method = result["files"]["main.py"]["symbols"]
        self.assertEqual(cls["methods"], ["connect"])
        self.assertEqual(method["kind"], "AsyncFunctionDef")
        self.assertEqual(method["untyped"], ["mode"])

    def test_docs(self):
        self.write("code/abc.py", "pass")
        self.write("README.zh.md", "[ok](code/abc.py#start)\n[old](code/ABC.py)\n"
                   "[absent](missing.md)\n[cloud](https://example.org)\n"
                   "~~~python\n[ignore](bad.py)\n~~~\n")
        info = self.scan()["files"]["README.zh.md"]
        self.assertEqual(info["link_candidates"], [[2, "case_or_absent"], [3, "not_indexed"]])
        self.assertEqual(info["python_fences"], [5])

    def test_incomplete(self):
        self.write("bad.py", "def invalid(")
        self.write("good.py", "def convert(x): return x")
        self.write(".venv/ignored.py", "def invalid(")
        result = self.scan(code=1)
        self.assertEqual(result["issues"][0][:2], ["bad.py", "SyntaxError"])
        self.assertIn("good.py", result["files"])
        self.assertIn(".venv", result["skipped"])

    def test_file_only(self):
        self.write("bad.py", "def invalid(")
        result = self.scan(self.write("lib/x.py", "import time"))
        self.assertEqual(list(result["files"]), ["x.py"])
        self.assertEqual(result["scope"], "file")

    def test_outside(self):
        self.write("README.md", "[private](../inventory.py)")
        self.assertEqual(self.scan()["files"]["README.md"]["link_candidates"],
                         [[1, "outside_scope"]])


if __name__ == "__main__":
    unittest.main()
