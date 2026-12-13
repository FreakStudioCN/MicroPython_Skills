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


class CallSites(ast.NodeVisitor):
    """Record lexical context, without executing code or evaluating arguments."""

    def __init__(self):
        self.scope = []
        self.sites = []

    def visit_FunctionDef(self, node):
        # Defaults and decorators are evaluated outside the function body.
        for expr in node.decorator_list + node.args.defaults + node.args.kw_defaults:
            if expr is not None:
                self.visit(expr)
        self.scope.append(node)
        for statement in node.body:
            self.visit(statement)
        self.scope.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        self.scope.append(node)
        self.generic_visit(node)
        self.scope.pop()

    def visit_Lambda(self, node):
        self.scope.append(node)
        self.generic_visit(node)
        self.scope.pop()

    def visit_Call(self, node):
        name = getattr(node.func, "attr", getattr(node.func, "id", None))
        if name in EVENTS:
            receiver = node.func
            while isinstance(receiver, ast.Attribute):
                receiver = receiver.value
            site = dict(line=node.lineno,
                        call=ast.unparse(node.func) if isinstance(receiver, ast.Name) else name,
                        scope=".".join(getattr(n, "name", "<lambda>") for n in self.scope)
                              or "<module>",
                        async_body=isinstance(next(reversed(self.scope), None),
                                              ast.AsyncFunctionDef))
            if name == "irq":
                handler = next((kw.value for kw in node.keywords if kw.arg == "handler"),
                               node.args[0] if node.args else None)
                if handler is None:
                    site["handler"] = "unknown"
                elif isinstance(handler, ast.Constant) and handler.value is None:
                    site["handler"] = "none"
                else:
                    site["handler"] = "provided"
            self.sites.append(site)
        self.generic_visit(node)


def python_index(source):
    tree = ast.parse(source)
    symbols, imports = [], []
    visitor = CallSites()
    visitor.visit(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend([node.lineno, item.name] for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append([node.lineno, "." * node.level + (node.module or ""),
                            [item.name for item in node.names]])
        elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            item = dict(line=node.lineno, end=node.end_lineno, name=node.name,
                        kind=type(node).__name__, doc=bool(ast.get_docstring(node)))
            if isinstance(node, ast.ClassDef):
                item["methods"] = [n.name for n in node.body if isinstance(
                    n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            else:
                args = node.args
                params = (args.posonlyargs + args.args + ([args.vararg] if args.vararg else [])
                          + args.kwonlyargs + ([args.kwarg] if args.kwarg else []))
                item["params"] = [a.arg for a in params]
                item["untyped"] = [a.arg for a in params
                                   if a.annotation is None and a.arg not in ("self", "cls")]
                item["return_annotation"] = node.returns is not None
                item["variadic"] = bool(args.vararg or args.kwarg)
            symbols.append(item)
    return dict(imports=sorted(imports), symbols=sorted(symbols, key=lambda x: x["line"]),
                calls=sorted([s["line"], s["call"]] for s in visitor.sites),
                call_sites=sorted(visitor.sites, key=lambda s: s["line"]))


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
                                      or name in {"package.json", "pyproject.toml",
                                                  "requirements.txt"}):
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
