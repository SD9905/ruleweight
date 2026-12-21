import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ruleweight  # noqa: E402


class RuleWeightTests(unittest.TestCase):
    def setUp(self):
        # Normal/CI runs use the system temporary directory. Sandboxed local
        # runs can point RULEWEIGHT_TEST_ROOT at a pre-created writable folder.
        local_root = os.environ.get("RULEWEIGHT_TEST_ROOT")
        if local_root:
            self._tmp = None
            self.base = Path(local_root) / self._testMethodName
            self.root = self.base / "repo"
        else:
            self._tmp = tempfile.TemporaryDirectory()
            self.base = Path(self._tmp.name)
            self.root = self.base / "repo"
            self.root.mkdir()

    def tearDown(self):
        if self._tmp is not None:
            self._tmp.cleanup()

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def test_empty_repo_has_nothing_to_weigh(self):
        result = ruleweight.scan(self.root)
        self.assertEqual(result["summary"]["status"], "nothing-to-weigh")
        self.assertEqual(result["summary"]["total_files"], 0)
        self.assertIn("No supported instruction files found", ruleweight.render_text(result))

    def test_discovery_labels_and_ignored_directories(self):
        self.write("CLAUDE.md", "Be concise.\n")
        self.write(".cursor/rules/api.mdc", "Always validate request bodies.\n")
        self.write(".github/instructions/db.instructions.md", "Use transactions.\n")
        self.write(".github/copilot-instructions.md", "Prefer small diffs.\n")
        self.write(".windsurfrules", "Run the test suite.\n")
        self.write("GEMINI.md", "Answer in English.\n")
        self.write(".clinerules", "Never edit generated files.\n")
        self.write("node_modules/pkg/AGENTS.md", "Do not load this dependency rule.\n")
        self.write(".git/AGENTS.md", "Do not load git internals.\n")
        self.write("README.md", "Not an agent instruction file.\n")
        result = ruleweight.scan(self.root)
        paths = {f["path"] for f in result["files"]}
        self.assertEqual(
            paths,
            {
                "CLAUDE.md",
                ".cursor/rules/api.mdc",
                ".github/instructions/db.instructions.md",
                ".github/copilot-instructions.md",
                ".windsurfrules",
                "GEMINI.md",
                ".clinerules",
            },
        )
        by_path = {f["path"]: f for f in result["files"]}
        self.assertEqual(by_path[".cursor/rules/api.mdc"]["client"], "Cursor")
        self.assertEqual(by_path[".github/copilot-instructions.md"]["client"], "GitHub Copilot")
        self.assertEqual(by_path["GEMINI.md"]["client"], "Gemini CLI")
        self.assertEqual(by_path[".clinerules"]["client"], "Cline")

    def test_claude_line_target_is_a_warning(self):
        self.write("CLAUDE.md", "\n".join(f"Rule number {i}: keep it small." for i in range(201)) + "\n")
        result = ruleweight.scan(self.root, max_lines=200)
        codes = {f["code"] for f in result["findings"]}
        self.assertIn("claude-heavy", codes)
        self.assertEqual(result["summary"]["warnings"], 1)
        self.assertEqual(result["summary"]["status"], "attention")

    def test_agents_byte_budget_uses_repo_total(self):
        self.write("AGENTS.md", "a" * 17_000 + "\n")
        self.write("packages/api/AGENTS.md", "b" * 17_000 + "\n")
        result = ruleweight.scan(self.root, agents_budget=32_768)
        codes = {f["code"] for f in result["findings"]}
        self.assertIn("agents-budget", codes)
        self.assertEqual(result["summary"]["agents_md_bytes"], 34_002)

    def test_follows_local_claude_imports_and_ignores_handles(self):
        self.write("CLAUDE.md", "Use the style guide: @docs/style.md\nContact dev@example.com; @types/node is a package.\n")
        self.write("docs/style.md", "Name variables clearly.\n")
        result = ruleweight.scan(self.root)
        claude = next(f for f in result["files"] if f["path"] == "CLAUDE.md")
        self.assertEqual(claude["imports"], ["docs/style.md"])
        self.assertEqual(result["summary"]["imported_files"], 1)
        imported = next(f for f in result["files"] if f["path"] == "docs/style.md")
        self.assertEqual(imported["kind"], "import")
        self.assertEqual(imported["client"], "CLAUDE.md import")

    def test_imports_follow_chains_and_survive_cycles(self):
        self.write("CLAUDE.md", "Read @docs/a.md\n")
        self.write("docs/a.md", "Also read @b.md and @../CLAUDE.md\n")
        self.write("docs/b.md", "Back to @a.md\n")
        result = ruleweight.scan(self.root)
        self.assertEqual(result["summary"]["imported_files"], 2)
        self.assertEqual(sorted(next(f for f in result["files"] if f["path"] == "CLAUDE.md")["imports"]), ["docs/a.md", "docs/b.md"])

    def test_import_cannot_escape_repository(self):
        (self.base / "outside.md").write_text("private native context\n", encoding="utf-8")
        self.write("CLAUDE.md", "Read @../outside.md\n")
        result = ruleweight.scan(self.root)
        self.assertEqual(result["summary"]["imported_files"], 0)

    def test_repeated_guidance_is_reported(self):
        sentences = [
            f"Always verify edge case number {i} with a focused automated test before you report the task as complete."
            for i in range(1, 13)
        ]
        self.write("CLAUDE.md", "\n".join(f"- {sentence}" for sentence in sentences) + "\n")
        self.write("AGENTS.md", "\n".join(f"* {sentence}" for sentence in sentences) + "\n")
        result = ruleweight.scan(self.root)
        codes = {f["code"] for f in result["findings"]}
        self.assertIn("repeated-guidance", codes)
        self.assertEqual(len(result["duplicates"]), 12)
        self.assertTrue(all(set(d["files"]) == {"AGENTS.md", "CLAUDE.md"} for d in result["duplicates"]))

    def test_strict_exit_codes_and_json_shape(self):
        self.write("CLAUDE.md", "\n".join(f"Rule {i}" for i in range(205)) + "\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ruleweight.main([str(self.root), "--strict"])
        self.assertEqual(code, 1)
        self.assertIn("claude-heavy", out.getvalue())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ruleweight.main([str(self.root), "--json"])
        self.assertEqual(code, 0)
        import json

        payload = json.loads(out.getvalue())
        self.assertEqual(payload["version"], ruleweight.__version__)
        self.assertIn("summary", payload)
        self.assertIn("files", payload)
        self.assertIn("findings", payload)

    def test_clean_repo_passes_strict(self):
        self.write("CLAUDE.md", "Keep answers short. Run tests before claiming success.\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ruleweight.main([str(self.root), "--strict", "--markdown"])
        self.assertEqual(code, 0)
        self.assertIn("# RuleWeight report", out.getvalue())
        self.assertIn("Verdict:** Lean rules", out.getvalue())

    def test_exclude_skips_fixture_directories(self):
        self.write("CLAUDE.md", "Be concise.\n")
        self.write("examples/noisy/CLAUDE.md", "\n".join(f"Example rule {i}" for i in range(220)) + "\n")
        result = ruleweight.scan(self.root, exclude=["examples"])
        self.assertEqual([f["path"] for f in result["files"]], ["CLAUDE.md"])
        self.assertEqual(result["summary"]["warnings"], 0)


if __name__ == "__main__":
    unittest.main()
