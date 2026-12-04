# EXT-9: Chat-Model Factory and Safe Logging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Two building blocks the graph (EXT-10) depends on: one factory through which
every model call is made, and a logging utility that can't leak email content.

**Architecture:** Config is read once from environment variables with pinned defaults.
The factory maps a tier (C7) to a LangChain chat model with the C8 limits and the model
settings already set. The graph never builds a model itself: it receives the factory as
a parameter, so tests pass a scripted fake and need no API keys. Logging is a
package-wide utility: one setup call that every entry point makes, and one function for
writing events, which accepts only allowlisted fields with typed values. Library log
records are reduced to their logger name and level, so nothing a library logs can carry
the email.

**Tech Stack:** Python 3.13, LangChain (`langchain-core`, `langchain-anthropic`,
`langchain-openai`), stdlib `logging` and `json`, pytest.

**Issue:** EXT-9 (epic EXT-7). **Spec:** C6, C7 and C8 in
`docs/superpowers/specs/2026-12-03-extraction-core-design.md`; D1 and D2 in the overview.
LangSmith tracing is EXT-16; until it lands, tracing is refused (see the decisions).

## Global Constraints

- **The branch's first commit** (`docs(plan): plan the model factory`) holds this plan
  and the C8 "Where" update, before Task 1.
- **Every commit is a human review checkpoint.** Stage the task's files, show
  `git diff --cached --stat` and the fast-test result, then stop. Commit only after the
  human says "commit".
- Each task lists only its commit subject. Write the body at commit time from the staged
  diff (CLAUDE.md format), ending with `Refs: EXT-9` and `Co-authored-by: Claude`.
- Build test-first from the case tables below.
- No test calls a real model, opens a network connection, or needs a real API key.
- No secret is read, printed or logged by this code; the provider classes read their own
  keys from the environment (CLAUDE.md: secrets come from `.env` or Railway).
- Library facts in this plan were checked against `langchain-anthropic` 0.3, `langchain-openai`
  0.3 and `langchain-core` 1.2. Task 2 re-checks them against the versions `uv add`
  installs and notes any difference in its report.

## How the pieces fit

```
env vars ──► Settings (config.py) ──► get_chat_model(tier) (models.py) ──► ChatAnthropic / ChatOpenAI
                                              ▲                     (timeout, retries, max_tokens, temperature 0)
                         graph (EXT-10) ──────┘ receives the factory as a parameter;
                                                wraps each call in a per-call time limit and a usage callback
                         tests ───────────────► ScriptedModelFactory (tests/support) instead

entry point (eval command now, API in phase 4) ──► configure_logging() (log.py), once at startup
graph nodes ──► log_event(logger, event, **fields) ──► one JSON line, allowlisted typed fields only
library loggers ──────────────────────────────────► {logger, level} only: no message, no traceback
```

## Decisions a reviewer should notice

**Models**

| Decision | Why |
|---|---|
| The factory takes a `Tier` (`fast`, `strong`), never a model name | C7: the escalation rules choose a tier; which model a tier means is config, so swapping providers for the phase 3 comparison is a config change (D2) |
| Anthropic defaults are pinned: `fast` = `claude-haiku-5-5`, `strong` = `claude-sonnet-5-5`. OpenAI has no defaults: choosing it without both IDs set raises at startup | Pinned IDs keep runs reproducible; an OpenAI default would be a guess until phase 3 picks the models |
| Provider is one setting (`anthropic` or `openai`); both tiers come from the same provider | The phase 3 comparison runs the whole graph on one provider at a time |
| `temperature` is 0 and `max_tokens` is a setting (default 4096) | Extraction should be repeatable. `ChatAnthropic` defaults to 1024 output tokens, which a multi-segment flight email can exceed; cut-off output then fails validation |
| The factory imports `ChatAnthropic` and `ChatOpenAI` explicitly, and a test fails if any other module under `src/` imports `anthropic`, `openai`, `langchain_anthropic` or `langchain_openai` | CLAUDE.md's "all model calls go through the factory", enforced instead of remembered |
| Building a model is sync (no I/O); every call is async. No wrapper class | The graph's fan-out runs extractors in parallel, and it needs `with_structured_output` from the LangChain model itself. Same shape as the earlier prototype, minus its wrapper |
| **The provider timeout is per HTTP attempt, and timeouts are retried.** So the factory sets the provider timeout, and the graph also wraps each call in `asyncio.timeout(call_timeout_s)`, which is the real per-call limit of C8 | Checked in the Anthropic SDK: the timeout applies to each try, with backoff between, so a hung call could otherwise run about 190 s, past the 180 s graph limit. C8's "Where" column is updated in this branch |
| Token usage comes from LangChain's `get_usage_metadata_callback()` around each call; the call stays `with_structured_output(schema).ainvoke(messages)` | Structured output returns only the parsed object. `include_raw=True` would also expose usage, but it changes error handling (parse errors are returned instead of raised). Phase 3's cost comparison (D7) needs these counts |
| No warm-up call at startup | Nobody waits on extraction (C8), so first-call latency doesn't matter; checking API keys at startup belongs to the phase 4 service |

**Tests**

| Decision | Why |
|---|---|
| The graph receives a factory (`Callable[[Tier], ChatModel]`) rather than calling `get_chat_model` itself | Dependency injection is how "the factory can return a fake" is met: tests pass a scripted factory. No fake mode ships in production code |
| The scripted fake implements only what the graph uses, and fails the way the real model does: a scripted dict is validated against the schema (so an invalid router category raises the real `ValidationError`); a stall marker never returns; `None` is returned as is (the real model's "no tool call" case) | Graph tests need realistic failures: G8 (invalid category), G9/G10/G14 (failures), G11 (a call that hangs until the graph timeout) |
| The fake records every call (tier, schema, messages) and reports scripted token usage through the same usage callback | G5 counts calls, G12 checks the email arrives through state (C6), and EXT-10 can test its usage logging |

**Logging and tracing**

| Decision | Why |
|---|---|
| Logging is package-wide: each entry point calls `configure_logging` once, and the allowlist is shared (phase 4 adds fields such as `status_code` to it) | One place decides what may be logged for the whole service |
| Allowlist, not denylist: only named fields, **each with a type**: counts, tokens and `duration_ms` are ints; `tier`, `booking_type`, `outcome`, `rejection_category` and `issue_code` must be enum members; `node` is one of a fixed set; `extraction_id` is a UUID; `field` must be a booking field name; only `model_id` is free text, ASCII identifier-shaped | A denylist grows with every new sensitive field. Typed values also stop single-word email data (a confirmation code, a surname, a city) that a "no spaces" rule would let through |
| `extraction_id` is allowed now, so EXT-10 puts it on every event | One extraction's events can be followed end to end; EXT-16 also attaches it to LangSmith runs |
| The handler writes full records only from `log_event`. Every other record (any library, any level, ERROR included) is written as `{"logger", "level", "event": "library_log"}`, with no message and no traceback | Checked in `langchain-core`: its tool-output parser calls `logger.exception` on cut-off output, and that traceback includes the pydantic input, which is the email. Turning library levels down is not enough |
| Library loggers (`httpx`, `httpcore`, `anthropic`, `openai`, `langchain`, `langchain_core`) are also set to WARNING | Less noise; the reduction above is the safety guarantee |
| Errors are logged as `error_type`, the class name, via a helper; never `str(exc)` or a traceback | Provider and validation errors can echo the request, which contains the email |
| A bad `log_event` call raises only in strict mode, which `tests/conftest.py` turns on. In production it drops the bad field and logs `log_field_rejected` with the field's name | A logging mistake must not change an extraction result (inside an extractor, a raise would become `extractor_failed`) or replace the original error. The graph tests run every log call in strict mode |
| **Tracing is refused until EXT-16:** `Settings.from_env` raises if `LANGSMITH_TRACING` or `LANGCHAIN_TRACING_V2` is truthy | With either set, LangChain sends every prompt, email included, to LangSmith. EXT-16 replaces this with the environment-gated rule (full traces on synthetic data, structure only in prod) |
| One JSON line per event on stdout | Railway collects stdout; JSON keeps fields queryable |

## File Structure

| File | Responsibility |
|---|---|
| `docs/superpowers/specs/2026-12-03-extraction-core-design.md` (modify) | C8: the per-call timeout row says where each limit is applied |
| `pyproject.toml`, `uv.lock` (modify) | Add `langchain-core`, `langchain-anthropic`, `langchain-openai` |
| `src/email_extraction/config.py` (create) | `Settings`, `Provider`, `Tier`, the pinned defaults, the tracing refusal |
| `src/email_extraction/models.py` (create) | `get_chat_model(tier, settings)`, the only provider import in the package |
| `src/email_extraction/log.py` (create) | `configure_logging`, `get_logger`, the field types, `log_event`, `error_type`, strict mode |
| `tests/support/scripted_model.py` (create) | `ScriptedModelFactory`, `ScriptedModel`, `STALL` for EXT-10's graph tests |
| `tests/conftest.py` (create or modify) | Turns on strict logging for every test |
| `tests/extraction/test_config.py`, `test_models.py`, `test_log.py`, `test_scripted_model.py` (create) | One test file per unit |

---

### Task 1: Settings and tiers

**Files:** `src/email_extraction/config.py`, `tests/extraction/test_config.py`

**Interfaces produced:**

- `Tier(StrEnum)`: `fast`, `strong`
- `Provider(StrEnum)`: `anthropic`, `openai`
- `Settings` (frozen dataclass): `provider`, `fast_model`, `strong_model`,
  `call_timeout_s: float`, `provider_retries: int`, `max_rounds: int`,
  `graph_timeout_s: float`, `max_tokens: int`, and `model_for(tier) -> str`
- `Settings.from_env(environ: Mapping[str, str]) -> Settings`

| Env var | Default | Spec |
|---|---|---|
| `EXTRACTION_PROVIDER` | `anthropic` | D2 |
| `EXTRACTION_FAST_MODEL` | `claude-haiku-5-5` (anthropic only) | C7 |
| `EXTRACTION_STRONG_MODEL` | `claude-sonnet-5-5` (anthropic only) | C7 |
| `EXTRACTION_CALL_TIMEOUT_S` | `60` | C8 |
| `EXTRACTION_PROVIDER_RETRIES` | `2` | C8 |
| `EXTRACTION_MAX_ROUNDS` | `2` | C8 |
| `EXTRACTION_GRAPH_TIMEOUT_S` | `180` | C8 |
| `EXTRACTION_MAX_TOKENS` | `4096` | this plan |

| # | Environment | Expected |
|---|---|---|
| F1 | empty | Anthropic, the pinned IDs, 60 / 2 / 2 / 180 / 4096 |
| F2 | `EXTRACTION_PROVIDER=openai`, both model IDs set | OpenAI with those IDs |
| F3 | `EXTRACTION_PROVIDER=openai` with no model IDs, or only one | Error naming the missing variable(s) |
| F4 | `EXTRACTION_PROVIDER=gemini` | Error (not coerced) |
| F5 | call timeout 0, negative or non-numeric; retries negative; rounds below 1; max tokens below 1 | Error naming the variable |
| F6 | graph timeout not greater than the call timeout | Error |
| F7 | `model_for(Tier.STRONG)` | The strong model ID |
| F8 | `LANGSMITH_TRACING=true`, or `LANGCHAIN_TRACING_V2=true` | Error saying tracing waits for EXT-16; `false` or unset is accepted |

- [ ] Write F1–F8; see them fail; implement; fast suite green
- [ ] Commit: `feat(models): add settings and model tiers`

### Task 2: The chat-model factory

**Files:** `pyproject.toml`, `uv.lock`, `src/email_extraction/models.py`,
`tests/extraction/test_models.py`

**Interfaces:**

- Consumes: `Settings`, `Tier`, `Provider` (Task 1)
- Produces: `get_chat_model(tier: Tier, settings: Settings) -> BaseChatModel`

Attribute names differ by provider: the timeout is `default_request_timeout` on
`ChatAnthropic` and `request_timeout` on `ChatOpenAI`. `ChatAnthropic` builds without a
key; `ChatOpenAI` needs one, so only OpenAI tests set a dummy key with
`monkeypatch.setenv`.

| # | Input | Expected |
|---|---|---|
| M1 | Anthropic settings, `Tier.FAST` | A `ChatAnthropic` for the fast ID: timeout 60, `max_retries` 2, `max_tokens` 4096, temperature 0 |
| M2 | OpenAI settings, `Tier.STRONG` | A `ChatOpenAI` for the strong ID, same four values |
| M3 | Settings with timeout 5, retries 0, max tokens 100 | Those values reach the model |
| M4 | `"strong"` instead of `Tier.STRONG` | Accepted (`Tier` is a `StrEnum`); `"large"` raises |
| M5 | Every module under `src/email_extraction/` | Only `models.py` imports a provider package |

- [ ] Write M1–M5; see them fail
- [ ] `uv add langchain-core langchain-anthropic langchain-openai`; re-check the library facts above against the installed versions; implement; fast suite green
- [ ] Commit: `feat(models): add the chat-model factory`

### Task 3: The scripted fake for graph tests

**Files:** `tests/support/__init__.py`, `tests/support/scripted_model.py`,
`tests/extraction/test_scripted_model.py`

**Interfaces produced (for EXT-10):**

- `ScriptedModelFactory(script, usage=None)`, callable as `factory(tier) -> ScriptedModel`.
  `script` maps a schema class to a list of items; each item is a model instance, a
  `dict`, an exception, `None`, or `STALL`
- `ScriptedModel.with_structured_output(schema, **kwargs)` returns an object whose async
  `ainvoke(messages)` takes the next item for that schema
- `factory.calls: list[Call]`, where `Call` has `tier`, `schema` and `messages`

| # | Script item | Action | Expected |
|---|---|---|---|
| S1 | a router output | invoke with the router schema | That output; one call recorded with its tier |
| S2 | two outputs for one schema | invoke twice | Returned in order |
| S3 | an exception (`TimeoutError`, or any provider error class) | invoke | Raised |
| S4 | nothing left for a schema | invoke | An error naming the schema (a test bug, not a silent `None`) |
| S5 | any | invoke with messages containing an email | `calls[0].messages` holds the email text |
| S6 | a `dict` | invoke | Validated with `schema.model_validate`: a valid dict returns the model; `{"category": "spam"}` raises `ValidationError` |
| S7 | `STALL` | invoke inside `asyncio.wait_for(..., 0.05)` | Cancelled by the timeout; no result |
| S8 | `None` | invoke | `None` returned |
| S9 | `usage` scripted | invoke inside `get_usage_metadata_callback()` | The callback reports the scripted token counts |

- [ ] Write S1–S9; see them fail; implement; fast suite green
- [ ] Commit: `test(models): add a scripted chat model for tests`

### Task 4: Package-wide, allowlist-only logging

**Files:** `src/email_extraction/log.py`, `tests/conftest.py`, `tests/extraction/test_log.py`

**Interfaces produced:**

- `configure_logging(level: str = "INFO") -> None`: one JSON-lines handler on stdout for
  the root logger; library loggers set to WARNING; safe to call twice
- `get_logger(name: str) -> logging.Logger`: a logger under the package's namespace
- `FIELD_TYPES`: each allowed field and its type: `extraction_id` (UUID), `node` (fixed
  set: `router`, `flight`, `transportation`, `lodging`, `activity`, `cleanup`, `graph`),
  `tier`, `booking_type`, `outcome`, `rejection_category`, `issue_code` (their enums),
  `field` (a booking field name), `model_id` (ASCII identifier, at most 64 characters),
  `round`, `booking_count`, `issue_count`, `duration_ms`, `input_tokens`,
  `output_tokens` (non-negative ints), `error_type` (an exception class name)
- `log_event(logger, event: str, **fields) -> None`: one JSON line at INFO
- `error_type(exc: BaseException) -> str`
- `set_strict(enabled: bool)`: strict mode raises on a bad call; off by default

| # | Call | Expected |
|---|---|---|
| L1 | `log_event(log, "extract_done", node="flight", booking_count=2)` | One JSON line with those fields and `event` |
| L2 | strict: a field not allowed (`subject=...`) | `ValueError` naming the field; nothing logged |
| L3 | strict: `booking_count="2"`, `tier="huge"`, `node="flights"`, `field="seat"` | `ValueError` for each |
| L4 | strict: `model_id` with a space, a non-ASCII letter, or over 64 characters | `ValueError` |
| L5 | `error_type(ValueError("Dear Ana, your booking..."))` | `"ValueError"` |
| L6 | **No-leak:** a synthetic email's subject, body, sender and confirmation code (a single token like `QX7R2P`) passed every way the API allows: as values of each allowed field, as unknown keys, through `error_type` | Strict: every call raises or logs; the captured output contains none of the four strings |
| L7 | strict: an `event` name that isn't identifier-shaped | `ValueError` |
| L8 | not strict: one bad field and one good field | The good field is logged; a `log_field_rejected` line names the bad field only; nothing raises |
| L9 | after `configure_logging()`: a library logger's `.exception()` while handling an error whose message holds the email, and a DEBUG record on `anthropic` | Output holds only `{"logger","level","event":"library_log"}` for the ERROR, nothing for the DEBUG, and never the email text |
| L10 | `configure_logging()` called twice, then one `log_event` | Exactly one line written |
| L11 | after `configure_logging()`, a `log_event` | The written line parses as JSON |

- [ ] Write L1–L11 (`caplog` for records, `capsys` for configured output); see them fail; implement; fast suite green
- [ ] Commit: `feat(logging): add allowlist-only event logging`

## After the tasks

Run the fast suite and `uv run ruff check .`, then the user types `/open-pr`.

## Notes for EXT-10

- Every node logs through `log_event` with `extraction_id`; never `logger.exception` or
  `str(exc)`. A node's error output and an `error` result carry only `error_type`.
- Real provider timeouts arrive as SDK errors (such as `APITimeoutError`), not the
  builtin `TimeoutError`, so extractor nodes catch `Exception` and record
  `extractor_failed`.
- Wrap each model call in `asyncio.timeout(settings.call_timeout_s)` and
  `get_usage_metadata_callback()`; wrap the whole run in
  `asyncio.timeout(settings.graph_timeout_s)`.
- The entry point takes `model_factory: Callable[[Tier], ...]` and `settings`; production
  passes `functools.partial(get_chat_model, settings=settings)`.
- Phase 4: uvicorn's tracebacks and asyncio's "Task exception was never retrieved" go
  through the same library-record reduction.
