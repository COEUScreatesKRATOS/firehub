"""Check a pull request against FireHub's contributing rules.

Run by the "Contribution checks" workflow on every pull request. It checks:

1. The pull request description fills in the template's Summary.
2. Every item in the template's Checklist is ticked. The Contributor License
   Agreement item is not checked yet, while the way to sign the CLA is being
   decided.
3. The Assisted-by rule in CONTRIBUTING.md: if an AI tool helped with a
   commit, that commit needs an "Assisted-by: <tool and model>" trailer.
   A check can't know whether AI helped, so it fails only on clear signs:
   - an Assisted-by line that is empty, still a placeholder, misspelled, or
     not in the commit message's last paragraph (where git reads trailers)
   - a commit whose Co-authored-by line names an AI tool but has no
     Assisted-by trailer
   - a Summary that says an AI tool helped when no commit has the trailer

Inputs come from environment variables: PR_BODY (the description), and
BASE_SHA and HEAD_SHA (the commits to check). Everything in them is written by
the contributor, so it is only read and never run.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field

# Names of AI coding tools. In a Co-authored-by line any of these counts.
AI_CO_AUTHOR = re.compile(
    r"\b(claude|anthropic|copilot|chatgpt|openai|gpt-?\d|codex|gemini|cursor|devin|aider"
    r"|windsurf|tabnine|codeium|codewhisperer|amazon q|grok|deepseek)\b",
    re.IGNORECASE,
)
# Words that say AI helped, when they appear in the Summary. Tool names that
# are also everyday words (such as "cursor") are left out to avoid false alarms.
AI_PHRASE = re.compile(
    r"\b(claude|copilot|chatgpt|openai|gpt-?\d|codex|gemini|devin|aider|windsurf|tabnine"
    r"|codeium|codewhisperer|deepseek|ai[- ]assisted|ai[- ]generated|llms?"
    r"|with (the help of )?(an )?ai|ai (tool|agent|assistant|model)s?)\b",
    re.IGNORECASE,
)
ASSISTED_BY = re.compile(r"^assisted-by:(.*)$", re.IGNORECASE)
MISSPELLED_ASSISTED_BY = re.compile(r"^\s*(assisted[ _]by|assisted-by\s+)\s*:", re.IGNORECASE)
CO_AUTHOR = re.compile(r"^co-authored-by:(.*)$", re.IGNORECASE)
CHECKBOX = re.compile(r"^\s*[-*]\s+\[(?P<mark>[ xX])\]\s+(?P<text>.+)$")
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
CLA_ITEM = re.compile(r"contributor license agreement", re.IGNORECASE)


@dataclass
class Commit:
    sha: str
    subject: str
    message: str
    trailers: list[str]

    @property
    def short(self) -> str:
        return self.sha[:7]


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)


def section(body: str, heading: str) -> str | None:
    """Return the text under '## heading' up to the next '## ', or None."""
    match = re.search(
        rf"^##\s+{re.escape(heading)}\s*$(?P<text>.*?)(?=^##\s|\Z)",
        body,
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    return match["text"] if match else None


def check_summary(body: str, report: Report) -> str:
    summary = section(body, "Summary")
    if summary is None:
        report.errors.append(
            "The description has no '## Summary' section. Please use the pull request template."
        )
        return ""
    text = HTML_COMMENT.sub("", summary).strip()
    if len(text) < 20:
        report.errors.append("The Summary is empty. Say what changed and why in a few sentences.")
    return text


def check_checklist(body: str, report: Report) -> None:
    checklist = section(body, "Checklist")
    if checklist is None:
        report.errors.append(
            "The description has no '## Checklist' section. Please use the pull request template."
        )
        return
    items = [m for m in map(CHECKBOX.match, checklist.splitlines()) if m]
    if not items:
        report.errors.append("The Checklist has no items. Please use the pull request template.")
        return
    for item in items:
        text = item["text"].strip()
        if CLA_ITEM.search(text):
            report.notices.append(
                "The CLA checklist item isn't checked yet, while the way to sign the CLA is "
                "being decided."
            )
            continue
        if item["mark"] == " ":
            report.errors.append(f"Checklist item not ticked: {text}")


def check_commit(commit: Commit, report: Report) -> bool:
    """Check one commit's AI disclosure. Return True if it has a valid Assisted-by."""
    where = f"Commit {commit.short} ({commit.subject})"
    assisted = [m[1].strip() for m in map(ASSISTED_BY.match, commit.trailers) if m]
    has_valid = False
    for value in assisted:
        if not value or "<" in value or ">" in value:
            report.errors.append(
                f"{where} has an Assisted-by trailer with no tool and model, for example "
                "'Assisted-by: Claude Opus 5.5'."
            )
        else:
            has_valid = True

    for line in commit.message.splitlines():
        if MISSPELLED_ASSISTED_BY.match(line):
            report.errors.append(
                f"{where} has '{line.strip()}'. Write the trailer as "
                "'Assisted-by: <tool and model>'."
            )
        elif ASSISTED_BY.match(line.strip()) and line.strip() not in commit.trailers:
            report.errors.append(
                f"{where} has an Assisted-by line that git doesn't read as a trailer. Put it in "
                "the last paragraph of the commit message, with a blank line before it."
            )

    ai_co_authors = [
        m[1].strip()
        for m in map(CO_AUTHOR.match, commit.trailers)
        if m and AI_CO_AUTHOR.search(m[1])
    ]
    if ai_co_authors and not assisted:
        report.errors.append(
            f"{where} lists an AI tool as co-author ({ai_co_authors[0]}) but has no "
            "Assisted-by trailer. Add 'Assisted-by: <tool and model>' to the commit message."
        )
    return has_valid


def check(body: str, commits: list[Commit]) -> Report:
    report = Report()
    summary = check_summary(body, report)
    check_checklist(body, report)

    any_assisted = False
    for commit in commits:
        any_assisted = check_commit(commit, report) or any_assisted

    if not any_assisted:
        match = AI_PHRASE.search(summary)
        if match:
            report.errors.append(
                f"The Summary mentions '{match[0]}', which suggests an AI tool helped, but no "
                "commit has an Assisted-by trailer. Add 'Assisted-by: <tool and model>' to each "
                "commit AI helped with. If no AI tool helped, reword the Summary."
            )
    return report


def read_commits(base: str, head: str) -> list[Commit]:
    """Read the pull request's commits (merge commits are skipped)."""
    fields = "%H%x1f%s%x1f%(trailers:unfold,only)%x1f%B%x1e"
    output = subprocess.run(
        ["git", "log", "--no-merges", f"--format={fields}", f"{base}..{head}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    commits = []
    for record in output.split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) != 4:
            continue
        sha, subject, trailers, message = parts
        commits.append(
            Commit(
                sha=sha,
                subject=subject,
                message=message,
                trailers=[line.strip() for line in trailers.splitlines() if line.strip()],
            )
        )
    return commits


def write_summary(report: Report, commits: list[Commit]) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    lines = ["## Contribution checks", ""]
    lines.append("All checks passed." if not report.errors else "Some checks need attention:")
    lines += [f"- {error}" for error in report.errors]
    lines += ["", "| Commit | Assisted-by |", "| --- | --- |"]
    for commit in commits:
        values = [m[1].strip() for m in map(ASSISTED_BY.match, commit.trailers) if m]
        lines.append(f"| `{commit.short}` | {', '.join(values).replace('|', '/') or 'none'} |")
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main() -> int:
    body = os.environ.get("PR_BODY", "").replace("\r\n", "\n")
    commits = read_commits(os.environ["BASE_SHA"], os.environ["HEAD_SHA"])
    report = check(body, commits)
    for notice in report.notices:
        print(f"::notice::{notice}")
    for error in report.errors:
        print(f"::error::{error}")
    write_summary(report, commits)
    print(f"Checked {len(commits)} commit(s): {len(report.errors)} problem(s).")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
