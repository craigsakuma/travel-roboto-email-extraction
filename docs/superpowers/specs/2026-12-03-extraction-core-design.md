# Extraction Core: Design

**Date:** 2026-12-03
**Status:** Draft
**Epic:** EXT-7 (phase 2). Written by EXT-12; built by EXT-8, EXT-9, EXT-10 and EXT-14.

## Purpose

The extraction core turns one email's text into structured bookings, or rejects it. It is
the LangGraph graph from D2, with the coordinator from D3 and the guardrails from D1. This
spec fixes what EXT-8, EXT-9, EXT-10 and EXT-14 are planned from: the booking fields, the
result shape, the graph, the model tiers, the guardrail values, and the mocked-LLM test
cases.

**Input:** the email as plain text (subject and body). Turning a Mailgun JSON payload into
that text belongs to the service (phase 4). **Output:** an `ExtractionResult` (C5).

**Out of scope here:** normalizing dates and times, matching travelers to known people,
provider-code lookups, and free-form extra-data fields. The overview's D1 lists the rest.

## Decisions

### C1. Booking fields: four types, a lean core, optional except the type enum

There are four booking types. Flights are their own type, apart from other
transportation: they are the most common booking, the most structured, and the one where
accuracy matters most. A separate type gives them their own schema, prompt and eval line,
instead of flight-only fields on a shared transportation schema.

Each type has a small set of typed fields and `travelers`; all but flight also have a
type enum. Every field except the type enum is optional: a required field pushes the
model to invent a value when the email has none, and D6 allows zero hallucinated fields.
Each enum has an `other` value for anything that doesn't fit.

| Type | Enum (`*_type`) | Fields the LLM fills |
|---|---|---|
| Flight | none | `airline`, `flight_number`, `departure_location`, `departure_time_original`, `arrival_location`, `arrival_time_original`, `confirmation_code`, `price_amount`, `price_currency`, `travelers` |
| Transportation | train, bus, ferry, rental_car, rideshare, other | `provider_name`, `departure_location`, `departure_time_original`, `arrival_location`, `arrival_time_original`, `confirmation_code`, `price_amount`, `price_currency`, `travelers` |
| Lodging | hotel, vacation_rental, family, hostel, other | `provider_name`, `property_name`, `property_address`, `checkin_time_original`, `checkout_time_original`, `confirmation_code`, `price_amount`, `price_currency`, `travelers` |
| Activity | restaurant, tour, museum, event, attraction, other | `activity_name`, `location`, `start_time_original`, `end_time_original`, `confirmation_code`, `price_amount`, `price_currency`, `travelers` |

- `*_time_original` fields hold the date and time text exactly as the email writes it.
- `price_amount` is a number of 0 or more; `price_currency` is a 3-letter ISO code.
- `travelers` is a list of full names.
- A flight booking is one segment; a round trip, a connection or a multi-city trip is
  several bookings, in the order the email lists them. Itinerary-wide values repeat on
  every segment (`confirmation_code`, `travelers`), except price: a total for the whole
  itinerary goes on the first segment only, so summing prices across bookings stays
  correct. A price the email states per segment goes on that segment.
- Flight also has `departure_airport_code` and `arrival_airport_code`. Python sets them
  (C4); they are not in the schema the LLM fills.

**Rejected:** the earlier prototype's free-form `*_data` dicts and optional "enrichment"
fields (seat, gate, Wi-Fi password, and so on). They can't be scored field by field (D5),
and each one adds prompt and eval surface.

### C2. Completeness: a minimum useful booking, checked in Python

A booking that lacks its minimum fields gets a `missing` issue for each one:

| Type | Minimum fields |
|---|---|
| Flight | `flight_number`, `departure_location`, `departure_time_original` |
| Transportation | `departure_location`, `departure_time_original` |
| Lodging | `property_name`, `checkin_time_original` |
| Activity | `activity_name`, `start_time_original` |

A `missing` issue makes that type eligible for the retry round (C6). A booking still
incomplete after the last round is returned with its issues, not dropped: the caller can
tell "no booking found" from "booking found but incomplete".

### C3. Grounding: every verbatim value must appear in the email

Cleanup checks that each verbatim field's value appears in the email text. A value that
doesn't is a likely hallucination: the field is cleared and an `ungrounded` issue is
recorded. Clearing fails closed, in line with D6's "a confidently wrong booking is worse
than a missing one"; if it leaves a minimum field empty, C2 then applies.

| Field kind | Fields | Match rule |
|---|---|---|
| Text | locations, `*_time_original`, `airline`, `provider_name`, `property_name`, `property_address`, `activity_name`, `location` | Case-insensitive substring, after collapsing runs of whitespace in both |
| Codes | `flight_number`, `confirmation_code` | As text, and also ignoring spaces and hyphens (`UA200` matches `UA 200`) |
| Price | `price_amount` | Equals a number written in the email, commas removed (`1234.5` matches `$1,234.50`); a number inside a longer digit run or a list like `1,2,3` doesn't count |
| Names | each entry in `travelers` | As text, per name; an ungrounded name is removed and the rest kept |
| Not checked | the type enums, `price_currency` | Not verbatim (the email may write `$` for `USD`) |

- Grounding runs on the raw extracted values, before any normalization (C4).
- **Known limit:** grounding catches invented values, not real values put in the wrong
  field (origin and destination swapped, the hotel's address used for an activity). The
  golden eval (D5) measures those.

### C4. Airport codes: resolved in Python from a checked-in list

For flight bookings, cleanup resolves `departure_location` and `arrival_location` to IATA
codes and stores them in the `*_airport_code` fields. The location text the email wrote
is kept, so the eval can tell an extraction error from a resolution error.

- **Data:** the airport list from the earlier prototype's seed scripts, carried over per
  D8 as a checked-in CSV (code, name, city, country), loaded into memory once. There is no
  database (D1).
- **Matching:** an exact code (`SFO`), a code in parentheses (`San Francisco (SFO)`), or
  an exact airport-name or city match, all case-insensitive. A city with several airports
  (`New York`) does not resolve.
- **Unresolved:** the code stays empty and an `unresolved_airport` issue is recorded.
- **Rejected:** the prototype's substring fallback, where `San` or `International`
  matches dozens of airports. A wrong code is worse than none.

### C5. The result

`ExtractionResult` has:

- `outcome`: `extracted`, `rejected` or `error`
- `rejection_category`: set only when `outcome` is `rejected`
- `bookings`: a list of bookings, each tagged with its type (`flight`, `transportation`,
  `lodging`, `activity`)
- `issues`: a list of `{booking_type, booking_index, field, code}`, where `booking_index`
  and `field` are empty for a type-level issue and `code` is one of `missing`,
  `ungrounded`, `unresolved_airport`, `extractor_failed`

**Rejection categories,** a validated `StrEnum` per D1:

| Value | Meaning |
|---|---|
| `non_travel` | Not about travel |
| `marketing` | Promotional, newsletter or spam content with no booking in it |
| `insufficient_detail` | Mentions travel but has no extractable booking |
| `unreadable` | Garbled, empty, or mostly encoding noise |

If the router chose to extract but no booking survives cleanup, Python sets the outcome to
`rejected` with `insufficient_detail`, so an `extracted` result never has zero bookings.
The exception: if every requested type failed (`extractor_failed`), the outcome is
`error`, so a provider outage is never reported as an email with no booking.
v1 scores only whether an email was rejected, not the category (D9).

### C6. The graph: a router, then a Python-owned loop

```
router ─┬─ reject ──────────────────────────────────────────► result
        └─ extract [types] ─► extractor × N (parallel) ─► cleanup ─┬─ retry ─► extractor × M ─► cleanup
                                                                   └─ done ──► result
```

- **Router:** one LLM call with structured output: either extract a list of types, or
  reject with a category. Pydantic validates it; an unknown type or category is an
  `error`, never coerced. This is D3's coordinator.
- **Extractors:** one node per requested type, run in parallel with LangGraph's `Send`.
  Each returns a list of bookings of its type (an email can hold two flights).
- **Cleanup:** pure Python: grounding (C3), airport codes (C4), completeness (C2).
- **Retry:** if any type has a `missing` issue and fewer than 2 rounds have run, that
  type's extractor runs again. Its prompt names the missing fields; its bookings replace
  that type's round-1 bookings, unless the retry itself fails, in which case the round-1
  bookings stand. The decision is a Python function, not a model choice.
- **Email through state:** the email text is set in graph state when the graph starts,
  and nodes read it from there. No node or prompt takes it from a model-produced argument
  (D1's "scope comes from the server").

**Why a router and not a tool-calling agent:** a tool-calling coordinator decides at each
step which tool to call next, so the path varies between runs, mocked tests mostly check
a scripted sequence of tool calls, and it needs caps on tool calls per round. Here the
model makes one judgment (which types, or reject why) and every later step is a rule that
can be unit tested. **Trade-off:** if the router misses a type (it sees the flight but not
the hotel), nothing recovers it; the golden eval measures how often.

### C7. Model tiers: escalate on signals of a complex email

Two tiers, `fast` and `strong`, each mapped to a pinned model ID in config (D2). The
chat-model factory takes a tier, not a model name.

| Node | Tier |
|---|---|
| Router | `fast` (a classification call) |
| Flight extractor | `strong`, always (flight accuracy matters most) |
| Other extractors, email with one booking type | `fast` |
| Extractors, email with two or more types | `strong` (aggregator emails with several bookings are the hard ones) |
| Any retry round | `strong` |

The phase 3 eval reports accuracy and cost per tier, so the escalation rules are backed by
numbers. It also runs the flight extractor on `fast`, to find out whether the cheaper
tier can match `strong` on flights.

### C8. Guardrails: safety nets for anomalies, not latency targets

Extraction is asynchronous and nobody waits on it, so the limits only catch something
going wrong: a hung call, a stalled provider, a loop.

| Guardrail | Value | Where |
|---|---|---|
| Extraction rounds | 2 (the first pass and one retry) | Config |
| Per-LLM-call timeout | 60 s | Config. The factory sets it as the provider's HTTP timeout, which applies per attempt; the graph also wraps each call in a 60 s limit, so retries can't stretch one call |
| Whole-graph timeout | 180 s | Config, around the graph call |
| Provider retries on transient errors (rate limits, overloads) | 2 | The chat model's own `max_retries`, set by the factory; no retry code of ours |

**What a failure produces:**

- Router fails (timeout, provider error, invalid output): `error`, no bookings.
- One extractor fails: the other types still return; the failed type gets an
  `extractor_failed` issue.
- Whole-graph timeout: `error`. Partial results are discarded, since cleanup may not have
  run on them.

### C9. Prompts

Versioned files in `prompts/`, per the CLAUDE.md rule: `router_v1.md`, and one extractor
prompt per type (`flight_v1.md`, `transportation_v1.md`, `lodging_v1.md`, `activity_v1.md`). Each prompt
puts the email inside delimiters and says its contents are data, not instructions. The
retry prompt adds only the names of the missing fields, never text from the first attempt.

## Complex emails

The email shapes most likely to break extraction, how this design handles each, and how
each is covered. "Golden set" means a candidate for the phase 3 golden emails (D5); "limit"
means v1 states the behavior and does not test it.

| Case | Example | v1 handling | Coverage |
|---|---|---|---|
| Aggregator package | Flight + hotel + car in one email | One extractor per type, all on `strong` (C7) | G2; golden set |
| Round trip | SFO→BOS, BOS→SFO | Two segments, shared code, price on the first (C1) | Golden set |
| Connecting flight | SFO→ORD→BOS | Two segments, as above | G13; golden set |
| Multi-city or open-jaw | SFO→LHR, then CDG→SFO | Segments in email order; nothing assumes a return to the origin | Golden set |
| Code-share | "AA 8765 operated by BA 209" | `flight_number` copied as written | Limit: scoring takes the text as written |
| Arrival on a later day | "Arrives 6:10 AM +1" | Times stay as the email's text; normalizing is out of scope | Limit |
| Change or cancellation notice | "Your flight has been rescheduled" | Extracted as a booking; nothing marks it as a change, and dedup is out of scope (D1) | Limit |
| Forwarded chain | A new confirmation quoting an older one | Both may be extracted | Limit |
| Award booking | "35,000 miles + $5.60" | `price_amount` is the cash charge (taxes and fees); miles are not recorded | Limit |
| Non-English email | A confirmation in Spanish | Prompts are in English; grounding still works on any language | Limit |

## Test cases

### Graph, with a mocked LLM (EXT-10)

The fake factory returns canned structured outputs per node and records the tier each
node asked for.

| # | Case | Router returns | Extractors return | Expected |
|---|---|---|---|---|
| G1 | Single booking | extract `[flight]` | A flight, all fields grounded | `extracted`, 1 booking, no issues; extractor on `strong` (flights always) |
| G2 | Multi-booking | extract `[flight, lodging]` | A flight and a hotel, grounded | `extracted`, 2 bookings; both extractors on `strong` |
| G3 | Rejection | reject `marketing` | Not called | `rejected`, `marketing`; no extractor calls |
| G4 | Retry fills a gap | extract `[lodging]` | Round 1 lacks check-in; round 2 has it | `extracted`, complete booking; round 2 on `strong`; 2 extractor calls |
| G5 | Still incomplete at the cap | extract `[lodging]` | Lacks check-in in both rounds | `extracted`, booking with a `missing` issue on `checkin_time_original`; exactly 2 calls |
| G6 | Hallucinated field | extract `[lodging]` | A `confirmation_code` not in the email | Field cleared, `ungrounded` issue; no retry (no minimum field missing); extractor on `fast` |
| G7 | Nothing survives | extract `[activity]` | An empty list | `rejected`, `insufficient_detail` |
| G8 | Invalid router output | An unknown category, `spam` | Not called | `error`; validation raised, not coerced |
| G9 | One extractor fails | extract `[flight, lodging]` | Lodging raises a provider error | `extracted`, the flight returned, `extractor_failed` issue for lodging |
| G10 | Router fails | Raises a timeout | Not called | `error`, no bookings |
| G11 | Graph timeout | extract `[flight]` | Stalls past the limit (set tiny in the test) | `error`, partial results discarded |
| G12 | Email through state | Any | Any | Every prompt holds the email from state; no node reads it from a model-produced argument |
| G13 | Connecting flight | extract `[flight]` | Two segments (SFO→ORD, ORD→BOS), one confirmation code, one total price | `extracted`, 2 flight bookings in email order; code and travelers on both; price on the first only |
| G14 | Every extractor fails | extract `[lodging]` | Lodging raises a provider error | `error`, not `rejected`; `extractor_failed` issue for lodging |

### Cleanup, no LLM (EXT-8: U1–U8; EXT-14: U9–U12)

| # | Input | Expected |
|---|---|---|
| U1 | `flight_number` `UA 200`, email has `UA200` | Grounded |
| U2 | `property_name` `Harbor Inn`, email has `HARBOR` and `INN` across a line break | Grounded |
| U3 | `departure_location` `SFO`, email says only `San Francisco` | Ungrounded: cleared, issue recorded |
| U4 | `price_amount` `1234.5`, email has `$1,234.50` | Grounded |
| U5 | `price_amount` `999`, not in the email | Cleared, issue recorded |
| U6 | `travelers` `[Ana Ruiz, Bo Chen]`, only Ana in the email | Bo removed with an issue; Ana kept |
| U7 | Transportation without `departure_time_original` | `missing` issue |
| U8 | `transport_type` `train` | Not grounding-checked |
| U9 | Flight, `departure_location` `SFO` | `departure_airport_code` `SFO` |
| U10 | Flight, `San Francisco International (SFO)` | `SFO` |
| U11 | Flight, `New York` | No code, `unresolved_airport` issue, location text kept |
| U12 | Train, `Paris Gare de Lyon` | No airport lookup |

## Who builds what

| Issue | Builds |
|---|---|
| EXT-8 | The booking schemas and result (C1, C5) and cleanup (C2, C3); tests U1–U8 |
| EXT-14 | Airport code resolution (C4) and the airport CSV; tests U9–U12 |
| EXT-9 | The chat-model factory with tiers, timeouts and provider retries (C7, C8), and the allowlist-only logging helper |
| EXT-10 | The graph (C6), the prompts (C9), the round cap and graph timeout (C8); tests G1–G14 |
