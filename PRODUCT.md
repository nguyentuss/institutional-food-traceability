# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Kitchen staff and storekeepers (Vietnamese-speaking, mobile, time-pressed, capture at moment of work); site/shift managers (confirm headcounts, execute holds); food-service + incident managers (trace exposure, coordinate holds/notifications, compile authority dossier); authority inspectors (read-only evidence/report).

## Product Purpose
Answer two time-critical questions after a suspected food-safety event: which source lots went into meals already served, and who ate them — with uncertainty explicit. Replace the 3-step paper logbook (`kiểm thực ba bước`) and retained-sample (`lưu mẫu`) rows, never run parallel to them.

## Flow
Receive, lots, prep, meal, session, incident, trace, hold, evidence, report. `ORG_ADMIN` manages users only.

## Non-goals
ERP or POS, a national platform, lab verdicts, AI or OCR or sensors, blockchain.

## Positioning
Kitchen-level lineage (lot→batch→meal→session→group) fused with incident coordination (holds, gated notifications, evidence timeline) under missing/uncertain records. Upstream systems stop at the plant dock; downstream starts at menu/POS; nothing covers the kitchen middle.

## Operating Context
Single catering operation (1–2 kitchens, multiple serving lines). Receiving 06:10 rush; batch cooking; fixed serving sessions with roster lists + headcounts; night holdover (one batch → many sessions). Incident flow: care first, report internal, verify common meal + samples, trace, hold, notify per gate, resolve, document.

## Capabilities and Constraints
Django 5 + SQLite WAL + server templates; no JS build step (binding). Roles: KITCHEN_STAFF, STOREKEEPER, SITE_MANAGER, FOOD_SERVICE_MANAGER, INCIDENT_MANAGER, AUTHORITY_READONLY (zero POST), ORG_ADMIN. Provenance: CONFIRMED, PROBABLE, UNCERTAIN, MISSING, CONFLICTING, OUTDATED. Incident: REPORTED→UNDER_INVESTIGATION→CONTAINED→RESOLVED→DOCUMENTED + FALSE_ALARM. Holds confirm only on photo/ack; overdue→ESCALATED. External notify from REPORTED rejected by construction. Lab docs attached, never interpreted. Append-only audit. [INFERENCE: kitchen devices may be offline/low-end — keep pages light, system fonts, no webfont dependency.]

## Brand Commitments
Name KitchenTrace Respond. Vietnamese primary UI; regulation terms verbatim. Explicit-gap language (`THIẾU (MISSING)`). SIMULATED label on demo external endpoints. No verdict language (never contaminated/safe/guilty).

## Evidence on Hand
Seeded An Phát Catering dataset (`seed_demo --seed 42`): 5 suppliers, 24 deliveries, 30+ batches, 14 meals, 23 sessions, 7 defect types; demo incident INC-0610-01. Ground-truth evaluation via `manage.py evaluate`.

## Product Principles
1. Uncertainty is data: Missing renders as a gap, never silence.
2. Replace one paper artifact at a time; capture must be faster than paper.
3. The system determines exposure and response completeness — never safety verdicts.
4. Every consequential state change needs evidence + owner + audit trail.

## Accessibility & Inclusion
WCAG AA: contrast, keyboard, focus, labels, non-color status cues. 44px kitchen touch targets. Works at 360px width.
