# PR-13: passwords, lockout, sessions, second factor, and user management

Goal: an organization manages its own users, and a stolen or weak password does less damage.

| Item | Value |
| --- | --- |
| Branch | `pr-13-auth` |
| Depends on | PR-08 |
| Defects closed | the login risks of `overview.md` |
| User review before merge | yes, for the new screens |

## Read first

- Sections 5, 6, 7, and 12 of `contracts.md`.
- `kitchentrace/accounts/` in full, and `templates/accounts/login.html`.
- The documents of the installed versions of `django-axes` and `django-otp`.

## Dependencies

| Package | Use |
| --- | --- |
| `argon2-cffi` | Argon2 password hashes |
| `django-axes` | Lockout after failed logins |
| `django-otp` | One-time codes from an authenticator app, and backup codes |
| `segno` | The QR code of the setup page as inline SVG |

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/accounts/models.py` | edit | `User.must_change_password` |
| `kitchentrace/accounts/migrations/0002_*.py` | create | The new field |
| `kitchentrace/accounts/services.py` | create | `UserAdminService` |
| `kitchentrace/accounts/forms.py` | create | `UserCreateForm`, `UserUpdateForm`, `OtpSetupForm`, `OtpTokenForm` |
| `kitchentrace/accounts/views.py`, `urls.py` | edit | The seven views of section 6 with the mark PR-13 |
| `kitchentrace/accounts/middleware.py` | edit | Three new middleware classes |
| `kitchentrace/accounts/signals.py` | create | Stores the login time in the session |
| `kitchentrace/accounts/management/commands/create_org_admin.py` | create | Creates an organization and its first admin |
| `kitchentrace/settings/base.py`, `test.py` | edit | See the configuration table |
| `templates/accounts/` | create | `password_change.html`, `user_list.html`, `user_form.html`, `user_created.html`, `otp_setup.html`, `otp_verify.html`, `locked.html` |
| `templates/base.html` | edit | Account menu: password, second factor, and users for a role with `can.USER_MANAGE` |
| `tests/views/routes.py` | edit | Seven rows |

## Routes

| URL name | View | Access |
| --- | --- | --- |
| `password_change` | `PasswordChangeView` | each user with a login |
| `otp_setup` | `OtpSetupView` | each user with a login |
| `otp_verify` | `OtpVerifyView` | each user with a login |
| `user_list` | `UserListView` | `user.manage` |
| `user_new` | `UserCreateView` | `user.manage` |
| `user_edit` | `UserUpdateView` | `user.manage` |
| `user_reset_password` | `UserPasswordResetView`, POST only | `user.manage` |

## Configuration

| Topic | Target behavior |
| --- | --- |
| Hashes | Argon2 is the first entry of `PASSWORD_HASHERS`. The present hashers stay after it, so old passwords still work |
| Password rules | Four validators: similarity to the user, 12 characters or more, common passwords, and numeric only |
| Lockout | Five failed logins for one user name and address lock that pair for 15 minutes. A success resets the count |
| Lockout page | Status 429 with `templates/accounts/locked.html` |
| Idle limit | `KT_SESSION_IDLE_SECONDS`, default 1800 |
| Session limit | 8 hours from the login, also with activity |
| Second factor | Necessary for each role in `KT_OTP_REQUIRED_ROLES`. The default is `ORG_ADMIN`. Each other user can turn it on |
| Tests | The test configuration turns the lockout off. The lockout tests turn it on |

Middleware order after `AuthenticationMiddleware`:

```python
("django_otp.middleware.OTPMiddleware",)
("axes.middleware.AxesMiddleware",)
("kitchentrace.accounts.middleware.MembershipMiddleware",)
("kitchentrace.accounts.middleware.SessionLimitMiddleware",)
("kitchentrace.accounts.middleware.PasswordChangeRequiredMiddleware",)
("kitchentrace.accounts.middleware.OtpRequiredMiddleware",)
```

## Behavior

Sessions:

- A signal receiver for `user_logged_in` stores `kt_login_at` and `kt_last_seen` in the session.
- `SessionLimitMiddleware` logs the user out after the idle limit or the session limit, and redirects to the login page with a message.
- It writes `kt_last_seen` at most one time each 60 seconds.

Passwords:

- `PasswordChangeRequiredMiddleware` redirects a user with `must_change_password` to `password_change`.
- It lets the user reach `password_change`, `logout`, and static files only.
- After a successful change, the flag is off, and the session stays valid.

Second factor:

- `OtpRequiredMiddleware` sends a user with a device and an unverified session to `otp_verify`.
- It sends a user of a necessary role without a device to `otp_setup`.
- The setup page shows the QR code, the key as text, and eight backup codes one time. The user types one code to finish.
- The page for the code accepts a code of the app or one backup code. A backup code works one time.

User management:

```python
# kitchentrace/accounts/services.py
class UserAdminService(TenantService):
    def create_user(
        self, *, username: str, role: Role, full_name: str = "", email: str = ""
    ) -> tuple[User, str]:
        """Returns the user and a temporary password. Sets must_change_password."""

    def update_user(
        self, user: User, *, role: Role, is_active: bool, full_name: str, email: str
    ) -> User: ...
    def reset_password(self, user: User) -> str:
        """Sets a new temporary password and must_change_password. Removes each second factor device of the user."""
```

- The temporary password comes from `secrets.token_urlsafe(12)`. The result page shows it one time.
- Each method writes one audit entry: `user.create`, `user.update`, or `user.reset_password`. No entry holds a password.
- The list and the edit page show the users with a membership in the organization of the admin. Each other user id gives 404.
- `update_user` raises `DomainError` for a change that leaves the organization without an active `ORG_ADMIN`.
- An inactive user cannot log in.
- `manage.py create_org_admin --org NAME --username NAME` creates the organization for a new name, and one `ORG_ADMIN` user.
- The command prints the temporary password one time, and sets `must_change_password`. A new server has no other way to its first user.

## Steps

1. Add the four packages, and run `uv lock`.
2. Write the tests for the password rules and the lockout. Make sure that they fail.
3. Change the configuration for hashes, validators, and lockout.
4. Add the field, the signal, and `SessionLimitMiddleware`, with their tests.
5. Add the password change view and `PasswordChangeRequiredMiddleware`, with their tests.
6. Write `UserAdminService`, the forms, the four user views, and the templates, with their tests.
7. Add the second factor: the two views, the middleware, and the templates, with their tests.
8. Add the menu items and the route rows.
9. Take screenshots of the seven new pages for the user.
10. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_new_password_uses_argon2` | `tests/services/test_auth.py` | The stored hash starts with `argon2` |
| `test_weak_passwords_are_refused[case]` | `tests/views/test_auth.py` | A short, a common, and a numeric password each give a form error |
| `test_sixth_login_is_locked` | same | After five wrong passwords, the right password returns 429 |
| `test_lock_ends_after_15_minutes` | same | 16 minutes later, the right password logs in |
| `test_inactive_user_cannot_log_in` | same | The login page shows the error |
| `test_idle_session_ends` | same | 31 minutes after the last request, a GET redirects to the login page |
| `test_session_ends_after_8_hours` | same | With one request each 20 minutes, the first GET after 8 hours redirects to the login page |
| `test_forced_password_change` | same | Each page redirects to `password_change` until the change. Then the home page returns 200 |
| `test_admin_needs_second_factor_setup` | `tests/views/test_otp.py` | An `ORG_ADMIN` without a device gets a redirect to `otp_setup` on each page |
| `test_setup_needs_a_valid_code` | same | A wrong code keeps the device unconfirmed |
| `test_login_with_device_needs_code` | same | After the password, each page redirects to `otp_verify`. A right code opens the home page |
| `test_backup_code_works_one_time` | same | The second use of one backup code fails |
| `test_other_roles_do_not_need_a_device` | same | A `KITCHEN_STAFF` user without a device reaches the home page |
| `test_create_user_sets_flag_and_role` | `tests/services/test_user_admin.py` | The user has the role, the flag, and a usable temporary password |
| `test_reset_password_removes_devices` | same | The user has no device after the reset |
| `test_last_admin_cannot_be_removed` | same | `DomainError` for a role change and for a deactivation of the last active admin |
| `test_create_org_admin_command` | same | The command creates one organization and one active `ORG_ADMIN` with the flag |
| `test_audit_holds_no_password` | same | The temporary password is in no audit entry |
| `test_admin_sees_own_org_users_only` | `tests/views/test_user_admin.py` | The list leaves out a user of `other_org`, and the edit URL of that user returns 404 |
| `test_temporary_password_shows_one_time` | same | A second GET of the result page does not hold the password |

The time tests use `time_machine.travel`.
The tests for the second factor compute a code from the key of the device row.

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more.
- [ ] Unit: `uv run python manage.py check` prints no issue.
- [ ] Live: as `demo_org_admin`, finish the second factor setup, and then create a user with the role `STOREKEEPER`. Pass: the page shows a temporary password one time.
- [ ] Live: log in as the new user. Pass: the application forces a password change, and refuses `12345678`.
- [ ] Live: log out, and type six wrong passwords for the new user. Pass: the lockout page shows.
- [ ] Live: open `/accounts/users/` as `demo_kitchen_staff`. Pass: the styled 403 page shows.
- [ ] Perf: skip, because no hot path changes.
- [ ] Review: the user approves the screenshots before the merge.

In the first live step, compute the code in `manage.py shell` from the device row of the scratch database.

## Do not

- Do not write a password or a second factor key into a log, an audit entry, or a PR.
- Do not add password reset by email. The admin reset is the only reset path.
- Do not change the roles or the policy table, except the rows that section 5 already holds.
