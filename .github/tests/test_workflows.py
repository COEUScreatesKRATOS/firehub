"""Safety rules for FireHub's GitHub Actions workflows.

FireHub is public and takes pull requests from forks, so every workflow must
follow these rules. Each failure message says which file and job broke a rule.
"""

import re
import unittest

from helpers import REPO_ROOT, load_yaml, tracked_files, workflow_triggers

FULL_SHA = re.compile(r"@[0-9a-f]{40}$")

# Values that anyone opening a pull request, issue or comment can set. Putting
# them straight into a shell script with ${{ }} lets that person run commands.
UNTRUSTED_EXPRESSION = re.compile(
    r"\$\{\{[^}]*("
    r"github\.event\.(pull_request|issue|comment|review|review_comment|discussion)\.(title|body|head\.ref|head\.label)"
    r"|github\.event\.(comment|review|review_comment)\.body"
    r"|github\.event\.workflow_run\.(head_branch|display_title|head_commit)"
    r"|github\.event\.head_commit\.(message|author)"
    r"|github\.head_ref"
    r")"
)


def load_workflows():
    files = tracked_files(".github/workflows/*.yml", ".github/workflows/*.yaml")
    return [(path.relative_to(REPO_ROOT), load_yaml(path)) for path in files]


def steps_of(workflow):
    for job_id, job in (workflow.get("jobs") or {}).items():
        for step in job.get("steps") or []:
            yield job_id, step


class WorkflowSafetyTests(unittest.TestCase):
    def setUp(self):
        self.workflows = load_workflows()
        if not self.workflows:
            self.skipTest("No workflows in .github/workflows")

    def test_every_workflow_sets_permissions(self):
        for path, workflow in self.workflows:
            with self.subTest(workflow=str(path)):
                self.assertIn(
                    "permissions",
                    workflow,
                    f"{path} must set top-level 'permissions' (use 'contents: read' or '{{}}')",
                )

    def test_no_pull_request_target(self):
        for path, workflow in self.workflows:
            with self.subTest(workflow=str(path)):
                self.assertNotIn(
                    "pull_request_target",
                    workflow_triggers(workflow),
                    f"{path} uses pull_request_target, which runs with write access on "
                    "pull requests from forks. Use pull_request instead.",
                )

    def test_actions_are_pinned_to_full_commit_sha(self):
        for path, workflow in self.workflows:
            for job_id, step in steps_of(workflow):
                uses = step.get("uses")
                if not uses or uses.startswith(("./", "docker://")):
                    continue
                with self.subTest(workflow=str(path), job=job_id, uses=uses):
                    self.assertRegex(
                        uses,
                        FULL_SHA,
                        f"{path} job '{job_id}' uses '{uses}'. Pin it to a full commit SHA.",
                    )

    def test_checkout_does_not_keep_credentials(self):
        for path, workflow in self.workflows:
            for job_id, step in steps_of(workflow):
                if not str(step.get("uses", "")).startswith("actions/checkout@"):
                    continue
                with self.subTest(workflow=str(path), job=job_id):
                    self.assertIs(
                        (step.get("with") or {}).get("persist-credentials"),
                        False,
                        f"{path} job '{job_id}' must check out with 'persist-credentials: false'",
                    )

    def test_jobs_have_timeouts(self):
        for path, workflow in self.workflows:
            for job_id, job in (workflow.get("jobs") or {}).items():
                with self.subTest(workflow=str(path), job=job_id):
                    self.assertIn(
                        "timeout-minutes",
                        job,
                        f"{path} job '{job_id}' must set 'timeout-minutes'",
                    )

    def test_no_untrusted_values_in_scripts(self):
        for path, workflow in self.workflows:
            for job_id, step in steps_of(workflow):
                script = step.get("run")
                if not script:
                    continue
                with self.subTest(workflow=str(path), job=job_id, step=step.get("name", "")):
                    match = UNTRUSTED_EXPRESSION.search(script)
                    self.assertIsNone(
                        match,
                        f"{path} job '{job_id}' puts '{match.group(0) if match else ''}' straight "
                        "into a script. Pass it through 'env:' instead.",
                    )

    def test_workflow_run_jobs_only_act_on_this_repository(self):
        # A workflow_run workflow gets a write token even when the run that
        # triggered it came from a fork, so its first jobs must check where
        # that run came from.
        for path, workflow in self.workflows:
            if "workflow_run" not in workflow_triggers(workflow):
                continue
            for job_id, job in (workflow.get("jobs") or {}).items():
                if job.get("needs"):
                    continue
                with self.subTest(workflow=str(path), job=job_id):
                    self.assertIn(
                        "github.event.workflow_run.head_repository.full_name",
                        str(job.get("if", "")),
                        f"{path} job '{job_id}' must only run for workflow runs "
                        "from this repository",
                    )


class SelfTest(unittest.TestCase):
    """Make sure the injection check catches what it should."""

    def test_untrusted_expression_pattern(self):
        self.assertIsNotNone(
            UNTRUSTED_EXPRESSION.search('echo "${{ github.event.pull_request.title }}"')
        )
        self.assertIsNotNone(UNTRUSTED_EXPRESSION.search("git checkout ${{ github.head_ref }}"))
        self.assertIsNone(UNTRUSTED_EXPRESSION.search('echo "$PR_TITLE"'))
        self.assertIsNone(
            UNTRUSTED_EXPRESSION.search("echo ${{ github.event.pull_request.number }}")
        )


if __name__ == "__main__":
    unittest.main()
