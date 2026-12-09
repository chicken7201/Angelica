"""Checks release-note placement and fork filtering without accessing GitHub."""

import contextlib
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest


spec = importlib.util.spec_from_file_location("release_notes", Path(__file__).parents[1] / "update-release-notes.py")
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)


class ReleaseNotesTest(unittest.TestCase):
    """Verifies note updates preserve existing content and exclude upstream history."""

    def test_placement_and_retry(self):
        """Keeps original notes and Full Changelog while replacing stale generated entries."""
        original = "Existing release notes.\n\n**Full Changelog**: https://example.com/compare/old...new\n"
        first = notes.release_body(original, [("a" * 40, "Fix terrain")], "owner/repo", "new", "old")
        updated = notes.release_body(first, [("b" * 40, "Fix glyphs")], "owner/repo", "new", "old")
        self.assertTrue(updated.startswith("Existing release notes.\n\n"))
        self.assertIn("Fix glyphs", updated)
        self.assertNotIn("Fix terrain", updated)
        self.assertEqual(updated.count(notes.START), 1)
        self.assertLess(updated.index("Fix glyphs"), updated.index("**Full Changelog**"))
        self.assertTrue(updated.endswith("**Full Changelog**: https://example.com/compare/old...new\n"))
        self.assertEqual(updated, notes.release_body(updated, [("b" * 40, "Fix glyphs")], "owner/repo", "new", "old"))

    def test_missing_changelog_and_empty_changes(self):
        """Supplies a compare link when GitHub produces no Full Changelog line."""
        body = notes.release_body("", [], "owner/repo", "new", "old")
        self.assertIn("No fork-specific commits", body)
        self.assertIn("https://github.com/owner/repo/compare/old...new", body)
        self.assertLess(body.index("## Fork changes"), body.index("**Full Changelog**"))

    def test_first_release(self):
        """Uses a commit-history link when no preceding fork release exists."""
        body = notes.release_body("Intro", [], "owner/repo", "new", None)
        self.assertIn("https://github.com/owner/repo/commits/new", body)

    def test_markdown_subject(self):
        """Keeps commit subjects from changing the generated Markdown structure."""
        body = notes.release_body("", [("a" * 40, "Fix [glyphs] <font>")], "owner/repo", "new", None)
        self.assertIn(r"Fix \[glyphs\] \<font\>", body)

    def test_git_history_filtering(self):
        """Excludes upstream and old releases while retaining fork commits merged through a branch."""
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            subprocess.run(["git", "init", "-b", "main"], check=True, capture_output=True)
            notes.command("git", "config", "user.name", "Release Notes Test")
            notes.command("git", "config", "user.email", "test@example.invalid")
            notes.command("git", "config", "commit.gpgsign", "false")
            notes.command("git", "commit", "--allow-empty", "-m", "Upstream base")
            notes.command("git", "branch", "upstream")
            notes.command("git", "commit", "--allow-empty", "-m", "Previous glyphfix")
            previous = "2.2.49fork-glyphfix1"
            notes.command("git", "tag", previous)
            notes.command("git", "switch", "upstream")
            notes.command("git", "commit", "--allow-empty", "-m", "Official upstream change")
            upstream = notes.command("git", "rev-parse", "HEAD")
            notes.command("git", "switch", "main")
            notes.command("git", "merge", "--no-ff", "upstream", "-m", "Merge upstream 2.2.51")
            notes.command("git", "switch", "-c", "fix")
            notes.command("git", "commit", "--allow-empty", "-m", "Fix Intel rendering")
            notes.command("git", "switch", "main")
            notes.command("git", "merge", "--no-ff", "fix", "-m", "Merge fork fix")
            notes.command("git", "commit", "--allow-empty", "-m", "Document validation")
            current = "2.2.51fork-glyphfix1"
            notes.command("git", "tag", current)
            self.assertEqual(notes.previous_fork_tag(current), previous)
            commits = notes.fork_commits(current, upstream, previous)
            self.assertEqual([subject for _, subject in commits], ["Fix Intel rendering", "Document validation"])
            initial = notes.fork_commits(current, upstream, None)
            self.assertEqual([subject for _, subject in initial], ["Previous glyphfix", "Fix Intel rendering", "Document validation"])


if __name__ == "__main__":
    unittest.main()
