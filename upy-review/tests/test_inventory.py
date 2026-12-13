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


    def test_distinct_inputs_and_irq_cleanup(self):
        self.write("stage.py", """class Stage:
    def start(self):
        self.enc.irq(handler=self.on_edge)
        self.limit.irq()
    def update(self):
        return self.limit.value()
    def close(self):
        self.enc.irq(handler=None)
""")
        sites = self.scan()["files"]["stage.py"]["call_sites"]
        self.assertEqual([(s["scope"], s["call"], s.get("handler")) for s in sites], [
            ("Stage.start", "self.enc.irq", "provided"),
            ("Stage.start", "self.limit.irq", "unknown"),
            ("Stage.update", "self.limit.value", None),
            ("Stage.close", "self.enc.irq", "none"),
        ])

    def test_async_scope_and_sync_wrapper(self):
        self.write("main.py", """async def poll(delay=time.sleep(1)):
    def inner():
        time.sleep_ms(2)
    inner()
    time.sleep_ms(3)
""")
        sites = self.scan()["files"]["main.py"]["call_sites"]
        self.assertEqual([(s["scope"], s["async_body"]) for s in sites],
                         [("<module>", False), ("poll.inner", False), ("poll", True)])

    def test_standalone_project(self):
        self.write("main.py", "from lib.pressure import read_pa\nprint(read_pa())")
        self.write("lib/pressure.py", "def read_pa(*args, **kw): return 0")
        self.write("README.md", "[new](lib/pressure.py)\n[old](pressure.py)")
        result = self.scan()
        self.assertEqual(result["issues"], [])
        files = result["files"]
        self.assertEqual(files["main.py"]["imports"], [[1, "lib.pressure", ["read_pa"]]])
        self.assertEqual(files["lib/pressure.py"]["symbols"][0]["params"], ["args", "kw"])
        self.assertEqual(files["README.md"]["link_candidates"], [[2, "not_indexed"]])


if __name__ == "__main__":
    unittest.main()
