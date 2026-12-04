# EXT-8: Booking Schemas and Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The data contract for extraction in pure Python: the four booking schemas, the
result, and the cleanup that grounds and checks each booking before it is returned.

**Architecture:** A new `email_extraction` package under `src/`. Pydantic models hold the
contract (C1, C5). Two pure functions do the cleanup: grounding clears values the email
doesn't contain (C3), then completeness records missing minimum fields (C2). A third pure
function turns the cleaned bookings into an `ExtractionResult` (C5). No LLM, no I/O.

**Tech Stack:** Python 3.13, Pydantic v2, pytest.

**Issue:** EXT-8 (epic EXT-7). **Spec:** C1, C2, C3 and C5 in
`docs/superpowers/specs/2026-12-03-extraction-core-design.md`; tests U1–U8. Airport codes
(C4, U9–U12) are EXT-14.

## Global Constraints

- **This plan is the branch's first commit** (`docs(plan): plan the booking schemas`),
  together with the spec's "Who builds what" update for EXT-14, before Task 1.
- **Every commit is a human review checkpoint.** Stage the task's files, show
  `git diff --cached --stat` and the fast-test result, then stop. Commit only after the
  human says "commit".
- Each task lists only its commit subject. Write the body at commit time from the staged
  diff (CLAUDE.md format), ending with `Refs: EXT-8` and `Co-authored-by: Claude`. Check
  the subject length with its own command, separate from the commit.
- Build test-first: write the tests from the case tables below, see them fail, then make
  them pass.
- Make file changes with the Edit/Write tools, not shell scripts.
- No model calls and no provider SDKs in this package (EXT-9 owns the factory).
- Everything runs in the fast suite (no `slow` marker).
- Issues never carry the extracted value, only type, index, field and code. Email content
  stays out of results and logs.

## Decisions a reviewer should notice

| Decision | Why |
|---|---|
| A real package: `src/email_extraction/`, `package = true` with a build backend | EXT-9, EXT-10 and the service import it; tests import it the same way the app will |
| Each booking model has a `booking_type` literal (`flight`, ...) as the tag, and `Booking` is a discriminated union on it | C5's "each tagged with its type"; a JSON result parses back into the right model |
| Models forbid extra keys | An LLM that invents a field fails loudly instead of the field being silently dropped |
| The type enums (`transport_type`, `lodging_type`, `activity_type`) are required `StrEnum` fields; everything else defaults to `None`, and `travelers` to an empty list | C1: optional except the type enum |
| `price_amount` is a `Decimal` of 0 or more; `price_currency` matches three uppercase letters | C1; `Decimal` keeps `1234.50` exact for grounding |
| No airport-code fields yet | EXT-14 adds them with the resolver that sets them (C4); nothing in EXT-8 would read them |
| `booking_index` counts within its booking type, in email order | Cleanup and the retry (C6) work one type at a time; `(booking_type, booking_index)` still names one booking in the result |
| A field-kind table maps every booking field to text, code, price, names or unchecked, and a test fails if a model field is missing from it | A field added later can't skip grounding by accident |
| Price grounding compares numbers: every number in the email (commas removed) is parsed, and the amount must equal one of them | The spec's "the amount's digits appear in the email", made exact: `1234.5` equals `1,234.50`, and `99` doesn't match inside a phone number. European `1.234,50` doesn't match: a known limit, measured by the eval |
| One `ungrounded` issue per removed traveler, each with field `travelers` | C3 removes names one by one; the count shows how many were dropped |
| Grounding runs before completeness, in one `clean_bookings` call | C3: a cleared minimum field then gets its `missing` issue from C2 |
| `assemble_result` decides the outcome from the cleaned bookings, issues and the types the router requested | C5's rules live in one tested function, not in the graph |
| `ExtractionResult` validates itself: `rejection_category` is set if and only if the outcome is `rejected`, and `extracted` needs at least one booking | C5's invariants hold however a result is built |

## File Structure

| File | Responsibility |
|---|---|
| `pyproject.toml` (modify) | Add `pydantic>=2.9`, a hatchling build backend, `package = true` |
| `src/email_extraction/__init__.py` (create) | Empty package marker |
| `src/email_extraction/bookings.py` (create) | The type enums, the four booking models, the `Booking` union, `BookingType` |
| `src/email_extraction/result.py` (create) | `Outcome`, `RejectionCategory`, `IssueCode`, `Issue`, `ExtractionResult`, `assemble_result` |
| `src/email_extraction/grounding.py` (create) | The field-kind table, the match rules, `ground_booking` |
| `src/email_extraction/cleanup.py` (create) | `MINIMUM_FIELDS`, `check_completeness`, `clean_bookings` |
| `tests/extraction/test_bookings.py`, `test_result.py`, `test_grounding.py`, `test_cleanup.py` (create) | One test file per module |

---

### Task 1: Package and booking schemas

**Files:** `pyproject.toml`, `uv.lock`, `src/email_extraction/__init__.py`,
`src/email_extraction/bookings.py`, `tests/extraction/test_bookings.py`

**Interfaces produced:**

- `BookingType(StrEnum)`: `flight`, `transportation`, `lodging`, `activity`
- `TransportType(StrEnum)`, `LodgingType(StrEnum)`, `ActivityType(StrEnum)`: the values in C1
- `FlightBooking`, `TransportationBooking`, `LodgingBooking`, `ActivityBooking`
  (Pydantic models, fields exactly as C1, plus `booking_type: Literal[...]` with a default)
- `Booking`: the discriminated union of the four, on `booking_type`

| # | Input | Expected |
|---|---|---|
| B1 | `FlightBooking()` with no arguments | Valid; every field `None`, `travelers` empty |
| B2 | `TransportationBooking` without `transport_type` | Validation error |
| B3 | `LodgingBooking(lodging_type="castle")` | Validation error (enum not coerced) |
| B4 | `ActivityBooking(activity_type="other")` | Valid |
| B5 | `price_amount=-1` | Validation error |
| B6 | `price_currency="usd"` and `"US"` | Validation error for each |
| B7 | An unknown key, `seat="12A"` | Validation error |
| B8 | A lodging booking dumped to JSON and parsed as `Booking` | A `LodgingBooking` equal to the original |
| B9 | Each model's field names | Exactly C1's list for that type, plus `booking_type` (and the enum where C1 has one) |

- [ ] Write the tests B1–B9; run `uv run pytest tests/extraction/test_bookings.py -q`; see them fail
- [ ] Add the dependency and build settings (`uv add pydantic`, then the backend in `pyproject.toml`), and the package
- [ ] Make the tests pass; run the fast suite
- [ ] Commit: `feat(schema): add the four booking schemas`

### Task 2: The result and its outcome rules

**Files:** `src/email_extraction/result.py`, `tests/extraction/test_result.py`

**Interfaces:**

- Consumes: `Booking`, `BookingType` from Task 1
- Produces:
  - `Outcome(StrEnum)`: `extracted`, `rejected`, `error`
  - `RejectionCategory(StrEnum)`: `non_travel`, `marketing`, `insufficient_detail`, `unreadable`
  - `IssueCode(StrEnum)`: `missing`, `ungrounded`, `unresolved_airport`, `extractor_failed`
  - `Issue`: `booking_type: BookingType`, `booking_index: int | None`, `field: str | None`, `code: IssueCode`
  - `ExtractionResult`: `outcome`, `rejection_category: RejectionCategory | None`, `bookings: list[Booking]`, `issues: list[Issue]`
  - `assemble_result(bookings: list[Booking], issues: list[Issue], requested: list[BookingType]) -> ExtractionResult`

`ExtractionResult` validation:

| # | Input | Expected |
|---|---|---|
| R1 | `rejected` with `marketing` | Valid |
| R2 | `rejected` with category `spam` | Validation error (G8's contract) |
| R3 | `rejected` with no category | Validation error |
| R4 | `extracted` with a category | Validation error |
| R5 | `extracted` with zero bookings | Validation error |
| R6 | `error`, no bookings, no category | Valid |
| R14 | `error` with one booking | Validation error (C8: partial results are discarded) |

`assemble_result`:

| # | Bookings | Issues | Requested | Expected |
|---|---|---|---|---|
| R7 | one flight | none | flight | `extracted`, the flight |
| R8 | none | none | lodging | `rejected`, `insufficient_detail` |
| R9 | none | `extractor_failed` for flight and lodging | flight, lodging | `error` |
| R10 | none | `extractor_failed` for lodging only | flight, lodging | `rejected`, `insufficient_detail` (flight ran and found nothing) |
| R11 | one flight | `extractor_failed` for lodging | flight, lodging | `extracted`, the flight, the issue kept |
| R12 | none | none | nothing requested | `rejected`, `insufficient_detail` (no type is "every type failed") |
| R13 | lodging then flight | none | both | Bookings ordered flight, transportation, lodging, activity; email order within a type |

- [ ] Write the tests R1–R13; see them fail
- [ ] Make them pass; run the fast suite
- [ ] Commit: `feat(schema): add the extraction result`

### Task 3: Grounding

**Files:** `src/email_extraction/grounding.py`, `tests/extraction/test_grounding.py`

**Interfaces:**

- Consumes: the booking models (Task 1), `Issue`, `IssueCode` (Task 2)
- Produces: `ground_booking(booking: Booking, email: str, index: int) -> tuple[Booking, list[Issue]]`,
  which returns a copy with each ungrounded field cleared (the input is not changed)

Match rules are C3's table. Text: casefold both sides and collapse runs of whitespace to
one space, then substring. Codes: the text rule, or the same with spaces and hyphens
removed from both sides. Price: per the decision above.

| # | Booking and value | Email contains | Expected |
|---|---|---|---|
| U1 | flight, `flight_number` `UA 200` | `UA200` | Kept, no issue |
| U2 | lodging, `property_name` `Harbor Inn` | `HARBOR` and `INN` across a line break | Kept |
| U3 | flight, `departure_location` `SFO` | only `San Francisco` | Cleared; `ungrounded` issue, field `departure_location` |
| U4 | any, `price_amount` `1234.5` | `$1,234.50` | Kept |
| U5 | any, `price_amount` `999` | no such number (a phone number `555-9990` is present) | Cleared; `ungrounded` issue |
| U6 | any, `travelers` `[Ana Ruiz, Bo Chen]` | only `Ana Ruiz` | `[Ana Ruiz]`; one `ungrounded` issue, field `travelers` |
| U8 | transportation, `transport_type` `train` | no `train` | Kept, no issue |
| K1 | any, `price_currency` `USD` | only `$` | Kept, no issue |
| K2 | flight, `confirmation_code` `abc-123` | `ABC123` | Kept |
| K3 | every field of every booking model | the field-kind table | Each one is classified |
| K4 | a value of `None` | anything | Not checked, no issue |
| K5 | an ungrounded field | — | The issue carries type, index and field, never the value |

- [ ] Write the tests; see them fail
- [ ] Make them pass; run the fast suite
- [ ] Commit: `feat(cleanup): clear values not found in the email`

### Task 4: Completeness and the cleanup entry point

**Files:** `src/email_extraction/cleanup.py`, `tests/extraction/test_cleanup.py`

**Interfaces:**

- Consumes: `ground_booking` (Task 3), the models and `Issue` (Tasks 1–2)
- Produces:
  - `MINIMUM_FIELDS: dict[BookingType, tuple[str, ...]]`: C2's table
  - `check_completeness(booking: Booking, index: int) -> list[Issue]`
  - `clean_bookings(bookings: list[Booking], email: str) -> tuple[list[Booking], list[Issue]]`:
    grounding then completeness for each booking, `index` counting within each type. The
    graph (EXT-10) calls it once per type, after each round.

| # | Input | Expected |
|---|---|---|
| U7 | transportation without `departure_time_original` | One `missing` issue, field `departure_time_original` |
| M1 | a flight with all three minimum fields | No issues |
| M2 | an empty `LodgingBooking(lodging_type="hotel")` | Two `missing` issues: `property_name`, `checkin_time_original` |
| M3 | a flight whose `flight_number` isn't in the email | `ungrounded` then `missing`, both on `flight_number`; the booking is kept |
| M4 | two lodging bookings, the second incomplete | Its issue has `booking_index` 1 |
| M5 | any booking, before and after cleanup | No field empty before is set after (cleanup never fills in) |

- [ ] Write the tests; see them fail
- [ ] Make them pass; run the fast suite
- [ ] Commit: `feat(cleanup): record missing minimum fields`

## After the tasks

Run the fast suite and `uv run ruff check .`, then the user types `/open-pr`.
