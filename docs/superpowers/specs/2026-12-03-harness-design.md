# Development Harness: Design

**Date:** 2026-12-03
**Status:** Draft

## Purpose

How this repo is built with Claude Code: what Claude is told, what is enforced no matter
what Claude decides, and where a human reviews the work. The product design is in
`2026-12-03-email-extraction-design.md`.

**Principles:**

- **Guidance vs. enforcement.** CLAUDE.md, rules, and skills are guidance: Claude reads
  them and may decide one doesn't apply. Anything that must always (or never) happen is
  enforced by permission rules, hooks, git hooks, or CI.
- **A plan before code.** Every change starts from an issue and a written spec or plan.
- **Humans review what the AI produces.** Every commit and every PR has a human checkpoint.
- **Add rules in response to observed failures, not imagined ones.** The harness starts
  small and grows only when a failure shows it needs to.

**Sources (checked 2026-12-03):** the Claude Code docs at code.claude.com (best practices,
memory, settings reference, MCP) and the Claude Code changelog through v2.1.335.

## Decisions

### H1. Superpowers as the workflow backbone, kept lean

**The workflow for every issue:**

1. `/kickoff-issue EXT-12`: branch, YouTrack status, check the issue still matches the
   code, find the spec (H4).
2. An epic's first issue writes the epic's spec with Superpowers brainstorming (H10). The
   epic's other issues start from that spec and go straight to a plan.
3. Superpowers writing-plans → a task-by-task plan.
4. Superpowers subagent-driven-development, with test-driven development for each task.
5. `/open-pr`: tests, AI code review (plus a security review unless docs-only), PR with
   review notes (H4).
6. A human reviews and merges.

**Components:**

1. **Superpowers plugin:** brainstorming, writing-plans, TDD, subagent-driven execution,
   verification before completion.
2. **YouTrack MCP** in `.mcp.json`.
3. **Three project skills** (H4).
4. **A short CLAUDE.md** plus one path-scoped rules file (H5).
5. **Permission rules and hooks** (H3, H6, H8).
6. **One custom reviewer agent** for LLM-integration code, read-only (`tools: Read, Grep,
   Glob`). Planned.
7. **Built-in `/code-review` and `/security-review`**, run by `open-pr`: code review on
   every PR, security review unless the diff is docs-only (H4).

**Alternatives considered:**

- GSD: built for long autonomous sessions, and token-heavy.
- BMAD: built around multi-role agent teams, which is more than a single service needs.
- Spec Kit: the strongest option for an enterprise rollout, since it works with any coding
  agent. Worth revisiting for a multi-team setting.

**Why Superpowers:** its skills enforce the habits that matter most here: design before
code, tests before implementation, and evidence before claiming something is done.

### H2. Specs live in git; YouTrack holds status

- **YouTrack** has the what and why, priority, status, acceptance criteria, and a link to
  the spec.
- **`docs/superpowers/specs/`** has the detailed design. It's versioned and reviewed
  through PRs.
- **Each PR** references the issue, includes any spec changes, and closes the issue when
  merged.
- **Why:** issue trackers don't version their content. A spec that lives only in the
  tracker drifts away from the code.

### H3. Enforcement layers: the commit is the gate, and each check runs in one place

| Layer | What runs | What it protects |
|---|---|---|
| Git pre-commit (pre-commit framework) | ruff check + format, detect-secrets, fast tests (mocked LLM), and from phase 3 the PII scan (H8); a `commit-msg` check for a Conventional Commits subject and, on `ext-<n>-*` branches, a matching `Refs: EXT-<n>` trailer (H7) | The repo, from anyone, human or AI |
| Claude permission rules | `ask` before every `git commit` (H6); `deny` reading `.env` and secrets on the command line (H8) | Unreviewed commits; secrets entering Claude's context |
| Claude `PreToolUse` hooks | `guard_secrets.py` blocks Bash commands that touch `.env` or put secrets on the command line (H8). `guard_gates.py` blocks `git commit --no-verify` or `-n` and `-c core.hooksPath` overrides; from phase 3 it also blocks Edit/Write on `evals/golden/*.expected.json` and `evals/thresholds.yaml` | The agent "fixing" a test by changing the expected answer, or skipping the commit gate |
| Claude `SessionStart` hook (planned, EXT-5) | Adds the current branch and its YouTrack issue ID to the session context | Starting work without knowing which issue it belongs to |
| CI on PR | The same pre-commit checks, run with `pre-commit run --all-files`: lint, format, secret scan, and the fast tests. No API keys and no real-model tests (design D6). The `protect-main` ruleset requires it | The authoritative check; nobody can skip it |
| Eval gate (design D6) | Golden evals with real model calls | Prod |

**How the PreToolUse hook works:**

- It's a script registered in the committed `.claude/settings.json`.
- It reads the tool call as JSON from stdin. To block a call, it exits with code 2 and
  writes to stderr why the call was blocked and what to do instead. For example: "fix the
  code; if the expected answer is wrong, stop and tell the user."
- A `deny` rule alone would block the edit, but the hook also gives Claude that
  explanation.
- **The Bash loophole:** the agent could still change a file with a shell command like
  `sed -i`. The backstop, built in phase 3, is a CI job that fails when a PR changes
  `*.expected.json` without a `golden-update` label.

**Keep the fast tests under about 10 seconds.** If the commit gate gets slow, people start
skipping it.

**Considered: a `Stop` hook that runs tests before Claude can end its turn.** The docs
recommend this pattern for "checks pass before Claude finishes." We use the commit gate
instead: Superpowers commits after every task, so the pre-commit hook already runs the
checks at the point where work enters the repo, and running them again at every turn
would duplicate it. Revisit if Claude reports "done" while tests fail. If added, it should
check `stop_hook_active` so it doesn't re-block after a retry (Claude Code also caps
repeated blocks, configurable with `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`), and run only when
`.py` files changed.

### H4. Project skills: three, two of them started only by the user

| Skill | Purpose |
|---|---|
| `kickoff-issue` | Reads the issue, creates the branch, sets the issue to In Progress, checks the issue still matches the code, finds its spec, then hands off to Superpowers |
| `open-pr` | Runs the tests, runs code review (including spec changes against the decisions they cite, H10) and, unless the diff is docs-only, a security review, opens a PR into `main` with a "Review notes" section, then moves the issue to In Review and adds a comment. Its report drafts the merge commit description |
| `launch-dev-server` | Starts uvicorn with `nohup` so it survives Claude Code's cleanup of background processes. Claude may start it. It has nothing to run until the phase 4 FastAPI app exists |

- `kickoff-issue` and `open-pr` mark the start and end of each issue. Superpowers covers
  everything in between.
- Both have `disable-model-invocation: true`, because they create branches, PRs, and
  YouTrack updates. Only the user can start them.
- `open-pr` reviews the diff itself and treats claims in commit messages or the plan as
  statements to verify, not facts. It reports gaps that affect correctness and skips
  style: a reviewer asked to find problems always finds something.
- **Security review on every diff that isn't docs-only.** `open-pr` also runs
  `/security-review` unless every changed file is under `docs/` or is `README.md`. Its
  findings go in the same Review notes. The skip is a deny-list, so a file type nobody
  thought of (a hook config, a secrets baseline, a prompt) is reviewed by default; a
  review asked to find problems in prose only produces noise. **Why:** on EXT-8, a manual security review
  found two issues that code review missed (EXT-15, EXT-16), and the harness adds checks
  after observed failures.
- The PR's "Review notes" section records which AI review findings were fixed or
  rejected, and why. That's the record that AI suggestions get reviewed before they're
  accepted.
- **Not built yet:** `run-evals`, until the eval harness exists. Superpowers'
  writing-skills process recommends pressure-testing new skills with subagents first.
  These skills only run when the user starts them, so the first real issue is their test.

### H5. CLAUDE.md: short, and only what Claude can't see

**Shape:** about 40 lines under `# Commands`, `# Workflow`, `# Conventions`, `# Gotchas`,
following the structure in the Claude Code best-practices docs.

**What goes where:**

| Kind of instruction | Where it lives | Why |
|---|---|---|
| Commands, decisions not visible in code, misleading spots | `CLAUDE.md` | Loaded every session, so it holds only what applies to every task |
| Rules that must never be broken | Permission rules and hooks (H3) | CLAUDE.md is guidance Claude may decide doesn't apply; settings and hooks always apply |
| Rules for one area of the code | `.claude/rules/*.md` with `paths:` | Load only when Claude works in those files. `agent.md` covers untrusted email content in `src/email_extraction/**` |
| Multi-step procedures | Skills (H4) | Load only when used |
| Personal preferences | `CLAUDE.local.md` (gitignored) | Not shared with the team |

**Left out on purpose:** architecture and file layout (Claude reads the repo), model
routing for subagents, a list of the hooks (a blocked call explains itself), IMPORTANT or
ALL CAPS emphasis (current models over-apply it), and runbooks.

**How it grows:** add a line only after correcting Claude on the same thing twice. Auto
memory doesn't replace this: it's per person and per machine, so team rules still go in
CLAUDE.md. Run `/doctor` to suggest cuts and `/doctor prompt-audit` to catch instructions
that contradict each other or point at files that no longer exist. Confirm the file
loaded with `/context all`.

**Still to add once the code exists:** the verification command. The docs call the check
command "the single most useful line in your CLAUDE.md." The fast tests mock the LLM, so
they can't verify extraction. Phase 3 adds a one-email golden check, and its command goes
in CLAUDE.md.

### H6. Every commit is a human review checkpoint

- **Chose:** approve each commit. Claude shows the diff summary and the fast-test result,
  and a human approves before the commit runs.
- **Enforced by:** a `permissions.ask` rule on `Bash(git commit:*)` in
  `.claude/settings.json`, so it doesn't depend on Claude following CLAUDE.md. The
  CLAUDE.md line only says what to show at the prompt.
- **Holds in auto mode:** per the docs, even `bypassPermissions` "approves everything your
  deny and ask rules don't cover." A spoken "don't commit until I've reviewed" would be
  weaker: the classifier can lose it when the conversation is compacted.
- **Rejected:** reviewing only at the PR. It fits Superpowers' commit-per-task flow more
  smoothly, but a large PR invites approving work in bulk without reading it.
- **Cost:** one approval per Superpowers task. Acceptable, since tasks are small.
- **Subagents stage; the human commits.** Superpowers' subagent-driven-development
  commits after each task by default. Here the implementer subagents only stage their
  work. Claude then shows the staged diff, the fast-test result, and the full message,
  and commits only after the human approves. This has been the practice since EXT-8.
- **Still to verify:** the practice is guidance; the `ask` rule is the enforcement. Whether
  the rule also prompts for a commit made by a background subagent is untested. If it
  doesn't, fall back to a PreToolUse hook on `git commit`.

### H7. The repo's git conventions replace Claude Code's built-in ones

- `.claude/settings.json` sets `includeGitInstructions: false` and
  `attribution.commit: "Co-authored-by: Claude"`.
- **Why:** the memory docs say that when CLAUDE.md sets commit or PR rules, the built-in
  ones should be turned off so the two don't compete. Otherwise Claude Code's default
  `Co-Authored-By: <model>` trailer conflicts with the repo's convention.
- **Tradeoff:** this also drops the git status snapshot at session start. The SessionStart
  hook (H3, planned in EXT-5) will add back the branch and issue ID.

**Commit message format** (in CLAUDE.md, since the built-in instructions are off):

```
<type>(<scope>): <imperative summary>

<why this change was made>

- <a decision a reviewer should notice>
- <another decision>

Refs: EXT-12
Co-authored-by: Claude
```

- **Type:** `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `style`, `ci`, `perf`.
- **Subject:** 50 characters or fewer, 72 at most. One intent; the details go in the
  body.
- **Scope:** one word for the area, never the issue ID. Git's own guidance puts issue
  references in the body; a `Refs:` trailer keeps the subject readable and still links
  the commit to the issue.
- **Body:** why the change was made, then bullets a reviewer can scan. The diff already
  shows what changed; the message records what the diff can't. File paths lead a bullet
  only when a commit spans several files with separate changes.
- **`Refs:`** is required on `ext-<n>-*` issue branches, with a matching number. It's
  omitted on commits with no issue (such as this initial setup).
- **Enforcement:** the mechanical parts are checked by a `commit-msg` git hook (H3):
  subject shape, subject length (fails over 72 characters, warns over 50), and `Refs:`
  on issue branches. Wording quality is left to review.
- **Checked (EXT-3):** commits carry one `Co-authored-by: Claude` line, so the setting and
  the format don't duplicate it. The check lives in `scripts/git_hooks/check_commit_msg.py`
  and runs from `.pre-commit-config.yaml`. It also lets git-generated messages (merges,
  reverts, `fixup!`) through, and requires the `Refs:` number to match the branch.
- **Not a `/commit` skill:** the approval step is the `ask` rule (H6) and the format is
  six lines, so a skill would add a procedure without adding enforcement.

### H8. Secrets and PII

Secrets never enter Claude's context, and the commit is where anything becomes public.

**Secrets:**

| Risk | Control | Layer |
|---|---|---|
| Claude reads `.env` with its file tools | `deny` rules for `.env` and `.env.*` at the root and in any subfolder. Deny rules hold in every permission mode, and also cover shell commands Claude Code recognizes, such as `cat` | Enforced (settings) |
| Claude reads `.env` through another shell command (`grep`, `source`, an inline script) | The `guard_secrets.py` PreToolUse hook blocks any Bash command that refers to a `.env` file. The committed template will be named `env.example` so it stays readable; it's added with the first code that reads settings | Enforced (hook) |
| A secret typed on the command line is saved as an "always allow" rule in `settings.local.json` | The same hook blocks literal values assigned to secret-like names (`*KEY*`, `*TOKEN*`, `*SECRET*`, `*PASSWORD*`, `DATABASE_URL`) in any form, including `export` and `env`, and passwords embedded in URLs. `deny` rules for the project's key names stay as a first layer in case hooks are off. CLAUDE.md points to `.env` and `railway run` | Enforced (hook + settings) + guidance |
| A secret is committed | `.gitignore` for `.env*` and `settings.local.json`; `detect-secrets` in pre-commit (H3); CI | Enforced |
| The YouTrack token in a committed file, or in Claude's environment where any Bash command could print it | `.mcp.json` names a `headersHelper` command, `youtrack-mcp-headers`, that each developer puts on their `PATH`. Claude Code runs it at connect time; it reads the token from the OS keychain and prints the `Authorization` header. The token is never in a file or an environment variable | Enforced by design |
| Prod keys reachable from staging or CI | GitHub Environment secrets released only after the manual prod approval (design D6); separate Railway variables per environment | Enforced (phase 5) |

**Why a hook as well as deny rules:** permission rules match command text by prefix, so
`export API_KEY=...` or a script that opens `.env` itself gets past them. The hook reads
the whole command. It has its own tests (`tests/harness/`). What it still can't see: a
program that reads `.env` without naming it on the command line. The app does that by
design when it loads its settings, which is expected. For an OS-level limit on every
shell command, enable Claude Code's sandbox, which applies the same `Read` deny rules;
it's left off for now because it also restricts the network access uv and the model
calls need.

The hook targets accidental exposure: quotes, globs, and letter case don't hide a
`.env` path or a secret name, but a deliberately disguised one (built with `printf`,
for example) can get past any text check. It fails closed: if it can't read its input,
it blocks.

**PII:**

The service handles booking emails, which carry names, confirmation codes, addresses,
and contact details. The plan covers each place that data could leak, and builds each
control with the code it protects.

| Where it could leak | Control | Enforced by | Built in |
|---|---|---|---|
| Golden set and test fixtures | Synthetic data only (design D5): real formats, invented names, codes, and addresses. Every golden-set commit is human-reviewed. | Process and review | Phase 3 |
| Any committed file | A PII scan of every staged text file, in pre-commit and CI. It fails on email addresses outside the `example.com`/`.org`/`.net` reserved domains, phone numbers, card numbers (Luhn-checked), and mail-provider headers (`Received:`, `DKIM-Signature:`, `X-Mailgun-*`). False positives go in a reviewed allowlist file. `detect-secrets` doesn't cover this: it looks for credentials, not PII. | pre-commit + CI | Phase 3 |
| Application logs | A logging helper that accepts only allowlisted fields: request ID, node name, timings, and which fields were found. A test runs a fixture email through the graph and fails if any of its text appears in the captured logs. | Test in CI | Phase 2 |
| API responses and access logs | Request bodies aren't logged, and error responses never echo the email back. Covered by tests. | Test in CI | Phase 4 |
| Eval reports | Reports quote email text, so `evals/reports/` is gitignored | `.gitignore` | Now |
| Deployed logs | The same logging helper runs in every environment; Railway log retention is kept short | Code + config | Phase 5 |
| Model provider | Only the model provider sees email content; no third-party tracing. In an enterprise setting, use a zero-retention agreement. | Design | — |

**Until each control is built, its rule is guidance only.** `.claude/rules/agent.md`
says what agent code may log; the phase 2 test is what makes it enforced.

**What pattern matching can't catch:** names, street addresses, and booking codes have
no reliable pattern. The synthetic-only rule and review cover them, not the scan.

**Considered: an NER-based scanner such as Microsoft Presidio.** It can find names and
addresses, but it adds a heavy dependency and flags synthetic names as real ones. It
becomes worth it if real customer data ever enters the pipeline. Here the synthetic-only
rule removes that need.

**Prompt injection:** covered by design D1 and `.claude/rules/agent.md`. Email text is
data, never a tool argument; the server sets scope.

### H9. A self-contained harness

Everything the harness needs is in the repo, so a clone behaves the same for anyone:

- `.claude/settings.json`: permissions, git attribution, and the Superpowers plugin with
  its marketplace (a clone prompts to install it).
- `.mcp.json`: YouTrack. The one piece a developer supplies is the `youtrack-mcp-headers`
  helper on their `PATH`, because the token belongs in their own keychain, not the repo.
- `CLAUDE.md`, `.claude/rules/`, `.claude/skills/`.
- `.gitignore`: covers secrets and personal files without relying on anyone's global git
  excludes.

**The repo's CLAUDE.md is the only instruction file.** `.claude/settings.json` sets
`claudeMdExcludes: ["**/.claude/CLAUDE.md"]`, which skips a developer's user-level
`~/.claude/CLAUDE.md` in this repo. (The pattern would also skip a project
`.claude/CLAUDE.md`; this repo keeps CLAUDE.md at the root.)

**Personal settings stay personal:** model choice, status line, and terminal
integrations live at user level. They change how a developer's terminal looks, not what
the harness does.

**To verify on first session:**

- `/context all` shows only the repo's CLAUDE.md.
- `claude --setting-sources project,local` (no user settings) still runs the full
  workflow.

### H10. Specs: one overview, one spec per epic, checked for drift

**The shape:**

- `2026-12-03-email-extraction-design.md` is the scope overview: goals, the cross-cutting
  decisions (D1–D9), the phase table, and a spec index that lists every other spec.
- Each epic gets its own spec, written by the epic's first issue and merged before its
  other issues start, so they can branch from a `main` that has it. This document is
  phase 1's spec.
- Each spec numbers its decisions with its own prefix (`D` overview, `H` harness), as
  `### X12.` headings. Plans, issues, and other specs cite decisions by ID ("per D3").

**The rule:** a spec cites another spec's decisions by ID instead of restating them. A
change to a decision is made in the spec that owns it, in the same PR as the change that
needs it. Restated text is how two documents drift; a citation can only go stale, and a
stale citation can be caught.

**The checks:**

| Drift | Check | Layer |
|---|---|---|
| A spec missing from the index, or an index row naming a missing file | `tests/harness/test_spec_index.py` | Fast tests (pre-commit and CI, H3) |
| A spec or plan in a subfolder, where the other checks wouldn't see it | Same test | Fast tests |
| Two specs defining the same ID, or the same prefix | Same test | Fast tests |
| A spec or plan citing an ID no spec defines (renumbered or removed) | Same test | Fast tests |
| Two specs disagreeing in substance | `open-pr` review: a diff that touches `docs/superpowers/` is checked against the decisions it cites, and a conflict is fixed in the owning spec in the same PR | Review (H4) |

- The test learns prefixes from the headings, so a new epic spec joins the checks by
  defining its decisions. Words that only look like IDs (`EXT-4`, `v1`) aren't checked,
  because no spec defines those prefixes.
- **The index has no status column.** Status lives in YouTrack (H2); a copy here would
  drift too.
- **Not checked:** whether two specs mean the same thing (no LLM in CI), and whether the
  code matches its spec. Those are what review is for.
