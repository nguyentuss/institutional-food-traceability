# ADR 0006: An audit log with a hash chain for each organization

Status: Accepted

## Context

An authority or a supplier can dispute what the kitchen did and when.
The log must show that no entry was changed or removed after the fact.

## Decision

Each action writes an `AuditEntry` with a sequence number for its organization.
The hash of an entry is the SHA-256 of the previous hash and the canonical JSON of the entry.
`AuditEntry` refuses an update and a delete, also through a queryset.
The command `verify_audit_chain` walks the chain and reports a break.

## Consequences

- A change in an old entry breaks the hash of each later entry.
- The chain of one organization is independent of the others.
- The dossier of an incident holds the digest of its content, so a reader can compare two copies.
- A hash chain shows a change but does not stop a database owner who rewrites the whole chain.
