"""Checks on FireHub's repository files.

These protect the files that every contributor relies on: the license, the
community documents and the pull request template.
"""

import re
import unittest

from helpers import REPO_ROOT, load_yaml, tracked_files

REQUIRED_FILES = [
    "README.md",
    "LICENSE",
    "CLA.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "AGENTS.md",
]

# File names that usually hold credentials and should never be committed.
SECRET_FILE = re.compile(
    r"(^|/)(\.env(\..+)?|id_(rsa|dsa|ecdsa|ed25519)|.+\.(pem|key|p12|pfx|keystore|jks))$"
)
ALLOWED_SECRET_LOOKALIKES = {".env.example", ".env.sample"}


class RepositoryFileTests(unittest.TestCase):
    def test_required_files_exist(self):
        for name in REQUIRED_FILES:
            with self.subTest(file=name):
                self.assertTrue((REPO_ROOT / name).is_file(), f"{name} is missing")

    def test_license_is_agplv3(self):
        text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", text)
        self.assertIn("Version 3", text)

    def test_no_credential_files(self):
        for path in tracked_files():
            name = str(path.relative_to(REPO_ROOT))
            if path.name in ALLOWED_SECRET_LOOKALIKES:
                continue
            with self.subTest(file=name):
                self.assertIsNone(
                    SECRET_FILE.search(name),
                    f"{name} looks like a credentials file and should not be committed",
                )

    def test_pull_request_template_has_sections(self):
        template = REPO_ROOT / ".github" / "pull_request_template.md"
        if not template.is_file():
            self.skipTest("No pull request template yet")
        text = template.read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^## Summary\s*$", "The template needs a '## Summary' section")
        self.assertRegex(
            text, r"(?m)^## Checklist\s*$", "The template needs a '## Checklist' section"
        )
        self.assertRegex(text, r"(?m)^- \[ \] ", "The template's checklist needs '- [ ]' items")
        self.assertIn(
            "Assisted-by", text, "The template must remind contributors about Assisted-by"
        )


if __name__ == "__main__":
    unittest.main()


class DependabotTests(unittest.TestCase):
    """Dependabot must cover every kind of dependency the repository has."""

    def setUp(self):
        path = REPO_ROOT / ".github" / "dependabot.yml"
        if not path.exists():
            self.skipTest("no Dependabot config")
        self.config = load_yaml(path)
        self.ecosystems = {u["package-ecosystem"] for u in self.config["updates"]}

    def test_version(self):
        self.assertEqual(self.config["version"], 2)

    def test_covers_each_ecosystem(self):
        expected = {"github-actions"}
        if (REPO_ROOT / "requirements-dev.txt").exists():
            expected.add("pip")
        if (REPO_ROOT / "package.json").exists():
            expected.add("npm")
        self.assertLessEqual(expected, self.ecosystems)

    def test_updates_wait_before_offering_new_versions(self):
        for update in self.config["updates"]:
            with self.subTest(ecosystem=update["package-ecosystem"]):
                self.assertGreaterEqual(update.get("cooldown", {}).get("default-days", 0), 1)
