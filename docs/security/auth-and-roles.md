# Authentication and roles

This page describes how a user signs in, how long a session lives, and which role can do what.
The threats and their controls are in [Threat model](threat-model.md).

## Login with the second factor

A user signs in with a user name and a password.
The password hasher is Argon2.
After five failed attempts for one user name and address, `django-axes` locks the pair for 15 minutes.

A user of a role in `KT_OTP_REQUIRED_ROLES` must use a one-time code.
The default list holds `ORG_ADMIN` only.
Any other user who has set up a device must also enter a code.
Until the code is accepted, `OtpRequiredMiddleware` sends the user to the code page or to the setup page.

```mermaid
sequenceDiagram
    actor user as User
    participant app as Application
    participant axes as Lockout
    participant otp as One-time code
    user->>app: POST login
    app->>axes: count the attempt
    axes-->>app: allowed
    app-->>user: session cookie
    user->>app: GET any page
    app->>app: PasswordChangeRequiredMiddleware
    alt temporary password
        app-->>user: redirect to the password page
    end
    app->>app: OtpRequiredMiddleware
    alt user has a device
        app-->>user: redirect to the code page
        user->>app: POST code
        app->>otp: test the code
        otp-->>app: accepted
    else role needs a code and no device
        app-->>user: redirect to the setup page
        user->>app: POST first code
        app->>otp: confirm the device
        otp-->>app: accepted
    end
    app-->>user: the page
```

## Session rules

- A session ends after `KT_SESSION_IDLE_SECONDS` without a request. The default is 1800 seconds.
- A session ends eight hours after the login, whatever the activity.
- A session ends when the browser closes.
- A user with a temporary password can reach only the password page and the logout page.
- The command `create_org_admin` prints a temporary password one time, and the user must change it at the first login.

## Roles and permissions

A user has one membership, and the membership holds one role.
The table `POLICY` in `kitchentrace/core/policy.py` is the only place that decides a permission.
A view names a permission and does not test a role.
The policy refuses any write permission for `AUTHORITY_READONLY` when the application starts.
The reason for one table is in [ADR 0002](../adr/0002-layered-package.md).

The table below is written by `manage.py export_diagrams`.

--8<-- "docs/security/generated/permission-matrix.md"
