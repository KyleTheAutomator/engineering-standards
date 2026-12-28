"""Offline positive and negative documentation contracts for both Rust pilot profiles."""

import os
import runpy
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import docs

SCRIPT = Path(docs.__file__).resolve()
SOURCE = 'workflow = "source"\nproject = "cli"'
PINNED = 'workflow = "pinned"\nproject = "mcp-server"'
BASE = "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Earlier entry\n"


class DocumentationTests(unittest.TestCase):
    def test_profile_requirements(self) -> None:
        public = docs.required(SOURCE, "Public CLI")
        self.assertTrue(set(docs.PUBLIC) <= set(public))
        self.assertNotIn(docs.THREAT, public)
        private = docs.required(PINNED, "This repository is private. No license granted.")
        self.assertIn(docs.THREAT, private)
        self.assertNotIn("SECURITY.md", private)
        extra = SOURCE + '\n[[components]]\nproject = "mcp-server"'
        self.assertIn(docs.THREAT, docs.required(extra, "CLI"))
        with self.assertRaises(ValueError):
            docs.required(PINNED, "This repository is private")
        with self.assertRaises(ValueError):
            docs.required("", "")

    def test_missing_empty_and_linked_documents_fail(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "README.md"
            with self.assertRaises(ValueError):
                docs.read(path)
            path.write_text(" ", encoding="utf-8")
            with self.assertRaises(ValueError):
                docs.read(path)
            path.write_text("# Project", encoding="utf-8")
            self.assertEqual(docs.read(path), "# Project")
            link = path.with_suffix(".link")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                docs.read(link)

    def test_issue_references_are_required_for_annotations_only(self) -> None:
        for tag in ("TODO", "FIXME", "HACK"):
            docs.annotations("src/main.rs", f"// {tag}(#42): tracked")
            docs.annotations("test.py", f'value = "{tag}"')
            docs.annotations("script.sh", f"# {tag} https://github.com/org/name/issues/1")
            for comment in ("// ", "# ", "/* ", "-- "):
                with self.assertRaises(ValueError):
                    docs.annotations("source", f"x {comment}{tag}: missing #0")

    def test_changelog_decision(self) -> None:
        evidence = ["src/main.rs", "entry", BASE]
        with patch.object(docs, "git", side_effect=evidence):
            docs.changelog("base", BASE + "- New command\n")
        with (
            patch.object(docs, "git", side_effect=[*evidence, "fix: something"]),
            self.assertRaises(ValueError),
        ):
            docs.changelog("base", BASE + "\n")
        reason = "Changelog-Not-Needed: private refactoring"
        with patch.object(docs, "git", side_effect=[*evidence, reason]):
            docs.changelog("base", BASE)
        with patch.object(docs, "git", return_value="Cargo.lock\0Cargo.toml\0"):
            docs.changelog("base", BASE)

    def test_unreleased_categories_and_dates(self) -> None:
        docs.notes(BASE + "\n## [0.1.0] - 2026-02-28\n")
        for invalid in (
            "",
            BASE + "### Other",
            BASE + "## [0.1.0]",
            BASE + "## [0.1.0] - 2026-02-30",
        ):
            with self.assertRaises(ValueError):
                docs.notes(invalid)

    def test_examples_are_never_evaluated_as_shell_commands(self) -> None:
        fence = "`" * 3
        with TemporaryDirectory() as directory:
            marker = Path(directory) / "not-created"
            snippet = f"{fence}sh\nstandards doctor; touch {marker}\n{fence}"
            commands = docs.shell_examples("README.md", snippet)
            with self.assertRaises(ValueError):
                docs.rehearse(commands, False, [])
            self.assertFalse(marker.exists())
        with self.assertRaises(ValueError):
            docs.shell_examples("guide.md", f"{fence}bash\nif true; then\n{fence}")

    def test_pinned_readme_can_omit_policy_examples(self) -> None:
        with patch.object(subprocess, "run") as execute:
            docs.rehearse([], False, [])
            execute.assert_not_called()
        with (
            patch.object(shutil, "which", return_value=None),
            self.assertRaisesRegex(ValueError, "Install the pinned"),
        ):
            docs.rehearse(["standards doctor"], False, [])
        with (
            patch.object(shutil, "which", return_value="/bin/true"),
            patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run,
        ):
            docs.rehearse(["standards doctor"], False, [])
            self.assertEqual(run.call_args.kwargs["cwd"], Path.cwd())

    def test_fixed_commands_use_separate_working_directory(self) -> None:
        def run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            self.assertNotEqual(kwargs["cwd"], Path.cwd())
            self.assertNotIn("shell", kwargs)
            stdout = {"check": '{"ok":true}', "diff": "No changes", "explain": "TEST-002 lines"}
            return subprocess.CompletedProcess(argv, 0, stdout.get(argv[1], ""))

        with patch.object(Path, "resolve", return_value=Path("/bin/standards")):
            with patch.object(subprocess, "run", side_effect=run) as execute:
                docs.rehearse(list(docs.EXAMPLES), True, [])
                self.assertEqual(execute.call_count, len(docs.EXAMPLES))
            with (
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1)),
                self.assertRaises(ValueError),
            ):
                docs.rehearse(list(docs.EXAMPLES), True, [])

    def test_success_exit_alone_does_not_prove_example_results(self) -> None:
        for command, reason in [
            ("explain", "Wrong rule"),
            ("diff", "Unexpected drift"),
            ("check", "Missing success"),
        ]:
            replies = {"explain": "TEST-002 lines", "diff": "No changes", "check": '{"ok":true}'}
            replies[command] = '{"ok":false}'
            results = [
                subprocess.CompletedProcess(args, 0, replies.get(args[0], ""))
                for args in docs.EXAMPLES.values()
            ]
            with (
                self.subTest(command=command),
                patch.object(Path, "resolve", return_value=Path("/bin/standards")),
                patch.object(subprocess, "run", side_effect=results),
                self.assertRaisesRegex(ValueError, reason),
            ):
                docs.rehearse(list(docs.EXAMPLES), True, [])

    def test_documentation_command_rehearses_in_isolation(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(temp.name)
        with self.assertRaisesRegex(SystemExit, "Documentation verification failed"):
            runpy.run_path(str(SCRIPT), run_name="__main__")

        for name in (
            *docs.COMMON,
            *docs.PUBLIC,
            "Cargo.toml",
            "Cargo.lock",
            "deny.toml",
            "Justfile",
            ".editorconfig",
            "bootstrap.sh",
            "lefthook.yml",
            ".github/workflows/ci.yml",
            ".github/workflows/rust-ci.yml",
            "target/debug/standards",
        ):
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture")
        Path("standards.toml").write_text(SOURCE)
        Path("CHANGELOG.md").write_text(BASE)
        Path("README.md").write_text("```sh\n" + "\n".join(docs.EXAMPLES) + "\n```")
        binary = Path("target/debug/standards")
        binary.write_text(
            "#!/bin/sh\nset -eu\ntest -f .github/workflows/rust-ci.yml\n"
            "case $1 in\n"
            "explain) echo 'TEST-002 lines';;\n"
            "migrate) : > migrated;;\n"
            "diff) test -f migrated && echo 'No changes';;\n"
            "check) echo '{\"ok\":true}';;\n"
            "*) exit 1;;\nesac\n"
        )
        binary.chmod(0o700)
        tracked = "README.md\0deleted.md\0bootstrap.sh\0"
        with (
            patch.object(docs, "baseline", return_value="base"),
            patch.object(docs, "git", side_effect=[tracked, tracked]),
        ):
            docs.main()
        self.assertFalse(Path("migrated").exists())
        Path("standards.toml").write_text('workflow = "pinned"\nproject = "cli"')
        Path("README.md").write_text(
            "```sh\necho hello\ncargo run --locked -- explain TEST-002\n```"
        )
        with (
            patch.object(docs, "baseline", return_value="base"),
            patch.object(docs, "git", side_effect=[tracked, tracked]),
        ):
            docs.main()


if __name__ == "__main__":
    unittest.main()
