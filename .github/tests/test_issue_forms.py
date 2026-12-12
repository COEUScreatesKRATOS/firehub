"""Structure checks for FireHub's GitHub issue forms.

The CI job already checks that each form has a name, description and body.
These tests go further and check each field, so a broken form is caught here
and not when someone tries to open an issue.
"""

import re
import unittest

from helpers import REPO_ROOT, load_yaml, tracked_files

FIELD_TYPES = {"markdown", "textarea", "input", "dropdown", "checkboxes"}
FIELD_ID = re.compile(r"^[A-Za-z0-9_-]+$")


def issue_forms():
    files = tracked_files(".github/ISSUE_TEMPLATE/*.yml", ".github/ISSUE_TEMPLATE/*.yaml")
    return [path for path in files if path.stem != "config"]


class IssueFormTests(unittest.TestCase):
    def setUp(self):
        self.forms = issue_forms()
        if not self.forms:
            self.skipTest("No issue forms in .github/ISSUE_TEMPLATE")

    def test_fields(self):
        for path in self.forms:
            form = load_yaml(path)
            name = path.relative_to(REPO_ROOT)
            seen_ids = set()
            for index, field in enumerate(form.get("body") or [], 1):
                where = f"{name} field {index}"
                with self.subTest(field=where):
                    field_type = field.get("type")
                    self.assertIn(
                        field_type, FIELD_TYPES, f"{where} has unknown type '{field_type}'"
                    )
                    attributes = field.get("attributes") or {}
                    if field_type == "markdown":
                        self.assertTrue(
                            attributes.get("value"), f"{where} is markdown with no 'value'"
                        )
                    else:
                        self.assertTrue(attributes.get("label"), f"{where} has no 'label'")
                    if field_type in {"dropdown", "checkboxes"}:
                        self.assertTrue(attributes.get("options"), f"{where} has no 'options'")
                    field_id = field.get("id")
                    if field_id is not None:
                        self.assertRegex(str(field_id), FIELD_ID, f"{where} has an invalid id")
                        self.assertNotIn(field_id, seen_ids, f"{where} repeats id '{field_id}'")
                        seen_ids.add(field_id)

    def test_chooser_config(self):
        paths = tracked_files(
            ".github/ISSUE_TEMPLATE/config.yml", ".github/ISSUE_TEMPLATE/config.yaml"
        )
        for path in paths:
            config = load_yaml(path)
            with self.subTest(config=str(path.relative_to(REPO_ROOT))):
                if "blank_issues_enabled" in config:
                    self.assertIsInstance(config["blank_issues_enabled"], bool)
                for link in config.get("contact_links") or []:
                    self.assertTrue(link.get("name") and link.get("url") and link.get("about"))
                    self.assertTrue(str(link["url"]).startswith("https://"))


if __name__ == "__main__":
    unittest.main()
