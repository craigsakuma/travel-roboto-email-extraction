# Travel Roboto Email Extraction

A standalone service that turns a booking confirmation email into structured itinerary
data. A LangGraph coordinator routes each email to transportation, lodging, and activity
extractors, and Python validates and assembles the result.

**Status:** design in draft; implementation in progress.

## Docs

- [Service design](docs/superpowers/specs/2026-12-03-email-extraction-design.md): scope,
  architecture, evaluation, and the dev → staging → prod promotion path.
