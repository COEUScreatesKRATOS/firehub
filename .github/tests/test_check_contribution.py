"""Tests for .github/scripts/check_contribution.py, the contribution checks."""

import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "check_contribution.py"
_spec = importlib.util.spec_from_file_location("check_contribution", SCRIPT)
cc = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = cc  # Needed by dataclasses.
_spec.loader.exec_module(cc)

GOOD_BODY = """<!-- This pull request will be public. -->

## Summary

<!-- What changed and why. -->
Adds a fictional sample checklist page so crews can try the layout.

## Checklist

- [ ] I have read and agree to the [Contributor License Agreement](CLA.md).
- [x] If AI helped with this change, every commit has an `Assisted-by: <tool and model>` trailer.
- [x] I have tested this change, and described how above if it is safety-critical.
- [x] This pull request contains no patient, incident, crew or credential data.
"""


def commit(message, trailers=None):
    return cc.Commit(
        sha="0123456789abcdef0123456789abcdef01234567",
        subject=message.splitlines()[0],
        message=message,
        trailers=trailers or [],
    )


PLAIN = commit("Fix typo in README\n\nSmall wording fix.\n")
ASSISTED = commit(
    "Add sample page\n\nAssisted-by: Claude Opus 5.5\n", ["Assisted-by: Claude Opus 5.5"]
)


class DescriptionTests(unittest.TestCase):
    def test_good_description_passes(self):
        report = cc.check(GOOD_BODY, [PLAIN])
        self.assertEqual(report.errors, [])
        self.assertEqual(len(report.notices), 1)  # The CLA item is skipped for now.

    def test_missing_template(self):
        report = cc.check("Just some text", [PLAIN])
        self.assertEqual(len(report.errors), 2)

    def test_empty_summary(self):
        body = GOOD_BODY.replace(
            "Adds a fictional sample checklist page so crews can try the layout.\n", ""
        )
        report = cc.check(body, [PLAIN])
        self.assertTrue(any("Summary is empty" in error for error in report.errors))

    def test_unticked_item(self):
        body = GOOD_BODY.replace("- [x] I have tested", "- [ ] I have tested")
        report = cc.check(body, [PLAIN])
        self.assertEqual(len(report.errors), 1)
        self.assertIn("I have tested", report.errors[0])

    def test_capital_x_and_windows_line_endings(self):
        body = GOOD_BODY.replace("- [x]", "- [X]").replace("\n", "\r\n").replace("\r\n", "\n")
        self.assertEqual(cc.check(body, [PLAIN]).errors, [])

    def test_summary_mentioning_ai_needs_a_trailer(self):
        body = GOOD_BODY.replace("Adds a fictional", "Written with Copilot. Adds a fictional")
        self.assertEqual(len(cc.check(body, [PLAIN]).errors), 1)
        self.assertEqual(cc.check(body, [ASSISTED]).errors, [])

    def test_everyday_words_are_not_ai(self):
        body = GOOD_BODY.replace(
            "Adds a fictional", "Fixes the map cursor and the AI-free email. Adds"
        )
        self.assertEqual(cc.check(body, [PLAIN]).errors, [])


class CommitTests(unittest.TestCase):
    def check_commit(self, c):
        report = cc.Report()
        valid = cc.check_commit(c, report)
        return valid, report.errors

    def test_valid_trailer(self):
        self.assertEqual(self.check_commit(ASSISTED), (True, []))

    def test_no_trailer_and_no_ai_signs(self):
        self.assertEqual(self.check_commit(PLAIN), (False, []))

    def test_placeholder_trailer(self):
        line = "Assisted-by: <tool and model>"
        valid, errors = self.check_commit(commit(f"Change\n\n{line}\n", [line]))
        self.assertFalse(valid)
        self.assertEqual(len(errors), 1)

    def test_misspelled_trailer(self):
        _, errors = self.check_commit(commit("Change\n\nAssisted by: Claude Opus 5.5\n"))
        self.assertEqual(len(errors), 1)
        self.assertIn("Write the trailer as", errors[0])

    def test_trailer_not_in_last_paragraph(self):
        message = "Change\n\nAssisted-by: Claude Opus 5.5\n\nMore text after it.\n"
        _, errors = self.check_commit(commit(message))
        self.assertEqual(len(errors), 1)
        self.assertIn("last paragraph", errors[0])

    def test_ai_co_author_needs_assisted_by(self):
        line = "Co-authored-by: Claude <noreply@anthropic.com>"
        _, errors = self.check_commit(commit(f"Change\n\n{line}\n", [line]))
        self.assertEqual(len(errors), 1)
        both = [line, "Assisted-by: Claude Opus 5.5"]
        self.assertEqual(self.check_commit(commit("Change\n\n" + "\n".join(both), both))[1], [])

    def test_human_co_author_is_fine(self):
        line = "Co-authored-by: Sam Rivera <sam@example.com>"
        self.assertEqual(self.check_commit(commit(f"Change\n\n{line}\n", [line]))[1], [])


class GitTests(unittest.TestCase):
    """Read real commits from a throwaway git repository."""

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, capture_output=True, text=True, check=True
        ).stdout.strip()

    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.repo = self._dir.name
        self.git("init", "--quiet")
        self.git("config", "user.name", "Test Person")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.git("commit", "--quiet", "--allow-empty", "-m", "Base")
        self.base = self.git("rev-parse", "HEAD")

    def tearDown(self):
        self._dir.cleanup()

    def test_read_commits(self):
        self.git(
            "commit", "--quiet", "--allow-empty", "-m", "First\n\nAssisted-by: Claude Opus 5.5"
        )
        self.git("commit", "--quiet", "--allow-empty", "-m", "Second | with a pipe")
        head = self.git("rev-parse", "HEAD")
        old = os.getcwd()
        os.chdir(self.repo)
        try:
            commits = cc.read_commits(self.base, head)
        finally:
            os.chdir(old)
        self.assertEqual([c.subject for c in commits], ["Second | with a pipe", "First"])
        self.assertEqual(commits[1].trailers, ["Assisted-by: Claude Opus 5.5"])
        self.assertEqual(commits[0].trailers, [])


if __name__ == "__main__":
    unittest.main()
