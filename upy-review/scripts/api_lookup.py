"""Look up public MicroPython identifiers. No project import or upload."""
import argparse
import json
import re
import sys
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

BASE = "https://docs.micropython.org/en/"
DATA = Path(__file__).resolve().parents[1] / "data" / "api.tsv"
SYMBOL = re.compile(r"[A-Za-z_]\w*(?:\.\w+)*", re.ASCII)
LIMIT = 4 * 1024 * 1024


def version_id(value):
    if value == "latest":
        return value
    if not re.fullmatch(r"v?\d+\.\d+(?:\.\d+)?", value):
        raise ValueError("Use latest or an exact official release such as v1.26.0")
    return "v" + value.lstrip("v")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Unexpected redirect; check the exact version")


def download(version, path):
    version = version_id(version)
    if not re.fullmatch(r"(?:objects\.inv|[\w./-]+\.html)", path, re.ASCII) or (
            path.startswith("/") or ".." in path or "//" in path):
        raise ValueError("Invalid documentation path")
    with build_opener(NoRedirect()).open(BASE + version + "/" + path, timeout=12) as r:
        data = r.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Document size limit exceeded")
    return data


def inventory(data, version):
    header = data.split(b"\n", 4)
    if (len(header) != 5 or header[0] != b"# Sphinx inventory version 2"
            or header[1].strip() != b"# Project: MicroPython"
            or header[2].split(b":", 1)[-1].strip().decode().lstrip("v") != version.lstrip("v")):
        raise ValueError("Unexpected inventory or release")
    inflater = zlib.decompressobj()
    text = inflater.decompress(header[-1], LIMIT)
    if not inflater.eof:
        raise ValueError("Incomplete or oversized inventory")
    result = {}
    for line in text.decode("utf8").splitlines():
        m = re.fullmatch(r"(\S+) py:(\w+) -?\d+ ([\w./-]+\.html#[\w.$-]+) .*", line)
        if m and SYMBOL.fullmatch(m[1]) and not m[3].startswith("/") and ".." not in m[3]:
            result[m[1]] = (m[2], m[3].replace("$", m[1]), "")
    if not result:
        raise ValueError("No public Python objects in inventory")
    return result


class Signatures(HTMLParser):
    """Read Sphinx definition headers and IDs, not arbitrary page instructions."""
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.signatures = {}
        self.key = None
        self.parts = []
        self.notes = {}
        self.definition = None
        self.dd_stack = []

    def handle_starttag(self, tag, attrs):
        anchor = dict(attrs).get("id")
        if anchor:
            self.ids.add(anchor)
        if tag == "dt":
            self.key = anchor
            self.parts = []
            self.definition = None
        if tag == "dd":
            self.dd_stack.append(self.definition)
            self.definition = None
        if tag in ("p", "li", "br") and self.dd_stack and self.dd_stack[-1]:
            self.notes.setdefault(self.dd_stack[-1], []).append(" ")

    def handle_data(self, data):
        if self.key:
            self.parts.append(data)
        elif self.dd_stack and self.dd_stack[-1]:
            self.notes.setdefault(self.dd_stack[-1], []).append(data)

    def handle_endtag(self, tag):
        if tag == "dt" and self.key:
            sig = "".join(self.parts).replace("\uf0c1", "").replace("¶", "")
            self.signatures[self.key] = " ".join(sig.split())
            self.definition = self.key
            self.key = None
        if tag == "dd" and self.dd_stack:
            self.dd_stack.pop()


def snapshot():
    rows = DATA.read_text(encoding="utf8").splitlines()
    return {row[0]: (row[1], row[2], row[3] if len(row) == 4 else "")
            for row in (s.split("\t", 3) for s in rows)}


def lookup(queries, version=None, members=False, fetch=download, details=False):
    online = version is not None
    release = version_id(version or "latest")
    if not all(SYMBOL.fullmatch(q) for q in queries):
        raise ValueError("Expected dotted Python names")
    if details and not online:
        raise ValueError("Use --details with --version to read the official page")
    records = inventory(fetch(release, "objects.inv"), release) if online else snapshot()
    pages = {}
    for name in dict.fromkeys(queries):
        item = {"name": name, "source": "live" if online else "offline",
                "version": release, "development": release == "latest"}
        if name not in records:
            item.update(status="not_indexed",
                        candidates=[x for x in records if x.endswith("." + name)][:12])
        else:
            kind, location, signature = records[name]
            path, _, anchor = location.partition("#")
            item.update(kind=kind, url=BASE + release + "/" + location,
                        status="snapshot")
            if online:
                if path not in pages:
                    try:
                        parser = Signatures()
                        parser.feed(fetch(release, path).decode("utf8"))
                        parser.close()
                        pages[path] = parser
                    except (OSError, ValueError) as exc:
                        pages[path] = type(exc).__name__
                page = pages[path]
                if isinstance(page, str):
                    item.update(status="page_unavailable", error=page)
                elif anchor not in page.ids:
                    item["status"] = "anchor_missing"
                else:
                    signature = page.signatures.get(anchor, "")
                    item["status"] = "anchor_found"
                    if details:
                        notes = " ".join("".join(page.notes.get(anchor, [])).split())
                        item["excerpt"] = notes[:3000]
                        item["truncated"] = len(notes) > 3000
            if signature:
                item["signature"] = signature
        if members:
            item["members"] = sorted(n for n in records if n.startswith(name + ".")
                                     and n.count(".") == name.count(".") + 1)
        yield item


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("symbols", nargs="+", help="machine.Pin machine.Pin.irq time.ticks_diff")
    cli.add_argument("--version", help="Live official inventory and HTML, e.g. v1.26.0 or latest")
    cli.add_argument("--members", action="store_true", help="List direct inventory children")
    cli.add_argument("--details", action="store_true", help="Read live definition notes, up to 3000 characters")
    args = cli.parse_args()
    try:
        rows = list(lookup(args.symbols, args.version, args.members, details=args.details))
    except (OSError, ValueError, zlib.error) as exc:
        print(json.dumps({"status": "unavailable", "error": str(exc),
                          "hint": "Check the release or use offline mode without --version"}))
        return 2
    print(json.dumps(rows, ensure_ascii=True, indent=2))
    return int(any(r["status"] not in ("anchor_found", "snapshot") for r in rows))


if __name__ == "__main__":
    sys.exit(main())
