# PR-14: static files, shared partials, and two languages

Goal: one place holds each style and each text, and no page holds inline code.

| Item | Value |
| --- | --- |
| Branch | `pr-14-ui-foundation` |
| Depends on | PR-12, PR-13 |
| Defects closed | none. This PR prepares PR-15, PR-16, and PR-17 |
| User review before merge | yes, for the screenshots |

## Read first

- `DESIGN.md`, for the colors, the type scale, and the tone.
- `templates/base.html` in full. Lines 9 to 175 hold the inline CSS.
- `templates/trace/explorer.html`, for the inline script and the inline style block.
- Each template: `grep -rn -e '<style' -e '<script' -e ' style="' -e ' on[a-z]*="' templates`.

## Present state

- Each page carries 11,380 bytes of inline CSS.
- The explorer page holds an inline script.
- No template uses a translation tag, and the text is Vietnamese only.
- Each form template writes its own label and field markup.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `static/css/tokens.css` | create | Custom properties for color, space, type, radius, and focus ring |
| `static/css/base.css` | create | Reset, typography, page layout, header, menu, footer |
| `static/css/components.css` | create | Button, field, table, chip, alert, pagination, empty state, lineage list |
| `static/css/pages.css` | create | Rules for one page only, such as the explorer drawing |
| `static/js/explorer.js` | create | The explorer script, moved without a behavior change |
| `static/js/htmx.min.js`, `static/js/VENDOR.md` | create | One fixed htmx version, with its version, source URL, and SHA-256 |
| `templates/base.html` | rewrite | Links to the static files. No inline code |
| `templates/components/` | create | See the partial table |
| `templates/400.html`, `403.html`, `403_csrf.html`, `404.html`, `500.html` | create or edit | Page style. `500.html` uses no context variable |
| each page template | edit | Uses the partials and the translation tags |
| `kitchentrace/core/templatetags/kitchen.py` | edit | Inclusion tag `status_chip` |
| `kitchentrace/settings/base.py` | edit | Static folders, languages, `LocaleMiddleware`, `CSRF_FAILURE_VIEW` |
| `kitchentrace/urls.py` | edit | `set_language`, and the four error handlers |
| `locale/en/LC_MESSAGES/django.po`, `django.mo` | create | English text for each message |
| `.github/workflows/ci.yml` | edit | Installs `gettext`, and fails for a message file that is out of date |
| `README.md` | edit | One screenshot of the home page |
| `tests/e2e/conftest.py`, `tests/e2e/test_base_pages.py` | create | The base for browser tests. See the section below |
| `pyproject.toml` | edit | Dev dependencies `polib`, `pytest-playwright`, and `axe-playwright-python`. The marker `e2e` |

Ask the user before the download of `htmx.min.js`, and name the version and the source URL.
Ask the user also before the download of the Chromium browser for Playwright.

## Browser test base

PR-16, PR-17, and PR-18 add browser tests, so this PR adds the shared base.

- `pyproject.toml` registers the marker `e2e`, and `addopts` gets `-m "not e2e"`.
- `uv run pytest -m e2e` runs the browser tests against the live server fixture of `pytest-django`.
- `tests/e2e/conftest.py` gives the fixtures `login_as(page, user)` and `axe_scan(page)`.
- `axe_scan` returns the serious and critical violations of the page.
- `tests/e2e/test_base_pages.py` holds the two tests of the table below.
- CI gets no browser job in this PR. PR-18 adds it.

## Partials

| Partial | Input | Output |
| --- | --- | --- |
| `components/field.html` | `field` | Label, control, help text, and errors, with `aria-describedby` and `aria-invalid` |
| `components/form_errors.html` | `form` | The non-field errors in one alert with `role="alert"` |
| `components/status_chip.html` | `value` | The label of a provenance or a state, with one class for each value |
| `components/pagination.html` | `page_obj` | Links for the first, previous, next, and last page |
| `components/empty_state.html` | `title`, `hint`, `action_url`, `action_label` | One block for an empty list |
| `components/messages.html` | `messages` | Each Django message in an alert |
| `components/page_header.html` | `eyebrow`, `title`, `actions` | The page title block with one `h1` |

A chip always shows a text label, so color is never the only signal.

## Rules for the base template

- The `html` element has the `lang` of the active language.
- The first link of the page is a skip link to `<main id="main">`.
- The menu marks the present page with `aria-current="page"`.
- The body element carries the CSRF token for htmx in `hx-headers`.
- The footer holds a POST form for `set_language` with the two languages.
- Each script tag has a `src` attribute and `defer`. Data for a script uses `json_script`.
- At 360 px width, no page scrolls sideways, and each control is 44 px or larger.

## Languages

- The source text stays Vietnamese. `LANGUAGE_CODE` stays `vi`.
- `LANGUAGES` holds `vi` and `en`, and `LOCALE_PATHS` holds `locale/`.
- Wrap each visible text in a template with `{% translate %}` or `{% blocktranslate %}`.
- Wrap each visible text in Python with `gettext_lazy`.
- Run `uv run python manage.py makemessages -l en`, and write the English text for each entry.
- Run `uv run python manage.py compilemessages`, and commit both files.
- The CI lint job runs both commands and then `git diff --exit-code locale/`.

## Steps

1. Record the HTML size of the eight main pages on `main` with the test below, and note the numbers.
2. Take the 16 screenshots on `main`: eight pages at 360 px and at 1280 px.
3. Write `tests/views/test_no_inline_code.py`. Make sure that it fails.
4. Move the inline CSS into the four CSS files. Start with a plain move, and then remove dead rules.
5. Move the explorer script into `static/js/explorer.js`.
6. Rewrite `base.html`, and write the partials.
7. Change each page template to the partials, one folder at a time. Run the tests after each folder.
8. Write the error pages and the handlers.
9. Add the translation tags, and write the English message file.
10. Take the 16 screenshots on the branch, and give both sets to the user.
11. Run the proof commands.

The eight main pages are `/`, `/receiving/`, `/receiving/new/`, `/exceptions/`, `/trace/?lot=<pork id>`, `/incidents/1/`, `/incidents/1/holds/`, and `/incidents/1/report/`.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_page_has_no_inline_code[route]` | `tests/views/test_no_inline_code.py` | No `<style`, no `style=` attribute, no event attribute, and no script tag without `src`, except `application/json` |
| `test_each_static_path_exists` | same | `finders.find()` returns a file for each `{% static %}` path in the templates |
| `test_templates_have_no_plain_text` | `tests/unit/test_i18n.py` | A scan finds no Vietnamese letter outside a translation tag in a template |
| `test_english_catalog_is_complete` | same | `polib` finds no empty entry and no fuzzy entry in the English file |
| `test_page_renders_in_english[route]` | `tests/views/test_i18n.py` | With the language `en`, the menu shows `Deliveries`, and the `lang` attribute is `en` |
| `test_language_switch_keeps_page` | same | A POST to `set_language` redirects to the page in `next` |
| `test_error_pages_use_page_style` | `tests/views/test_errors.py` | With `DEBUG` off, the 404 response links to `base.css` |
| `test_500_template_needs_no_context` | same | `render_to_string("500.html")` passes with an empty context |
| `test_csrf_failure_uses_page_style` | same | A POST without a token returns 403 with the styled page |
| `test_field_partial_links_errors` | `tests/views/test_components.py` | An invalid field has `aria-invalid="true"` and an `aria-describedby` that names the error element |
| `test_chip_shows_label_text` | same | The chip for `MISSING` holds the Vietnamese label |
| `test_login_page_passes_axe` | `tests/e2e/test_base_pages.py` | `axe_scan` returns no violation for the login page |
| `test_home_page_has_no_sideways_scroll_at_360` | same | At 360 px, the document width equals the window width |
| `test_html_size_does_not_grow[page]` | `tests/views/test_page_size.py` | The byte size of each main page is at most the number of step 1 |

The route tests read `tests/views/routes.py`, and open each GET route as a role with the permission.

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more.
- [ ] Unit: `grep -rn -e '<style' -e ' style="' templates` prints nothing.
- [ ] Unit: `uv run python manage.py collectstatic --noinput --dry-run` reports the files of `static/`.
- [ ] Unit: `uv run pytest -m e2e` passes.
- [ ] Live: open the eight main pages at 360 px and at 1280 px. Pass: no page scrolls sideways, and the browser console shows no error.
- [ ] Live: switch to English in the footer, and open four pages. Pass: the menu and the page titles show English text.
- [ ] Live: use the Tab key on `/receiving/new/`. Pass: the first stop is the skip link, and each stop shows a focus ring.
- [ ] Perf: the metric is HTML bytes for each main page. The baseline for `/trace/` is 65,558 bytes. Fail: a page grows.
- [ ] Perf: load `/` two times with the network panel open. Fail: the second load downloads a CSS file again with status 200.
- [ ] Review: the user accepts each difference between the two screenshot sets.

## Do not

- Do not change a form, a flow, or the page structure. PR-16 and PR-17 own those changes.
- Do not load a file from another host.
- Do not add a CSS framework or a JavaScript build step.
- Do not translate seed data or user data.
