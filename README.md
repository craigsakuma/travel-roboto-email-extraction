# Travel Roboto Email Extraction

A standalone service that turns a booking confirmation email into structured itinerary
data. The planned design: a LangGraph router sends each email to flight, transportation,
lodging, and activity extractors, and Python checks every extracted value against the
email before it reaches the caller.

## Status

| Phase | State |
|---|---|
| 1. Claude Code harness | Commit gate, CI, guard hooks, and spec drift checks done; a SessionStart hook planned |
| 2. Extraction core | Booking schemas and the grounding check merged; model factory planned; extraction graph next |
| 3–6. Evaluation, service, delivery, prompt comparison | Designed in the overview spec, not started |

## Where to look

| What | Where |
|---|---|
| Product scope and decisions (D1–D9) | [Overview spec](docs/superpowers/specs/2026-12-03-email-extraction-design.md) |
| How the repo is built with Claude Code (H1–H10) | [Harness spec](docs/superpowers/specs/2026-12-03-harness-design.md) |
| Extraction core: fields, grounding, graph (C1–C9) | [Extraction core spec](docs/superpowers/specs/2026-12-03-extraction-core-design.md) |
| One plan per issue | [`docs/superpowers/plans/`](docs/superpowers/plans/) |
| The harness itself | [`CLAUDE.md`](CLAUDE.md), [`.claude/`](.claude/) (settings, hooks, skills, rules), [`.pre-commit-config.yaml`](.pre-commit-config.yaml), [`.github/workflows/`](.github/workflows/) |
| A worked example, issue to merge | [PR #7](https://github.com/craigsakuma/travel-roboto-email-extraction/pull/7): booking schemas and the grounding check, with its review notes |

## How work happens here

Each change starts as a YouTrack issue and gets its own branch. An epic's first issue
writes the epic's spec, and each issue then gets a plan, is built test-first, and lands
through a reviewed PR. Every commit is a human review checkpoint: Claude Code must ask
before it commits, and hooks stop it from skipping the checks.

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
