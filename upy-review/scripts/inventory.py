"""Read-only review evidence. Run with host Python 3.9+ and -I -B."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import unquote, urlsplit

SKIP = {".git", ".venv", "venv", "__pycache__", "node_modules", ".tox"}
EVENTS = {"irq", "value", "schedule", "wait_done", "write_pulses",
          "sleep", "sleep_ms", "sleep_us", "deinit", "close",
          "disable_irq", "enable_irq", "create_task", "ticks_diff"}
LIMIT = 2 * 1024 * 1024


def linked(path):
    attrs = getattr(path.lstat(), "st_file_attributes", 0)
    return path.is_symlink() or bool(attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def python_index(source):
    tree = ast.parse(source)
    symbols, imports, calls = [], [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend([node.lineno, item.name] for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append([node.lineno, "." * node.level + (node.module or ""),
                            [item.name for item in node.names]])
        elif isinstance(node, ast.Call):
            name = ast.unparse(node.func)
            if name.split(".")[-1] in EVENTS:
                # Never include arguments or string literals in the evidence.
                receiver = node.func
                while isinstance(receiver, ast.Attribute):
                    receiver = receiver.value
                calls.append([node.lineno, name if isinstance(receiver, ast.Name)
                              else name.split(".")[-1]])
        elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            item = dict(line=node.lineno, end=node.end_lineno, name=node.name,
                        kind=type(node).__name__, doc=bool(ast.get_docstring(node)))
            if isinstance(node, ast.ClassDef):
                item["methods"] = [n.name for n in node.body if isinstance(
                    n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            else:
                args = node.args
                params = args.posonlyargs + args.args + args.kwonlyargs
                item["params"] = [a.arg for a in params]
                item["untyped"] = [a.arg for a in params
                                   if a.annotation is None and a.arg not in ("self", "cls")]
                item["return_annotation"] = node.returns is not None
                item["variadic"] = bool(args.vararg or args.kwarg)
            symbols.append(item)
    return dict(imports=sorted(imports), symbols=sorted(symbols, key=lambda x: x["line"]),
                calls=sorted(calls))


def markdown_index(source, path, root, paths, folded):
    headings, links, examples = [], [], []
    fence = None
    for num, line in enumerate(source.splitlines(), 1):
        mark = re.match(r"^\s{0,3}(\x60{3,}|~{3,})(.*)", line)
        if fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = None
            continue
        if mark:
            fence = mark[1]
            if mark[2].strip().lower() in ("py", "python", "micropython"):
                examples.append(num)
            continue
        if re.match(r"^#{1,6}\s", line):
            headings.append(num)
        for raw in re.findall(r"\]\(([^()\s]+)\)", line):
            try:
                url = urlsplit(raw)
            except ValueError:
                continue
            if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
                continue
            dest = Path(os.path.normpath(path.parent / unquote(url.path)))
            if not dest.is_relative_to(root):
                links.append([num, "outside_scope"])
                continue
            rel = dest.relative_to(root).as_posix()
            if rel not in paths:
                links.append([num, "case_or_absent" if rel.casefold() in folded
                              else "not_indexed"])
    return dict(headings=headings, python_fences=examples, link_candidates=links)


def inventory(target):
    target = Path(os.path.abspath(target))
    if linked(target):
        raise ValueError("Choose a regular file or directory, not a link")
    single = target.is_file()
    root = target.parent if single else target
    result = dict(files={}, skipped=[], issues=[], scope="file" if single else "directory")
    paths = {"."}
    selected = []

    def issue(error):
        result["issues"].append([os.path.relpath(error.filename or root, root),
                                 type(error).__name__])

    for base, dirs, files in os.walk(root, onerror=issue) if not single else [
            (root, [], [target.name])]:
        for name in sorted(dirs + files):
            path = Path(base) / name
            rel = path.relative_to(root).as_posix()
            try:
                if name in SKIP or linked(path):
                    result["skipped"].append(rel)
                    if name in dirs:
                        dirs.remove(name)
                    continue
                paths.add(rel)
                if name in files and (single or path.suffix.lower() in {".py", ".mpy"}
                                      or name.lower().startswith(("readme", "license"))
                                      or name in {"package.json", "project-manifest.json",
                                                  "manifest.json", "pyproject.toml"}):
                    selected.append(path)
            except OSError as error:
                if name in dirs:
                    dirs.remove(name)
                issue(error)
    folded = {p.casefold() for p in paths}
    for path in sorted(selected):
        rel = path.relative_to(root).as_posix()
        result["files"][rel] = {"kind": "path_only"}
        try:
            if not path.is_file() or path.stat().st_size > LIMIT:
                result["skipped"].append(rel)
                continue
            if path.suffix.lower() not in {".py", ".md"}:
                continue
            source = path.read_text(encoding="utf-8-sig")
            if path.suffix.lower() == ".py":
                result["files"][rel] = python_index(source)
            else:
                result["files"][rel] = markdown_index(source, path, root, paths, folded)
        except (SyntaxError, UnicodeError, RecursionError, ValueError, OSError) as exc:
            result["issues"].append([rel, type(exc).__name__, getattr(exc, "lineno", None)])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    try:
        report = inventory(parser.parse_args().target)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=True, indent=2))
    sys.exit(1 if report["issues"] else 0)
