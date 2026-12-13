"""Export the numbered review criteria; project code is never executed."""
import argparse
import json
from pathlib import Path
import re
import sys

REF = Path(__file__).resolve().parents[1] / "references"
GROUPS = {
    "AR": ("architecture", 48), "CQ": ("code-quality", 50),
    "API": ("api", 15), "HW": ("hardware", 36), "IRQ": ("hardware", 7),
    "RT": ("realtime", 12), "AS": ("concurrency", 40), "NET": ("modules", 14),
    "LIB": ("modules", 20), "PORT": ("modules", 8), "PF": ("performance", 35),
    "MM": ("memory", 40), "QA": ("testing", 30), "PK": ("examples-packaging", 45),
}
RULE = re.compile(r"^(?:- |\| |\d+\. )(?:\*\*)?([A-Z]{2,4})(\d\d)\b(.*)")


def checklist():
    results = {}
    for file in dict.fromkeys(name for name, _ in GROUPS.values()):
        path = REF / (file + ".md")
        section = ""
        for line_no, line in enumerate(path.read_text("utf8").splitlines(), 1):
            if line.startswith("## "):
                section = line[3:]
            m = RULE.match(line)
            if not m:
                continue
            group, number, body = m.groups()
            rule = group + number
            if rule in results or group not in GROUPS or file != GROUPS[group][0]:
                raise ValueError("Unexpected or duplicate rule " + rule)
            body = body.replace("**", "").strip(" |")
            body = re.sub(r"\s+\|\s+", "。", body)
            results[rule] = dict(id=rule, section=section, check=body,
                                 reference="references/" + path.name, line=line_no)
    expected = [f"{group}{i:02d}" for group, (_, n) in GROUPS.items()
                for i in range(1, n+1)]
    if set(expected) != set(results):
        raise ValueError("Incorrect IDs: " + str(sorted(set(expected) ^ set(results))))
    return [results[k] for k in expected]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("groups", nargs="*", help="IDs or prefixes, e.g. HW IRQ RT09")
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    rows = checklist()
    filters = {x.upper() for x in args.groups}
    unknown = filters - set(GROUPS) - {r["id"] for r in rows}
    if unknown:
        cli.error("Unknown rules: " + ", ".join(sorted(unknown)))
    rows = [r for r in rows if not filters or r["id"] in filters or r["id"][:-2] in filters]
    if args.json:
        print(json.dumps(rows, ensure_ascii=True, indent=2))
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        previous = None
        print("# MicroPython 工程审阅清单\n\n共 %d 项。未核对的项目不得标记为通过。" % len(rows))
        for r in rows:
            heading = (r["id"][:-2], r["section"])
            if heading != previous:
                print("\n## %s · %s\n" % heading)
                previous = heading
            print("- [ ] **{id}** {check}".format(**r))


if __name__ == "__main__":
    main()
