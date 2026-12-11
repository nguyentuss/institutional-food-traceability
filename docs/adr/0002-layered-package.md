# ADR 0002: One package with layers, and one service class for each use case group

Status: Accepted

## Context

The code must keep the tenant rule and the permission rule in one place each.
Rules written in each view or a package for each rule lead to gaps and to different answers for the same question.

## Decision

The code is one Python package, `kitchentrace`, with one Django app for each area.
A view handles HTTP only and calls a service.
A service class holds the use cases of one group, takes the organization, and writes the audit entry.
One table, `POLICY`, decides each permission, and a base queryset method, `for_org(org)`, starts each tenant query.
The workflow rules are data in a class, and a guard holds one rule.

## Consequences

- A reader finds a rule in one place, and a test can read the same table as the page.
- A new permission needs one row in `POLICY`, and a test fails until the row exists.
- A service call is the unit of a transaction, so the audit entry and the change commit together.
- The alternatives were rules written in each view and the package `django-guardian`. The first drifts, and the second is more than the project needs.
