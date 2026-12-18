"""Tests for the reference resolver, including the language-neutral conformance suite."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import tomllib
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "impl" / "python" / "src"))

from stelaproto import cli  # noqa: E402
from stelaproto.core import (StelaError, compare_versions, glob_match, langs_for, load_stela,  # noqa: E402
                             normalize_purl, vers_contains)
from stelaproto.facts import target_facts  # noqa: E402
from stelaproto.render import BEGIN, END, sync  # noqa: E402
from stelaproto.resolve import load_workspace, render_lock, resolve  # noqa: E402
from stelaproto.run import run_checks, run_evals  # noqa: E402


def write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")


class TempDir(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="stela-test-")).resolve()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


# ------------------------------------------------------------------ primitives

class Primitives(unittest.TestCase):
    def test_purl_normalization(self):
        self.assertEqual(normalize_purl("pkg:npm/%40tanstack/vue-query@5.1.0"), "pkg:npm/@tanstack/vue-query")
        self.assertEqual(normalize_purl("pkg:NPM/lodash@4?x=1#sub"), "pkg:npm/lodash")
        self.assertEqual(normalize_purl("pkg:maven/org.example/lib@1.0"), "pkg:maven/org.example/lib")
        with self.assertRaises(StelaError):
            normalize_purl("npm/lodash")

    def test_version_comparison(self):
        self.assertEqual(compare_versions("5", "5.0.0"), 0)
        self.assertLess(compare_versions("5.9.9", "5.10.0"), 0)
        self.assertLess(compare_versions("2.0.0-beta.2", "2.0.0"), 0)
        self.assertLess(compare_versions("2.0.0-beta.2", "2.0.0-beta.10"), 0)
        self.assertEqual(compare_versions("v1.2.3", "1.2.3+build.5"), 0)

    def test_vers(self):
        cases = [(">=5|<6", "5.62.0", True), (">=5|<6", "6.0.0", False), (">=5|<6", "4.9", False),
                 ("<2|>=3", "2.4.0", False), ("<2|>=3", "1.0", True), ("<2|>=3", "3.1", True),
                 ("*", "0.0.1", True), ("=1.2.3", "1.2.3", True), ("!=1.2.3", "1.2.4", True),
                 ("!=1.2.3", "1.2.3", False), (">=1|<2|!=1.5.0", "1.5.0", False), ("vers:npm/>=1", "1.0.0", True)]
        for spec, version, expected in cases:
            with self.subTest(spec=spec, version=version):
                self.assertEqual(vers_contains(spec, version), expected)

    def test_globs(self):
        cases = [("**/*.vue", "src/a/b.vue", True), ("*.vue", "src/a/b.vue", True), ("src/*.ts", "src/a/b.ts", False),
                 ("src/**", "src/a/b.ts", True), ("src/modules/", "src/modules/x/y.ts", True),
                 ("**/db/migration/**", "src/main/resources/db/migration/V1__a.sql", True),
                 ("src/**/*.{ts,vue}", "src/x.vue", True), ("src/**/*.{ts,vue}", "src/x.js", False),
                 ("./docs/*.md", "docs/a.md", True), (".github/**", ".github/x.yml", True)]
        for glob, path, expected in cases:
            with self.subTest(glob=glob, path=path):
                self.assertEqual(glob_match(glob, path), expected)

    def test_langs(self):
        self.assertEqual(langs_for("a/b.vue"), {"vue", "ts"})
        self.assertEqual(langs_for("V1__init.sql"), {"sql"})
        self.assertEqual(langs_for("Makefile"), set())


# ------------------------------------------------------------------ conformance suite

class Conformance(unittest.TestCase):
    def test_cases(self):
        cases = tomllib.loads((REPO / "conformance" / "cases.toml").read_text())["case"]
        for case in cases:
            with self.subTest(case=case["name"]):
                ws = load_workspace(REPO / case["workspace"])
                if "expect" in case:
                    got = {}
                    for d in resolve(ws).decisions:
                        got[d.ins.ref] = f"scoped {','.join(d.globs)}" if d.status == "scoped" else d.status
                    for ref, expected in case["expect"].items():
                        self.assertEqual(got.get(ref), expected, ref)
                    continue
                path = str(REPO / case["workspace"] / case["path"]) if case.get("path") else None
                res = resolve(ws, target_facts(ws.root, ws.deps, path, case.get("task")))
                self.assertEqual(res.errors, [])
                self.assertEqual([d.ins.ref for d in res.by_status("active")], case["active"])
                excluded = {d.ins.ref for d in res.by_status("excluded")}
                for ref in case.get("excluded", []):
                    self.assertIn(ref, excluded)


# ------------------------------------------------------------------ manifests and precedence

MANIFEST = """
[stela]
spec = "0.1"
id = "pkg:github/acme/app"
"""


class Manifests(TempDir):
    def test_rejects_invalid_manifests(self):
        bad = {
            "unsupported spec": '[stela]\nspec = "9.9"\nid = "pkg:github/a/b"\n',
            "path escapes": MANIFEST + '[[inscription]]\nid = "x"\nkind = "instructions"\npath = "../x.md"\n',
            "unknown kind": MANIFEST + '[[inscription]]\nid = "x"\nkind = "memory"\npath = "x.md"\n',
            "check tool path": MANIFEST + '[[inscription]]\nid = "x"\nkind = "check"\npath = "x.yml"\ntool = "./run.sh"\n',
            "bad id": MANIFEST + '[[inscription]]\nid = "X Y"\nkind = "instructions"\npath = "x.md"\n',
            "unknown task": MANIFEST + '[[inscription]]\nid = "x"\nkind = "instructions"\npath = "x.md"\nwhen.tasks = ["deploy"]\n',
        }
        for name, text in bad.items():
            with self.subTest(name):
                write(self.tmp, {"stela.toml": text, "x.md": "x", "x.yml": "x"})
                with self.assertRaises(StelaError):
                    load_stela(self.tmp / "stela.toml", "workspace")

    def test_extension_kind_is_skipped(self):
        write(self.tmp, {"stela.toml": MANIFEST + '[[inscription]]\nid = "g"\nkind = "com.example.graph"\npath = "g.json"\n',
                         "g.json": "{}"})
        ws = load_workspace(self.tmp)
        self.assertEqual(resolve(ws).decisions[0].status, "excluded")

    def test_cannot_override_higher_precedence_or_locked(self):
        write(self.tmp, {
            "org/stela.toml": """
                [stela]
                spec = "0.1"
                id = "pkg:github/acme/org"
                [[inscription]]
                id = "policy"
                kind = "instructions"
                path = "p.md"
                load = "always"
                locked = true
                [[inscription]]
                id = "style"
                kind = "instructions"
                path = "p.md"
                overrides = ["pkg:github/acme/app#local"]
            """,
            "org/p.md": "policy",
            "app/stela.toml": """
                [stela]
                spec = "0.1"
                id = "pkg:github/acme/app"
                [[use]]
                path = "../org"
                [[inscription]]
                id = "local"
                kind = "instructions"
                path = "l.md"
                overrides = ["pkg:github/acme/org#policy"]
            """,
            "app/l.md": "local",
        })
        res = resolve(load_workspace(self.tmp / "app"))
        self.assertTrue(any("locked" in e for e in res.errors), res.errors)
        self.assertTrue(any("equal or higher precedence" in e for e in res.errors), res.errors)

    def test_nested_stela_applies_to_its_directory(self):
        write(self.tmp, {
            "stela.toml": MANIFEST,
            "web/stela.toml": """
                [stela]
                spec = "0.1"
                id = "pkg:github/acme/app-web"
                [[inscription]]
                id = "web"
                kind = "instructions"
                path = "web.md"
                load = "always"
                when.paths = ["src/**"]
            """,
            "web/web.md": "web rules",
            "web/src/a.ts": "",
            "api/src/a.ts": "",
        })
        ws = load_workspace(self.tmp)
        active = lambda p: [d.ins.ref for d in resolve(ws, target_facts(ws.root, ws.deps, str(self.tmp / p), None)).by_status("active")]
        self.assertEqual(active("web/src/a.ts"), ["pkg:github/acme/app-web#web"])
        self.assertEqual(active("api/src/a.ts"), [])
        [d] = [d for d in resolve(ws).decisions if d.ins.id == "web"]
        self.assertEqual((d.status, d.globs), ("scoped", ["web/src/**"]))


# ------------------------------------------------------------------ ecosystem bindings

class Bindings(TempDir):
    def test_maven_jar_ships_a_stela(self):
        repo = self.tmp / "m2"
        jar = repo / "com/acme/billing-client/1.4.0/billing-client-1.4.0.jar"
        jar.parent.mkdir(parents=True)
        with zipfile.ZipFile(jar, "w") as zf:
            zf.writestr("com/acme/Client.class", b"\xca\xfe\xba\xbe")
            zf.writestr("META-INF/stela/stela.toml", textwrap.dedent("""
                [stela]
                spec = "0.1"
                id = "pkg:maven/com.acme/billing-client"
                [[inscription]]
                id = "usage"
                kind = "instructions"
                path = "usage.md"
                when.imported = true
            """))
            zf.writestr("META-INF/stela/usage.md", "Retry billing calls with the client's backoff.")
            zf.writestr("META-INF/stela/../../evil.md", "zip slip")
        write(self.tmp / "svc", {
            "gradle.lockfile": "com.acme:billing-client:1.4.0=compileClasspath\n",
            "src/A.java": "import com.acme.billing.Client;\nclass A {}\n",
        })
        os.environ["STELA_MAVEN_REPO"] = str(repo)
        try:
            ws = load_workspace(self.tmp / "svc")
        finally:
            del os.environ["STELA_MAVEN_REPO"]
        facts = target_facts(ws.root, ws.deps, str(self.tmp / "svc/src/A.java"), None)
        self.assertEqual([d.ins.ref for d in resolve(ws, facts).by_status("active")],
                         ["pkg:maven/com.acme/billing-client#usage"])
        self.assertEqual(list(self.tmp.rglob("evil.md")), [])
        self.assertTrue((self.tmp / "svc/.stela/cache/maven/com.acme/billing-client/1.4.0/usage.md").is_file())

    def test_lockfile_extractors(self):
        write(self.tmp, {
            "Cargo.lock": '[[package]]\nname = "serde"\nversion = "1.0.210"\n',
            "go.mod": "module x\n\nrequire (\n\tgithub.com/gorilla/mux v1.8.1\n)\n",
            "uv.lock": '[[package]]\nname = "Django"\nversion = "5.1.2"\n',
            "conan.lock": json.dumps({"requires": ["fmt/11.0.2#abc%1"]}),
            "main.go": 'import "github.com/gorilla/mux/v2"\n',
        })
        ws = load_workspace(self.tmp)
        self.assertEqual({p: d.version for p, d in ws.deps.items()}, {
            "pkg:cargo/serde": "1.0.210", "pkg:golang/github.com/gorilla/mux": "v1.8.1",
            "pkg:pypi/django": "5.1.2", "pkg:conan/fmt": "11.0.2"})
        facts = target_facts(ws.root, ws.deps, str(self.tmp / "main.go"), None)
        self.assertEqual(facts.imports, {"pkg:golang/github.com/gorilla/mux"})


# ------------------------------------------------------------------ rendering, lock, checks, evals

def copy_examples(dest: Path) -> Path:
    shutil.copytree(REPO / "examples", dest / "examples")
    return dest / "examples"


class Rendering(TempDir):
    def test_sync_preserves_agents_md_and_cleans_up(self):
        ex = copy_examples(self.tmp)
        app = ex / "ui-app"
        (app / "AGENTS.md").write_text(f"# My app\n\nHand-written notes.\n\n{BEGIN}\nold\n{END}\n\nFooter.\n")
        stale = app / ".github/instructions/stela-old.instructions.md"
        stale.write_text("Generated by `stela sync` from pkg:x#y.")
        mine = app / ".github/instructions/team.instructions.md"
        mine.write_text("hand-written")
        sync(load_workspace(app))
        text = (app / "AGENTS.md").read_text()
        self.assertTrue(text.startswith("# My app\n\nHand-written notes.\n\n<!-- stela:begin -->"))
        self.assertTrue(text.rstrip().endswith("Footer."))
        self.assertEqual(text.count(BEGIN), 1)
        self.assertFalse(stale.exists())
        self.assertTrue(mine.exists())
        first = text
        sync(load_workspace(app))
        self.assertEqual((app / "AGENTS.md").read_text(), first)

    def test_claude_reads_agents_md_through_an_import(self):
        ex = copy_examples(self.tmp)
        app = ex / "ui-app"
        (app / "CLAUDE.md").unlink(missing_ok=True)
        sync(load_workspace(app))
        claude = (app / "CLAUDE.md").read_text()
        self.assertIn("\n@AGENTS.md\n", claude)
        sync(load_workspace(app))
        self.assertEqual((app / "CLAUDE.md").read_text(), claude)
        (app / "CLAUDE.md").write_text("# App\n\nRead @AGENTS.md first.\n")
        sync(load_workspace(app))
        self.assertEqual((app / "CLAUDE.md").read_text(), "# App\n\nRead @AGENTS.md first.\n")

    def test_lock_pins_git_sources(self):
        git = lambda *a, cwd: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a],
                                             cwd=cwd, check=True, capture_output=True)
        org = self.tmp / "org-stela"
        write(org, {"stela.toml": """
            [stela]
            spec = "0.1"
            id = "pkg:github/acme/org-stela"
            [[inscription]]
            id = "principles"
            kind = "instructions"
            path = "principles.md"
            load = "always"
        """, "principles.md": "- Prove it works.\n"})
        git("init", "-q", "-b", "main", cwd=org)
        git("add", "-A", cwd=org)
        git("commit", "-qm", "v1", cwd=org)
        git("tag", "v1.0.0", cwd=org)
        app = self.tmp / "app"
        manifest = f'[stela]\nspec = "0.1"\nid = "pkg:github/acme/app"\n[[use]]\ngit = "file://{org}"\nrev = "%s"\n'
        write(app, {"stela.toml": manifest % "v1.0.0"})
        agents = lambda: (app / "AGENTS.md").read_text()

        sync(load_workspace(app))
        lock = (app / "stela.lock").read_text()
        self.assertRegex(lock, r'\nrev = "v1.0.0"\ncommit = "[0-9a-f]{40}"')
        self.assertEqual((app / ".stela/.gitignore").read_text().splitlines()[-1], "*")

        # Someone moves the v1.0.0 tag. The lock keeps us on the commit we reviewed.
        (org / "principles.md").write_text("- Prove it works.\n- Moved tag.\n")
        git("commit", "-qam", "moved", cwd=org)
        git("tag", "-f", "v1.0.0", cwd=org)
        sync(load_workspace(app))
        self.assertNotIn("Moved tag", agents())
        self.assertEqual((app / "stela.lock").read_text(), lock)
        sync(load_workspace(app), frozen=True)  # nothing changed: frozen passes

        # `stela update` re-resolves the tag on purpose, and the lock records the new commit.
        sync(load_workspace(app, update=True))
        self.assertIn("Moved tag", agents())
        self.assertNotEqual((app / "stela.lock").read_text(), lock)

        # Changing rev in stela.toml re-resolves too; --frozen refuses until the lock is updated.
        git("tag", "v1.1.0", cwd=org)
        (app / "stela.toml").write_text(manifest % "v1.1.0")
        with self.assertRaises(StelaError):
            sync(load_workspace(app), frozen=True)
        sync(load_workspace(app))
        self.assertIn('rev = "v1.1.0"', (app / "stela.lock").read_text())

    def test_vendor_mode_keeps_copies_committable(self):
        write(self.tmp, {"stela.toml": MANIFEST + "[render]\nvendor = true\n"})
        sync(load_workspace(self.tmp))
        self.assertEqual((self.tmp / ".stela/.gitignore").read_text().splitlines()[-1], "cache/")
        (self.tmp / "stela.lock").unlink()
        with self.assertRaises(StelaError):  # --frozen needs a committed stela.lock
            sync(load_workspace(self.tmp), frozen=True)

    def test_lock_changes_when_guidance_changes(self):
        ex = copy_examples(self.tmp)
        app = ex / "ui-app"
        before = render_lock(load_workspace(app))
        (app / "node_modules/@acme/ui-kit/agents/index.md").write_text("changed")
        after = render_lock(load_workspace(app))
        self.assertNotEqual(before, after)
        changed = [line for line in after.splitlines() if line.startswith("digest") and line not in before]
        self.assertEqual(len(changed), 1)


class Running(TempDir):
    def test_checks_respect_allowlist_and_sarif(self):
        ex = copy_examples(self.tmp)
        app = ex / "ui-app"
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "semgrep"
        sarif = {"runs": [{"results": [{"level": "error", "message": {"text": "AcSelect takes :items"},
                                        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "x.vue"},
                                                                             "region": {"startLine": 3}}}]}]}]}
        fake.write_text(f"#!/bin/sh\ncat <<'EOF'\n{json.dumps(sarif)}\nEOF\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        old_path = os.environ["PATH"]
        os.environ["PATH"] = f"{bin_dir}{os.pathsep}{old_path}"
        try:
            target = str(app / "src/modules/campaigns/campaign-filters.vue")
            results = {r.ins.ref: r for r in run_checks(load_workspace(app), [target])}
            self.assertEqual(results["pkg:npm/@acme/ui-kit#select-items"].status, "failed")
            self.assertIn("x.vue:3", results["pkg:npm/@acme/ui-kit#select-items"].findings[0])
            manifest = app / "stela.toml"
            manifest.write_text(manifest.read_text().replace('allow = ["semgrep"]', "allow = []"))
            results = {r.ins.ref: r for r in run_checks(load_workspace(app), [target])}
            self.assertEqual(results["pkg:npm/@acme/ui-kit#select-items"].status, "skipped")
            self.assertEqual(results["pkg:github/acme/org-stela#no-secrets"].status, "failed")  # use: trusted
        finally:
            os.environ["PATH"] = old_path

    def test_check_hook_reads_the_agents_payload(self):
        ex = copy_examples(self.tmp)
        app = ex / "ui-app"
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "semgrep"
        # Semgrep's shape: the level lives on the rule, not on the result.
        sarif = {"runs": [{"tool": {"driver": {"rules": [{"id": "acselect", "defaultConfiguration": {"level": "error"}}]}},
                           "results": [{"ruleId": "acselect", "message": {"text": "AcSelect takes :items"}}]}]}
        fake.write_text(f"#!/bin/sh\ncat <<'EOF'\n{json.dumps(sarif)}\nEOF\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        target = app / "src/modules/campaigns/campaign-filters.vue"

        def run(payload):
            old_path, old_stdin = os.environ["PATH"], sys.stdin
            os.environ["PATH"] = f"{bin_dir}{os.pathsep}{old_path}"
            sys.stdin = io.StringIO(json.dumps(payload))
            err = io.StringIO()
            try:
                with contextlib.redirect_stderr(err):
                    code = cli.main(["check", "--hook", "--root", str(app)])
            finally:
                os.environ["PATH"], sys.stdin = old_path, old_stdin
            return code, err.getvalue()

        code, err = run({"tool_name": "Edit", "tool_input": {"file_path": str(target)}})
        self.assertEqual(code, 2)
        self.assertIn("AcSelect takes :items, not :options", err)
        self.assertEqual(run({"tool_name": "Bash", "tool_input": {"command": "ls"}})[0], 0)
        self.assertEqual(run({"tool_name": "Edit", "tool_input": {"file_path": "/etc/hosts"}})[0], 0)

    def test_eval_passes_with_current_guidance_and_fails_with_stale(self):
        ex = copy_examples(self.tmp)
        app = ex / "ui-app"
        agent = f"{sys.executable} {ex / 'agents/naive-agent.py'}"
        [ok] = run_evals(load_workspace(app), agent)
        self.assertTrue(ok.passed, ok.lines)
        index = app / "node_modules/@acme/ui-kit/agents/index.md"
        index.write_text(index.read_text().replace(":items", ":options"))
        [stale] = run_evals(load_workspace(app), agent)
        self.assertFalse(stale.passed)


if __name__ == "__main__":
    unittest.main()
