# PR-02: smoke tests and the three page defects

Goal: each page renders for each role, and a test stops a page that does not compile.

| Item | Value |
| --- | --- |
| Branch | `pr-02-smoke-fixes` |
| Depends on | PR-01 |
| Defects closed | B1, B4 |
| User review before merge | no |

## Read first

- `templates/incidents/detail.html` and `templates/incidents/trace.html`, lines 1 to 5 and the last 5 lines.
- `templates/base.html`, lines 195 to 215.
- `accounts/permissions.py` and `tests/conftest.py`.

## Present state

Line 1 of both incident templates holds a stray `{% endwith %}` tag, in the place of no tag at all.

```django
{% extends "base.html" %}{% block title %}{{ inc.title }}{% endwith %}
{% endblock %}{% block content %}
{% with role=request.membership.role %}
```

`templates/base.html` has a logout link that sends GET.
Django 5 accepts only POST on `LogoutView`, so the link returns 405.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `tests/test_templates.py` | create | Compiles each template file |
| `tests/test_smoke.py` | create | Opens each GET page for each role |
| `templates/incidents/detail.html` | edit | Remove the stray tag in line 1 |
| `templates/incidents/trace.html` | edit | Remove the stray tag in line 1 |
| `templates/base.html` | edit | Logout becomes a POST form |
| `pyproject.toml` | edit | `fail_under = 80`, for the case that PR-01 lowered it |

## Steps

1. Write `tests/test_templates.py`, and run it. Make sure that two templates fail.
2. Write `tests/test_smoke.py`, and run it. Make sure that the incident pages and the logout test fail.
3. Remove `{% endwith %}` from line 1 of the two incident templates.
4. In both templates, make sure that the `{% with %}` tag of line 3 still has one closing tag.
5. Replace the logout link in `templates/base.html` with the form below.
6. Add one CSS rule to the inline style block, so that the button looks like the other menu links.
7. Run the full test suite.

```django
<form method="post" action="{% url 'logout' %}" class="logout-form">{% csrf_token %}
  <button type="submit" class="navlink-button">Đăng xuất</button>
</form>
```

## Tests

`tests/test_templates.py`:

```python
TEMPLATE_DIR = Path(settings.BASE_DIR) / "templates"
NAMES = sorted(str(p.relative_to(TEMPLATE_DIR)) for p in TEMPLATE_DIR.rglob("*.html"))


@pytest.mark.parametrize("name", NAMES)
def test_template_compiles(name):
    get_template(name)
```

`tests/test_smoke.py` holds one table of pages.
Each row has the URL name, the URL arguments, and the action that the view asks for today.
The value `None` means that a login is sufficient.

```python
PAGES = [
    ("home", {}, None),
    ("receiving", {}, "receiving.create"),
    ("receiving_new", {}, "receiving.create"),
    ("batches", {}, "batch.create"),
    ("batch_new", {}, "batch.create"),
    ("sessions", {}, "session.create"),
    ("session_new", {}, "session.create"),
    ("samples", {}, "sample.create"),
    ("sample_new", {}, "sample.create"),
    ("exceptions", {}, "exceptions.view"),
    ("trace_explorer", {}, "trace.view"),
    ("trace_forward", {"lot_id": "LOT"}, "trace.view"),
    ("trace_backward_session", {"session_id": "SESSION"}, "trace.view"),
    ("trace_backward_meal", {"meal_id": "MEAL"}, "trace.view"),
    ("incident_list", {}, "trace.view"),
    ("incident_new", {}, "incident.create"),
    ("incident_detail", {"pk": "INCIDENT"}, "trace.view"),
    ("incident_transition", {"pk": "INCIDENT"}, "incident.transition"),
    ("incident_trace", {"pk": "INCIDENT"}, "trace.view"),
    ("incident_holds", {"pk": "INCIDENT"}, "trace.view"),
    ("hold_new", {"pk": "INCIDENT"}, "hold.manage"),
    ("incident_notify", {"pk": "INCIDENT"}, "notify.send"),
    ("evidence_list", {}, "evidence.view"),
    ("evidence_new", {}, "evidence.create"),
    ("incident_report", {"pk": "INCIDENT"}, "report.view"),
    ("audit_list", {}, "report.view"),
]
```

The test replaces `LOT` with the id of the lot `LOT-HP-0610-A`.
It replaces `SESSION` with the id of the session with the roster `R-D1`.
It replaces `MEAL` with the id of the first meal of that session, and `INCIDENT` with the id of the one seed incident.

| Test | Asserts |
| --- | --- |
| `test_template_compiles[name]` | `get_template(name)` raises no error, for each template file |
| `test_pages_render_for_role[role]` | For each row, the status is 200 for an allowed role and 403 for the other roles |
| `test_anonymous_user_goes_to_login` | For each row, an anonymous GET returns 302 to `/accounts/login/` |
| `test_logout_needs_post` | A GET on `logout` returns 405, and a POST returns 302 and ends the session |
| `test_menu_has_logout_form` | The home page holds a form with `method="post"` and the logout URL as its action |

`test_pages_render_for_role` runs one time for each of the seven roles.
It uses the `seeded` fixture one time, opens all rows in a loop, and collects each wrong status in a list.
It asserts that the list is empty, so one run shows all wrong pages.
This design keeps the seed cost at seven runs.

The allowed roles come from `accounts.permissions.can(role, action)`.
PR-08 changes this test to the `Policy` table.

## Proof

- [ ] Unit: before step 3, `uv run pytest tests/test_templates.py tests/test_smoke.py` fails for the two incident templates and for logout.
- [ ] Unit: after step 6, `uv run pytest` passes with no failure, and coverage is 80% or more.
- [ ] Live: log in as `demo_incident_manager`, open `/incidents/1/`, and open `/incidents/1/trace/`. Pass: both pages show the incident title.
- [ ] Live: select the logout button. Pass: the login page shows, and `/` then redirects to the login page.
- [ ] Perf: skip, because no hot path changes. The test suite time stays under 60 s.

## Do not

- Do not change a permission or a view in this PR.
- Do not repair other defects that the smoke test shows. Report them, and add them to `overview.md`.
