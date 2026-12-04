# Commands
- Install: uv sync && uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
- Fast tests (mocked LLM): uv run pytest -m "not slow"
- One test file: uv run pytest tests/path/test_file.py -q
- Lint + format: uv run ruff check --fix . && uv run ruff format .
- Real-model tests (cost money, need ANTHROPIC_API_KEY and OPENAI_API_KEY): uv run pytest -m slow

# Workflow
- Issues live in YouTrack project EXT. Specs and plans live in docs/superpowers/.
- Start an issue with /kickoff-issue and finish with /open-pr.
- Plans: commit the spec (if the issue writes one) and then the plan as the issue branch's
  first commits, before any code. An issue that only writes a spec needs no plan. Give each
  task's commit subject only; write the body at commit time from the staged diff.
- Plans hold the design (interfaces, decisions, test cases as tables of input and expected
  result), not implementation or test code. Code is written test-first during execution.
- Specs: each epic's first issue writes its spec, with its own decision prefix, and adds
  it to the overview's spec index. Cite other specs' decisions by ID ("per D3") instead
  of restating them; a decision changes only in the spec that owns it, in the same PR.
- Every commit is a human review checkpoint. Before committing, show the staged diff
  summary and the fast-test result, then wait for the human's approval.
- Commit messages follow Conventional Commits:
  - Subject: `<type>(<scope>): <imperative summary>`, lowercase, no period, 50 characters
    or fewer (72 at most). The scope is one word for the area (graph, evals, api,
    harness, spec), never the issue ID.
  - Body: why the change was made, then bullets for the decisions a reviewer should
    notice. The diff already shows what changed. Start a bullet with a file path only
    when the commit spans several files with separate changes.
  - Trailers: `Refs: EXT-12` on an issue branch, then `Co-authored-by: Claude`.

# Conventions
- All model calls go through the chat-model factory. Don't import provider SDKs elsewhere,
  so models stay swappable for evals.
- The LLM extracts fields; Python assembles the final payload.
- Prompts are versioned files in prompts/. Add a new version instead of editing an existing one.

# Gotchas
- evals/golden/ holds synthetic emails only. Never add a real email.
- Secrets come from .env locally and from Railway or GitHub secrets when deployed. Never
  put one on a command line: an "always allow" approval saves the literal command to
  .claude/settings.local.json. Use `railway run <cmd>` to get deployed env vars. If you
  see a literal secret in settings.local.json, say so; it needs rotating and removing.
- Tests that run git in a temp repo must drop `GIT_*` env vars. They also run inside the
  pre-commit hook, where git sets `GIT_DIR` and `GIT_INDEX_FILE`.
