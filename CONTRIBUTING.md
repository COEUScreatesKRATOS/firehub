# Contributing to FireHub

FireHub is built by firefighters, for firefighters. Whether you write code, test on the apparatus floor, or just know how things really work on shift, your help is welcome.

## Ways to help

- **Report a bug** — open an issue with what happened, what you expected, and steps to reproduce it.
- **Suggest a feature** — open an issue describing the problem it solves on the job, not just the solution.
- **Improve the docs** — typos, unclear steps, and missing explanations all count.
- **Submit code** — see the workflow below.

## Before you contribute

### Sign the Contributor License Agreement

All contributions require a signed [Contributor License Agreement](CLA.md). Please read it before you open your first pull request. You only need to sign once, and it covers all your future contributions.

### Check with your employer

If you work for a fire department, city, county, or other agency, your employer may own work you create on duty or with its equipment. Get permission before contributing anything you built on the job.

### Never share sensitive data

FireHub is public. Do not put any of the following in issues, pull requests, commits, screenshots, or test data:

- Patient information or EMS records (including anything covered by HIPAA)
- Real incident reports, addresses tied to incidents, or CAD/dispatch data
- Names or personal details of crew members or the public
- Passwords, API keys, radio codes, or other credentials

Use made-up sample data instead. If you accidentally publish something sensitive, contact the maintainer right away — don't just delete it, as it remains in the repository history.

## AI tools and agents

AI coding tools are welcome. Whatever tools you use, **you** are the contributor: you sign the CLA, and you answer for every line you submit.

- **Understand it.** Don't submit code you can't explain or haven't tested yourself.
- **Say so.** If an AI tool helped with a commit in any way, add a trailer to that commit's message that names the tool and model, for example `Assisted-by: Claude Opus 5.5`. This is required, and pull requests without it will not be merged. If AI produced a significant part of your change, also mention it in the pull request.
- **Check for copied code.** AI tools sometimes reproduce code from other projects. If you spot any, identify its source and license in the pull request.
- **Check your tool's terms.** Make sure they allow you to contribute its output under the AGPLv3.
- **Keep sensitive data out of AI tools.** The rules under "Never share sensitive data" apply to anything you paste into an AI tool, too.
- **No unattended agents.** An AI agent can prepare a change, but a person must review it before it is submitted. Pull requests must come from a person, or from a bot account whose profile names the person or organization responsible for it. Pull requests from agents with no responsible human will be closed.

## Workflow

1. Fork the repository and create a branch from `main` (for example, `fix/hydrant-map-crash`).
2. Make your changes in small, focused commits with clear messages.
3. Add or update tests where it makes sense.
4. Open a pull request that explains **what** changed and **why**.
5. Fill in the pull request checklist and make sure all checks pass.
6. A maintainer will review it. Expect questions — it's part of the process.

## Safety-critical changes

Some FireHub features may be used during live operations. If your change affects anything a crew could rely on in an emergency (for example, maps, dispatch information, checklists, or calculations), say so at the top of your pull request. If AI tools helped write the change, also describe how you tested it. These changes get extra review and testing before they are merged.

## Code of conduct

Everyone taking part in FireHub is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Questions

Open a discussion or an issue — there are no dumb questions.
