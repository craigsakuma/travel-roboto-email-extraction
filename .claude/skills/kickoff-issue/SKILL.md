---
name: kickoff-issue
description: Use when starting work on a YouTrack issue, for example when the user runs /kickoff-issue EXT-12 or says "start EXT-12".
argument-hint: EXT-12
disable-model-invocation: true
allowed-tools: Bash, Read, Grep, Glob, mcp__youtrack__get_issue, mcp__youtrack__update_issue, mcp__youtrack__get_issue_fields_schema
---

# Kickoff Issue

Start work on one YouTrack issue. Each issue gets one branch, and the branch name is the
key that ties the issue, its commits, and its PR together.

The YouTrack project key is `EXT`. If the user gives only a number, like `12`, treat it as
`EXT-12`.

## Steps

1. **Read the issue** with `get_issue`.
   - If it doesn't exist, stop and say so.
   - Show the issue ID, title, state, type, and priority on one line.

2. **Check the state:**

   | State | Action |
   |---|---|
   | Todo | Continue. |
   | Backlog | Ask the user to confirm before continuing. |
   | In Progress | Switch to the existing branch if there is one. Don't create a second branch. |
   | In Review, Done, or Canceled | Stop. |

3. **Create or switch to the branch.**
   - The name is `ext-<number>-<2-4 word slug from the title>`, for example
     `ext-12-rejection-enum`.
   - Check with `git branch --list "ext-<number>-*"` first. If a branch exists, run
     `git checkout` on it. Otherwise run `git checkout -b`.
   - If uncommitted changes block the checkout, stop and report. Don't stash on the
     user's behalf.

4. **Set the issue to In Progress** with `update_issue`.
   - If you're unsure how the State field is shaped, check `get_issue_fields_schema`.
   - If the update fails, warn the user and continue, since the branch already exists.

5. **Check that the issue still matches the code.** Issues are often written before the
   code they depend on exists. Read the code (Grep, Glob, Read) and compare it with the
   issue's description:
   - Do the files and modules it names exist under those names?
   - Are the issues it depends on Done?
   - Can the "done when" criteria still be tested against the code as it is now?

   If anything doesn't match, list each proposed edit with a one-sentence reason. Ask the
   user before you change the issue description. If everything matches, say so in one line.

6. **Find the spec.** Specs live in git, not YouTrack (see harness decision H2).
   - Search `docs/superpowers/specs/` for a file that mentions the issue ID.
   - If you find one, show its path.
   - If there isn't one, say so. Once a spec is written, its path goes in the issue
     description.

7. **Hand off to the next step:**
   - If there's no spec yet, use the superpowers:brainstorming skill to design it.
   - If a spec exists but there's no plan yet, use the superpowers:writing-plans skill.
   - If a plan exists, use the superpowers:subagent-driven-development skill.

## Rules

- Never force-push and never delete branches.
- Change only the issue's State and, once the user approves, its description. Leave every
  other field alone.
