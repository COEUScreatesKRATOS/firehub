"""Shared helpers for FireHub's repository tests.

These tests use only the Python standard library. YAML is read with PyYAML
when it is installed, and otherwise with the `yq` command that GitHub's Ubuntu
runners provide, so no packages need to be installed to run them.
"""

import json
import pathlib
import shutil
import subprocess

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def tracked_files(*patterns):
    """Return the files git tracks that match the given patterns."""
    result = subprocess.run(
        ["git", "ls-files", "-z", "--", *patterns],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [REPO_ROOT / name for name in result.stdout.split("\0") if name]


def load_yaml(path):
    """Read a YAML file into Python objects."""
    try:
        import yaml  # PyYAML, if available.
    except ImportError:
        yaml = None
    if yaml is not None:
        with open(path, encoding="utf-8") as handle:
            return yaml.safe_load(handle)
    if shutil.which("yq") is None:
        raise RuntimeError("Reading YAML needs PyYAML or the yq command")
    # GitHub's runners have mikefarah's yq ("-o=json" prints JSON). The
    # Python yq wrapper around jq prints JSON by default and has no "-o".
    version = subprocess.run(["yq", "--version"], capture_output=True, text=True).stdout
    command = ["yq", "-o=json", "."] if "mikefarah" in version else ["yq", "."]
    result = subprocess.run(
        [*command, str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def workflow_triggers(workflow):
    """Return a workflow's `on:` section as a dict.

    PyYAML reads the bare key `on` as the boolean True (YAML 1.1), while yq
    keeps it as the string "on", so both are accepted here.
    """
    triggers = workflow.get("on", workflow.get(True))
    if isinstance(triggers, str):
        return {triggers: None}
    if isinstance(triggers, list):
        return {name: None for name in triggers}
    return triggers or {}
