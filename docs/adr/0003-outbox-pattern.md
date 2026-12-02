# ADR 0003 — Outbox pattern for events

**Status:** Accepted (Dec 2026)

## Context
When a file version is saved, a worker must start ingestion, and later a `file.ready` webhook must go out. If we write to the database and then send to SQS as two separate steps, a crash in between either loses the event or sends an event for a change that was rolled back.

## Decision
Write the business change **and** an `outbox_events` row in the **same transaction**. A publisher reads unpublished rows, sends them to SQS, and sets `published_at`.

## Consequences
- No lost events, no events for rolled-back changes.
- Delivery is **at least once**: consumers must be idempotent (keyed by event id).
- Publisher runs on a schedule (EventBridge, every minute) plus a direct trigger after commit for low latency.
