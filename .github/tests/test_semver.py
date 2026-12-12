"""Tests for .github/scripts/semver.py, FireHub's strict SemVer rules."""

import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "semver.py"
_spec = importlib.util.spec_from_file_location("firehub_semver", SCRIPT)
semver = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = semver  # Needed by dataclasses.
_spec.loader.exec_module(semver)
V = semver.Version.parse


def release(tag, published_at="2027-01-01T00:00:00Z", prerelease=None, draft=False):
    if prerelease is None:
        prerelease = "-" in tag.split("+")[0]
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease, "published_at": published_at}


def pull(merged_at="2027-02-01T00:00:00Z", labels=()):
    return {"number": 1, "merged_at": merged_at, "labels": list(labels)}


class ParseTests(unittest.TestCase):
    def test_valid_tags(self):
        for tag in [
            "v0.0.0",
            "v0.1.0",
            "v1.2.3",
            "v10.20.30",
            "v1.0.0-alpha",
            "v1.0.0-alpha.1",
            "v1.0.0-0.3.7",
            "v1.0.0-x.7.z.92",
            "v1.0.0-x-y-z.--",
            "v1.0.0+20130313144700",
            "v1.0.0-beta+exp.sha.5114f85",
            "v1.0.0+21AF26D3----117B344092BD",
        ]:
            with self.subTest(tag=tag):
                self.assertEqual(str(V(tag)), tag)

    def test_invalid_tags(self):
        for tag in [
            "1.2.3",  # FireHub tags need the "v"
            "v1.2",
            "v1.2.3.4",
            "v01.2.3",
            "v1.02.3",
            "v1.2.03",
            "v1.2.3-",
            "v1.2.3-01",
            "v1.2.3-alpha..1",
            "v1.2.3+",
            "v1.2.3+build..1",
            "v1.2.3-alpha_beta",
            "V1.2.3",
            "v-1.2.3",
            "latest",
            "",
        ]:
            with self.subTest(tag=tag), self.assertRaises(semver.VersionError):
                V(tag)


class PrecedenceTests(unittest.TestCase):
    def test_spec_example_order(self):
        # The example list from SemVer 2.0.0 section 11.
        ordered = [
            "v1.0.0-alpha",
            "v1.0.0-alpha.1",
            "v1.0.0-alpha.beta",
            "v1.0.0-beta",
            "v1.0.0-beta.2",
            "v1.0.0-beta.11",
            "v1.0.0-rc.1",
            "v1.0.0",
            "v1.0.1",
            "v1.1.0",
            "v2.0.0",
        ]
        versions = [V(tag) for tag in ordered]
        for lower, higher in zip(versions, versions[1:], strict=False):
            with self.subTest(lower=str(lower), higher=str(higher)):
                self.assertLess(lower, higher)

    def test_build_metadata_is_ignored(self):
        self.assertEqual(V("v1.0.0+a"), V("v1.0.0+b"))
        self.assertFalse(V("v1.0.0+a") < V("v1.0.0"))


class BumpTests(unittest.TestCase):
    def test_bumps_after_1_0(self):
        self.assertEqual(str(V("v1.2.3").bump("patch")), "v1.2.4")
        self.assertEqual(str(V("v1.2.3").bump("minor")), "v1.3.0")
        self.assertEqual(str(V("v1.2.3").bump("major")), "v2.0.0")

    def test_breaking_change_before_1_0_raises_minor(self):
        self.assertEqual(str(V("v0.4.2").bump("major")), "v0.5.0")
        self.assertEqual(str(V("v0.4.2").bump("minor")), "v0.5.0")
        self.assertEqual(str(V("v0.4.2").bump("patch")), "v0.4.3")


class NextVersionTests(unittest.TestCase):
    def test_first_release_is_0_1_0(self):
        for labels in [[], ["semver: patch"], ["semver: minor"], ["semver: major"]]:
            with self.subTest(labels=labels):
                result = semver.next_version([], [pull(labels=labels)])
                self.assertEqual(result["version"], "v0.1.0")
                self.assertEqual(result["previous"], "")

    def test_first_release_after_a_pre_release(self):
        result = semver.next_version([release("v0.1.0-rc.1")], [pull()])
        self.assertEqual(result["version"], "v0.1.0")
        result = semver.next_version([release("v0.2.0-beta.1")], [pull()])
        self.assertEqual(result["version"], "v0.2.0")

    def test_unlabelled_pull_counts_as_patch(self):
        result = semver.next_version([release("v0.1.0")], [pull()])
        self.assertEqual(result["version"], "v0.1.1")

    def test_largest_label_wins(self):
        pulls = [pull(labels=["semver: patch"]), pull(labels=["bug", "semver: minor"])]
        self.assertEqual(semver.next_version([release("v1.4.2")], pulls)["version"], "v1.5.0")
        pulls.append(pull(labels=["semver: major"]))
        self.assertEqual(semver.next_version([release("v1.4.2")], pulls)["version"], "v2.0.0")

    def test_only_pulls_merged_since_the_release_count(self):
        releases = [release("v1.0.0", published_at="2027-03-01T00:00:00Z")]
        pulls = [
            pull("2027-02-01T00:00:00Z", ["semver: major"]),
            pull("2027-03-02T00:00:00Z", ["semver: patch"]),
        ]
        self.assertEqual(semver.next_version(releases, pulls)["version"], "v1.0.1")

    def test_nothing_merged(self):
        result = semver.next_version([release("v1.0.0", published_at="2027-03-01T00:00:00Z")], [])
        self.assertEqual(result["version"], "")

    def test_base_is_highest_stable_release_not_newest(self):
        releases = [
            release("v1.0.5", published_at="2027-04-01T00:00:00Z"),  # a backport
            release("v1.1.0", published_at="2027-03-01T00:00:00Z"),
        ]
        pulls = [pull("2027-05-01T00:00:00Z")]
        self.assertEqual(semver.next_version(releases, pulls)["version"], "v1.1.1")

    def test_pre_release_ahead_is_finished(self):
        releases = [
            release("v0.2.0", published_at="2027-01-01T00:00:00Z"),
            release("v0.3.0-rc.1", published_at="2027-02-01T00:00:00Z"),
        ]
        result = semver.next_version(releases, [pull("2027-03-01T00:00:00Z")])
        self.assertEqual(result["version"], "v0.3.0")

    def test_drafts_are_ignored(self):
        releases = [release("not-a-version", draft=True), release("v0.1.0")]
        self.assertEqual(semver.next_version(releases, [pull()])["version"], "v0.1.1")

    def test_bad_published_tag_fails(self):
        with self.assertRaises(semver.VersionError):
            semver.next_version([release("release-1")], [pull()])


class CheckReleaseTests(unittest.TestCase):
    def test_good_release(self):
        semver.check_release("v0.2.0", False, [release("v0.1.0"), release("v0.2.0")])

    def test_must_be_higher_than_all_others(self):
        with self.assertRaises(semver.VersionError):
            semver.check_release("v0.1.5", False, [release("v0.2.0"), release("v0.1.5")])
        with self.assertRaises(semver.VersionError):
            semver.check_release("v0.2.0+build.2", False, [release("v0.2.0+build.1")])

    def test_pre_release_flag_must_match(self):
        with self.assertRaises(semver.VersionError):
            semver.check_release("v1.0.0-rc.1", False, [])
        with self.assertRaises(semver.VersionError):
            semver.check_release("v1.0.0", True, [])
        semver.check_release("v1.0.0-rc.1", True, [release("v0.9.0")])

    def test_invalid_tag(self):
        with self.assertRaises(semver.VersionError):
            semver.check_release("v1.0", False, [])


class CheckLabelsTests(unittest.TestCase):
    def test_exactly_one(self):
        semver.check_labels(["bug", "semver: patch"])
        for labels in [[], ["bug"], ["semver: patch", "semver: minor"], ["semver: huge"]]:
            with self.subTest(labels=labels), self.assertRaises(semver.VersionError):
                semver.check_labels(labels)


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self._count = 0

    def write_lines(self, items):
        self._count += 1
        path = pathlib.Path(self._dir.name) / f"{self._count}.jsonl"
        path.write_text("".join(json.dumps(item) + "\n" for item in items), encoding="utf-8")
        return str(path)

    def test_next(self):
        releases = self.write_lines([release("v0.1.0")])
        pulls = self.write_lines([pull(labels=["semver: minor"])])
        self.assertEqual(semver.main(["next", "--releases", releases, "--pulls", pulls]), 0)

    def test_check_release_and_labels(self):
        releases = self.write_lines([release("v0.1.0")])
        args = ["check-release", "--tag", "v0.0.9", "--prerelease", "false", "--releases", releases]
        self.assertEqual(semver.main(args), 1)
        self.assertEqual(semver.main(["check-labels", "--labels", '["semver: minor"]']), 0)
        self.assertEqual(semver.main(["check-labels", "--labels", "[]"]), 1)


if __name__ == "__main__":
    unittest.main()
