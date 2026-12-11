# ADR 0008: Simulated notifications only

Status: Accepted

## Context

A real message to a supplier, an authority, or a site can have legal weight.
The pilot has no contract for an SMS, a Zalo, or an email service.

## Decision

`NotificationService` records each notification with its audience, its text, and a log.
`SimulatedNotifier` delivers it and sets `simulated_external` for an external audience.
The pages label such a notification as simulated.
An external notification is blocked while the incident is in `REPORTED`.

## Consequences

- The record shows what the kitchen planned to send, and when.
- A person must send the real message by another channel.
- The `Notifier` protocol allows a real sender later without a change in the service.
