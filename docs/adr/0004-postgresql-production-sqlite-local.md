# ADR 0004: PostgreSQL in production, and SQLite for a local start

Status: Accepted

## Context

A local start must need no service, and a production stack must handle many writers and give a safe backup.
The ORM hides most of the difference.

## Decision

Production and CI use PostgreSQL 16.
A local start uses SQLite, and `DATABASE_URL` selects the database.
The lineage is stored as linked rows and read with a fixed number of queries. The project uses no graph database.

## Consequences

- A new developer starts with three commands and no server.
- A feature must work on both databases, and CI runs on PostgreSQL to catch a difference.
- The alternative for the lineage was Neo4j. The graph is small, so the cost of a second store is not justified.
