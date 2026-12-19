"""Command line interface: `stela resolve | facts | sync | install | update | lock | check | eval | diff | validate`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import StelaError, load_stela, short_name
from .diff import guidance_diff
from .facts import target_facts
from .render import install, sync
from .resolve import label, load_workspace, lock_changes, render_lock, resolve
from .run import changed_files, run_checks, run_evals


def _root(args) -> Path:
    return Path(args.root).resolve()


def cmd_facts(args) -> int:
    ws = load_workspace(_root(args))
    f = target_facts(ws.root, ws.deps, args.path, args.task)
    data = {"root": str(ws.root), "path": f.path, "langs": sorted(f.langs), "task": f.task,
            "imports": sorted(f.imports),
            "deps": {p: {"version": d.version or None, "origin": d.origin} for p, d in sorted(ws.deps.items())},
            "warnings": ws.warnings}
    print(json.dumps(data, indent=2))
    return 0


def cmd_resolve(args) -> int:
    ws = load_workspace(_root(args))
    facts = target_facts(ws.root, ws.deps, args.path, args.task)
    res = resolve(ws, facts)
    active, excluded = res.by_status("active"), res.by_status("excluded")
    if args.json:
        print(json.dumps({
            "target": {"path": facts.path, "langs": sorted(facts.langs), "task": facts.task,
                       "imports": sorted(facts.imports)},
            "active": [{"ref": d.ins.ref, "kind": d.ins.kind, "load": d.ins.load, "source": d.ins.stela.source,
                        "reason": d.reason} for d in active],
            "excluded": [{"ref": d.ins.ref, "reason": d.reason} for d in excluded],
            "errors": res.errors, "warnings": res.warnings}, indent=2))
        return 1 if res.errors else 0
    imports = ", ".join(label(p, ws.deps[p]) for p in sorted(facts.imports)) or "none"
    print(f"target   {facts.path or '(none)'}  [{', '.join(sorted(facts.langs)) or '-'}]  task: {facts.task or '-'}")
    print(f"imports  {imports}")
    print(f"\nactive ({len(active)}), general → specific")
    width = max((len(d.ins.ref) for d in active + excluded), default=0)
    for d in active:
        mode = "check" if d.ins.kind == "check" else d.ins.load
        print(f"  ● {d.ins.ref:<{width}}  {d.ins.stela.source:<10} {mode:<9}  {d.reason}")
    if excluded:
        print(f"\nexcluded ({len(excluded)})")
        for d in excluded:
            print(f"  ○ {d.ins.ref:<{width}}  {d.reason}")
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    for e in res.errors:
        print(f"error: {e}", file=sys.stderr)
    return 1 if res.errors else 0


def cmd_sync(args) -> int:
    ws = load_workspace(_root(args), update=getattr(args, "update", False))
    try:
        written = sync(ws, args.target or None, frozen=getattr(args, "frozen", False))
    finally:
        for w in ws.warnings:
            print(f"warning: {w}", file=sys.stderr)
    if not args.quiet:
        for path in written:
            print(f"wrote {path}")
    return 0


def cmd_install(args) -> int:
    ws = load_workspace(_root(args))
    for w in ws.warnings:
        print(f"warning: {w}", file=sys.stderr)
    problems = install(ws)
    if problems:
        print("stela.lock does not match this workspace; .stela/ holds what was found, and no committed "
              "file was changed:", file=sys.stderr)
        for line in problems:
            print(f"  {line}", file=sys.stderr)
        print("Install dependencies first, or run `stela sync` to update stela.lock and the agent files.",
              file=sys.stderr)
        return 1
    if not args.quiet:
        n = sum(1 for s in ws.stelas if s.source != "workspace")
        print(f"{'checked' if ws.vendor else 'installed'} {n} {'stela' if n == 1 else 'stelas'} "
              "in .stela/ from stela.lock")
    return 0


def cmd_lock(args) -> int:
    ws = load_workspace(_root(args))
    text = render_lock(ws)
    lock = ws.root / "stela.lock"
    if args.check:
        old = lock.read_text(encoding="utf-8") if lock.is_file() else None
        if old != text:
            print("stela.lock is out of date; run `stela sync`", file=sys.stderr)
            for line in lock_changes(old, text, ws.deps):
                print(f"  {line}", file=sys.stderr)
            return 1
        print("stela.lock is up to date")
        return 0
    lock.write_text(text, encoding="utf-8")
    print("wrote stela.lock")
    return 0


def _hook_files(root: Path) -> list[str]:
    """Files named in a coding agent's hook payload on stdin (Claude Code: tool_input.file_path)."""
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return []
    tool_input = payload.get("tool_input") or {}
    names = [tool_input.get(k) for k in ("file_path", "path", "notebook_path")]
    files = []
    for name in filter(None, names):
        p = Path(name) if Path(name).is_absolute() else root / name
        if p.is_file() and p.resolve().is_relative_to(root):
            files.append(str(p))
    return files


def cmd_check(args) -> int:
    ws = load_workspace(_root(args))
    if args.hook:
        files = _hook_files(ws.root)
        results = run_checks(ws, files) if files else []
        failed = [r for r in results if r.status == "failed"]
        for r in failed:
            print(f"stela check failed: {r.ins.title} ({r.ins.ref})", file=sys.stderr)
            for f in r.findings:
                print(f"  {f}", file=sys.stderr)
        return 2 if failed else 0
    files = list(args.files)
    if args.changed:
        files += changed_files(ws.root, args.changed)
        if not files:
            print(f"no files changed since {args.changed}")
            return 0
    if not files:
        print("error: give the files to check, --changed, or --hook", file=sys.stderr)
        return 2
    results = run_checks(ws, files)
    if not results:
        print("no active checks for these files")
    for r in results:
        mark = {"passed": "✓", "failed": "✗", "skipped": "–"}[r.status]
        print(f"{mark} {r.ins.title} ({r.ins.ref}) {r.status}: {r.detail}")
        for f in r.findings:
            print(f"    {f}")
    return 1 if any(r.status == "failed" for r in results) else 0


def cmd_eval(args) -> int:
    ws = load_workspace(_root(args))
    results = run_evals(ws, args.agent, args.only, args.keep)
    if not results:
        print("no evals found")
    for r in results:
        print(f"{'PASS' if r.passed else 'FAIL'}  {r.ins.ref}  (covers {', '.join(r.ins.covers)})")
        for line in r.lines:
            print(f"      {line}")
        if r.workdir:
            print(f"      kept {r.workdir}")
    return 0 if results and all(r.passed for r in results) else 1


def cmd_diff(args) -> int:
    print(guidance_diff(_root(args), args.ref, args.format == "markdown"), end="")
    return 0


def cmd_validate(args) -> int:
    path = Path(args.path)
    manifest = path / "stela.toml" if path.is_dir() else path
    s = load_stela(manifest, args.source)
    for w in s.warnings:
        print(f"warning: {w}", file=sys.stderr)
    hidden = [i for i in s.inscriptions if i.hidden]
    if hidden and args.source in ("dependency", "overlay"):
        for i in hidden:
            print(f"error: {i.ref}: {i.hidden}; resolvers will not deliver it", file=sys.stderr)
        return 1
    kinds = ", ".join(sorted({i.kind for i in s.inscriptions})) or "none"
    print(f"ok  {s.id}  {len(s.inscriptions)} inscription(s): {kinds}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="stela", description="Reference resolver for the Stela protocol.")
    p.add_argument("--version", action="version", version=f"stela {__version__} (spec 0.1)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name: str, fn, help_: str):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("--root", default=".", help="workspace root (default: current directory)")
        sp.set_defaults(fn=fn)
        return sp

    sp = add("resolve", cmd_resolve, "show which inscriptions apply to a file and/or task, and why")
    sp.add_argument("path", nargs="?", help="the file, relative to the current directory or the workspace root")
    sp.add_argument("--task", help="feature, fix, refactor, test, review, upgrade, docs, or an extension task with a dot")
    sp.add_argument("--json", action="store_true", help="print JSON instead of a table")
    sp = add("facts", cmd_facts, "print the facts the resolver sees: dependencies, and a file's langs and imports")
    sp.add_argument("path", nargs="?", help="a file, for its langs and imports")
    sp.add_argument("--task", help="feature, fix, refactor, test, review, upgrade, docs, or an extension task with a dot")
    sp = add("sync", cmd_sync, "materialize stelas, render agent files and write stela.lock")
    sp.add_argument("--target", action="append", choices=["agents-md", "claude", "copilot", "cursor"],
                    help="render only this target (repeatable); default: [render] targets")
    sp.add_argument("--quiet", action="store_true", help="print nothing but warnings")
    sp.add_argument("--frozen", action="store_true",
                    help="fail instead of changing stela.lock (for CI); still writes the agent files")
    sp = add("install", cmd_install,
             "rebuild .stela/ from stela.lock without changing committed files (for hooks and setup steps)")
    sp.add_argument("--quiet", action="store_true", help="print nothing unless stela.lock does not match")
    sp = add("update", cmd_sync, "re-resolve git sources to what their rev names now, then sync")
    sp.add_argument("--target", action="append", choices=["agents-md", "claude", "copilot", "cursor"],
                    help="render only this target (repeatable); default: [render] targets")
    sp.add_argument("--quiet", action="store_true", help="print nothing but warnings")
    sp.set_defaults(update=True)
    sp = add("lock", cmd_lock, "write stela.lock, or verify it with --check")
    sp.add_argument("--check", action="store_true", help="exit 1, saying what differs, when stela.lock is out of date")
    sp = add("check", cmd_check, "run the active checks for the given files")
    sp.add_argument("files", nargs="*", help="files to check")
    sp.add_argument("--hook", action="store_true",
                    help="read the edited file from a coding agent's hook payload on stdin; exit 2 on failures")
    sp.add_argument("--changed", nargs="?", const="HEAD", metavar="REF",
                    help="also check the files changed since REF (its merge base with HEAD), committed or not, "
                         "and new files; REF defaults to HEAD, that is, uncommitted changes")
    sp = add("eval", cmd_eval, "run evals with an agent command")
    sp.add_argument("--agent", required=True,
                    help="command run in the eval workspace; {prompt}, {prompt_file} and {workdir} are expanded")
    sp.add_argument("--only", help="a stela id or eval ref; needed to run another stela's evals, which are never "
                                   "run otherwise")
    sp.add_argument("--keep", action="store_true", help="keep eval workspaces")
    sp = add("diff", cmd_diff, "show how guidance changed since a git ref (stela.lock and the generated files)")
    sp.add_argument("ref", nargs="?", default="HEAD", help="the git ref to compare with (default: HEAD)")
    sp.add_argument("--format", choices=["text", "markdown"], default="text",
                    help="markdown: a pull request comment; empty when nothing changed")
    sp = sub.add_parser("validate", help="validate one stela.toml")
    sp.add_argument("path", help="a stela.toml, or the directory that holds it")
    sp.add_argument("--source", default="dependency", choices=["workspace", "use", "dependency", "overlay"],
                    help="validate it as this kind of stela (default: dependency)")
    sp.set_defaults(fn=cmd_validate)

    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except StelaError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
