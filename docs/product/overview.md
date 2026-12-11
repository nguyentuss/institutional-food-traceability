# Product overview

## Problem

After a suspected food safety event, a kitchen must say which source lots went into the meals that were served.
It must also say who ate those meals.
Today the answer is on paper in the three step logbook (`kiểm thực ba bước`) and in the retained sample (`lưu mẫu`) rows.
The links between a lot, a batch, a meal, and a serving session are often missing.

Upstream systems stop at the plant dock, and downstream systems start at the menu or the point of sale.
Nothing covers the kitchen middle.
KitchenTrace Respond captures the links in the kitchen, and it joins them with the incident response: holds, gated notifications, and an evidence timeline.

## Food flow

```mermaid
flowchart LR
  S[Supplier] --> D[Delivery]
  D --> L[Lot]
  L --> B[Batch]
  B --> M[Meal]
  M --> SS[Session]
  SS --> G[Eating group]
```

## Users

| Group | Work in the product |
| --- | --- |
| Kitchen staff and storekeepers | Capture at the moment of work, on a phone, under time pressure. They speak Vietnamese |
| Site and shift managers | Enter headcounts and carry out holds |
| Food service and incident managers | Trace exposure, coordinate holds and notifications, and compile the authority report |
| Authority inspectors | Read the evidence and the report. They cannot change data |
| Organization administrators | Manage users only |

The roles are in the page [Actors and use cases](actors-and-use-cases.md).

## Scope

The application answers the two questions with the uncertainty visible.
Each link carries one provenance state: `CONFIRMED`, `PROBABLE`, `UNCERTAIN`, `MISSING`, `CONFLICTING`, or `OUTDATED`.
A missing link shows as a gap, and never as silence.

An incident moves through these states: `REPORTED`, `UNDER_INVESTIGATION`, `CONTAINED`, `RESOLVED`, and `DOCUMENTED`.
An incident that has no basis ends in `FALSE_ALARM`.

- A hold becomes `CONFIRMED` only with a photo or an acknowledgement.
- An overdue hold moves to `ESCALATED`.
- An external notification from `REPORTED` is rejected by design.
- A lab document is attached and is never interpreted.
- The audit log is append only.

The system states exposure and the completeness of the response.
It never states that a food is safe, and it never names a person or a supplier as guilty.

## Non-goals

- Integration with an ERP or a point of sale system.
- A national platform, or an exchange between organizations.
- Lab verdicts.
- AI, OCR, sensors, and blockchain.

## Operating context

One catering operation runs one or two kitchens with several serving lines.
Receiving peaks at 06:10.
Batches are cooked in bulk, and serving sessions are fixed, with roster lists and headcounts.
At night, one batch can feed many sessions.

The demo dataset is the An Phát Catering operation.
It has five suppliers, 24 deliveries, more than 30 batches, 14 meals, and 23 sessions.
The demo incident is `INC-0610-01`.

## Terms

| Term | Meaning |
| --- | --- |
| Lot | A quantity of one product from one delivery, with a lot code or an internal proxy code |
| Batch | One cooking run that uses one or more lots |
| Meal | A dish that comes from one or more batches |
| Session | A fixed serving time on one line, with a roster list and a headcount |
| Hold | An order to stop the use of a lot, a batch, or a meal |
| Provenance | The state of trust in a link, from `CONFIRMED` to `OUTDATED` |

## Principles

1. Uncertainty is data. A missing link shows as a gap.
2. The product replaces one paper record at a time, and capture must be faster than paper.
3. The system finds exposure and the completeness of the response, and never a safety verdict.
4. Each consequential change needs evidence, an owner, and an audit entry.

## Quality limits

- The interface is in Vietnamese, and it keeps the regulation terms word for word.
- The pages work at a width of 360 pixels, with touch targets of 44 pixels.
- Pages stay light, with system fonts and no build step for scripts.
- Contrast, keyboard use, focus, and labels follow the WCAG level AA.
