# Travel Roboto Email Extraction

A standalone service that turns a booking confirmation email into structured itinerary
data. A LangGraph coordinator routes each email to flight, transportation, lodging, and
activity extractors, and Python validates and assembles the result.

**Status:** design in draft; implementation in progress.

## Docs

- [Service design](docs/superpowers/specs/2026-12-03-email-extraction-design.md): scope,
  architecture, evaluation, and the dev → staging → prod promotion path.
- [Harness design](docs/superpowers/specs/2026-12-03-harness-design.md): how this repo is
  built with Claude Code, including review checkpoints, enforcement, and secrets handling.

## Setup

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
uv run pytest -m "not slow"
```

The git hooks run lint, formatting, a secret scan, and the fast tests before each commit,
and check the commit message format. CI runs the same pre-commit checks (all but the
commit message check) on every pull request, and `main` only accepts a merge once they
pass.

## How work happens here

Each change starts as a YouTrack issue, gets a spec and a plan, is built test-first, and
lands through a reviewed PR. Every commit is a human review checkpoint.
