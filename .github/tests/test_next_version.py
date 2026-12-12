"""Tests for .github/scripts/next_version.py, which picks release versions."""

import importlib.util
import pathlib
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "next_version.py"
_spec = importlib.util.spec_from_file_location("next_version", SCRIPT)
next_version_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(next_version_module)
next_version = next_version_module.next_version


class NextVersionTests(unittest.TestCase):
    def test_first_release(self):
        self.assertEqual(next_version(""), "v0.1.0")
        self.assertEqual(next_version("  "), "v0.1.0")

    def test_raises_minor_and_resets_patch(self):
        self.assertEqual(next_version("v0.1.0"), "v0.2.0")
        self.assertEqual(next_version("v0.9.4"), "v0.10.0")
        self.assertEqual(next_version("v1.2.5"), "v1.3.0")

    def test_accepts_tag_without_v(self):
        self.assertEqual(next_version("2.0.0"), "v2.1.0")

    def test_rejects_tags_that_are_not_versions(self):
        for tag in ["latest", "v1.2", "v1.2.3-rc.1", "v01.2.3", "release-1"]:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                next_version(tag)

    def test_command_line(self):
        self.assertEqual(next_version_module.main(["next_version.py"]), 0)
        self.assertEqual(next_version_module.main(["next_version.py", "nope"]), 1)


if __name__ == "__main__":
    unittest.main()
