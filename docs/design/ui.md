# User interface design

The interface is an operational tool for kitchen, site, and incident staff who work under time pressure.
The pages are server-rendered and use plain CSS.
The language is calm and states what is known and what is not.

## Principles

- The page is a ledger. Sections are separated by rules and not by cards, and a card never sits inside a card.
- One accent color is used, a deep kitchen green. The status colors are reserved for states.
- A status always has a label and a color, and never a color alone.
- A page header has the title and the status line on the left and the main action on the right.
- A table has a strong first column, muted secondary text, and a composed empty state.
- A form has fieldsets with legends, labels above the inputs, help text under the label, and inline errors.
- A kitchen action is at least 44 pixels high, and the defaults such as today and the own kitchen are filled in.
- Motion lasts at most 200 milliseconds and only on an interactive state. `prefers-reduced-motion` turns it off.
- Each page has a skip link, landmarks, `aria-current="page"`, real labels, and a visible focus ring.

## Tokens and files

| File | Holds |
| --- | --- |
| `static/css/tokens.css` | Colors, space, type, radius, and the focus ring |
| `static/css/base.css` | The reset, the page layout, the header, the menu, and the footer |
| `static/css/components.css` | The button, field, table, chip, alert, pagination, and lineage list |
| `static/css/pages.css` | The rules for one page only, such as the explorer drawing |

- The type is the system stack with four sizes, the weights 400, 600, and 700, and tabular numerals for figures.
- The radius is 6 pixels for controls and 8 pixels for panels. Borders are flat and 1 pixel wide.
- The space scale is 4, 8, 12, 16, 24, and 32 pixels. The content is at most 1080 pixels wide, and a reading page or a form is at most 860 pixels wide.
- A page holds no `style` element, no `style` attribute, and no inline script. A test makes sure of it.
- Shared markup lives in `templates/components/`.
- The source text is Vietnamese, and `locale/en/LC_MESSAGES/django.po` holds the English text.

## Status vocabulary

A filled chip shows the provenance of data, which is a doubt about a record.
An outline chip shows the work state of a hold, which is the urgency of an action.

| State | Look |
| --- | --- |
| `CONFIRMED` | Green |
| `PROBABLE` | Sage |
| `UNCERTAIN` | Amber |
| `MISSING` | Gray with a dashed outline |
| `CONFLICTING` | Red |
| `OUTDATED` | Gray with a strikethrough |

The provenance filter in `kitchentrace/core/templatetags/kitchen.py` shows the Vietnamese label and keeps the code for tests and audit.
Never write the phrases that the wording list bans, which are in `kitchentrace/core/wording.py`.

## Lineage drawing

The explorer at `/trace/` is the main surface.
The server computes a nested tree, and `static/js/explorer.js` adds the highlight and the side panel.
A node shows its type, its label, and a short provenance text.
An edge never relies on color alone.

| Provenance | Edge |
| --- | --- |
| `CONFIRMED` | Solid and thick |
| `PROBABLE` | Solid and thin |
| `UNCERTAIN` | Dashed |
| `MISSING` | Fine dashes, with a gap node |
| `CONFLICTING` | Solid, with a triangle marker |
| `OUTDATED` | Dotted |

## Information architecture

The menu groups the pages as the overview, the daily operations, the trace and its exceptions, the incidents, and the records.
The server hides a menu item that the role cannot use, and the view refuses the request again.
The pages for evidence and the report are in the menu.

## Strings that tests need

- The exception headings keep their text, for example `Lô thiếu mã` and `Mẫu chưa liên kết`.
- The dossier renders `MISSING` for a gap.
- A kitchen page has no link to `/admin`.

## Anti-goals

- No grid of KPI figures, no decorative chart, and no gradient.
- No modal for a simple action.
- No chat assistant.
