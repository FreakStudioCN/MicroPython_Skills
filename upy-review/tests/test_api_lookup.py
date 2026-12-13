"""Offline tests of version pinning, signatures and no-fallback behavior."""
import importlib.util
from pathlib import Path
import unittest
import zlib

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "api_lookup.py"
spec = importlib.util.spec_from_file_location("review_api", SCRIPT)
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


def sample(version):
    return (b"# Sphinx inventory version 2\n# Project: MicroPython\n# Version: "
            + version.encode() + b"\n# zlib\n" + zlib.compress(
                b"machine.Pin py:class 1 library/machine.Pin.html#$ -\n"
                b"machine.Pin.irq py:method 1 library/machine.Pin.html#$ -\n"
                b"machine.UART py:class 1 library/machine.UART.html#$ -\n"))


class APIEvidence(unittest.TestCase):
    def test_snapshot_is_offline(self):
        rows = list(api.lookup(["machine.Pin", "machine.Pin.irq", "time.ticks_diff"],
                               members=True, fetch=lambda *_: self.fail("network")))
        self.assertIn("machine.Pin.irq", rows[0]["members"])
        self.assertIn("handler", rows[1]["signature"])
        self.assertTrue(all(x["development"] and x["status"] == "snapshot" for x in rows))
        for name, (kind, path, sig) in api.snapshot().items():
            self.assertRegex(name, api.SYMBOL)
            self.assertRegex(path, r"^[\w./-]+\.html#[\w.-]+$")
            self.assertNotIn("..", path)
            if kind != "module":
                self.assertTrue(sig, name)

    def test_exact_version_and_dedup(self):
        calls = []

        def fetch(version, path):
            calls.append((version, path))
            if path == "objects.inv":
                return sample(version)
            return (b'<dt id="machine.Pin">class Pin()</dt><dd>Constructor</dd>'
                    b'<dt id="machine.Pin.irq"><span>Pin.irq</span>(handler=None)</dt>'
                    b'<dd><p>callback</p></dd><p>outside</p>')

        rows = list(api.lookup(["machine.Pin", "machine.Pin.irq", "machine.Pin.irq"],
                               "1.26.0", fetch=fetch, details=True))
        self.assertEqual(calls, [("v1.26.0", "objects.inv"),
                                 ("v1.26.0", "library/machine.Pin.html")])
        self.assertEqual(rows[1]["signature"], "Pin.irq(handler=None)")
        self.assertEqual(rows[1]["excerpt"], "callback")
        self.assertIn("/v1.26.0/", rows[0]["url"])
        self.assertFalse(rows[0]["development"])

    def test_unknown_is_not_unsupported(self):
        rows = list(api.lookup(["Pin", "machine.Pin"], "latest",
                               fetch=lambda ver, path: sample(ver) if path == "objects.inv" else b""))
        self.assertEqual(rows[0]["status"], "not_indexed")
        self.assertIn("machine.Pin", rows[0]["candidates"])
        self.assertEqual(rows[1]["status"], "anchor_missing")

    def test_failure_preserves_other_results(self):
        def fetch(version, path):
            if path == "objects.inv":
                return sample(version)
            if "UART" in path:
                raise TimeoutError()
            return b'<dt id="machine.Pin">Pin()</dt>'

        rows = list(api.lookup(["machine.UART", "machine.Pin"], "latest", fetch=fetch))
        self.assertEqual([r["status"] for r in rows], ["page_unavailable", "anchor_found"])

    def test_wrong_release_does_not_fall_back(self):
        with self.assertRaises(ValueError):
            list(api.lookup(["machine.Pin"], "v1.25.0", fetch=lambda *_: sample("latest")))
        with self.assertRaises(ValueError):
            list(api.lookup(["machine.Pin"], details=True))
        with self.assertRaises(ValueError):
            api.inventory(sample("latest")[:-6], "latest")

    def test_input_validation(self):
        for version, path in [("../v1", "objects.inv"), ("latest", "../page.html"),
                              ("latest", "//example.com/file.html"), ("v1.25.0", "x?token=foo")]:
            with self.assertRaises(ValueError):
                api.download(version, path)
        with self.assertRaises(ValueError):
            list(api.lookup(["http://example.com"], "latest",
                            fetch=lambda *_: self.fail("network")))


if __name__ == "__main__":
    unittest.main()
