# ADR 0003: A custom user model, and one membership for each user

Status: Accepted

## Context

Django cannot change the user model after the first migration without pain.
A user needs a role and an organization, and the product has no user who works for two organizations.

## Decision

`accounts.User` extends `AbstractUser` and holds the flag `must_change_password`.
`Membership` links one user to one organization with one role.
The middleware `MembershipMiddleware` puts the membership and the organization on each request.

## Consequences

- The organization of a request is never a parameter that a user can change.
- A user who works for two organizations needs two accounts. This is out of scope.
- A role change is a change of one membership row, and only `ORG_ADMIN` can make it.
