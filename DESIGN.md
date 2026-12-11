# Design Language — KitchenTrace Respond

Design read: operational incident-response tool for kitchen/site/incident staff under time pressure; calm trust-first operational language; native CSS + structured lineage trees + tabular data. Mode: Operate.
Dials: VARIANCE 5 / MOTION 2 / DENSITY 5 (trust-first base 3/2/5 + overhaul bump on variance only; motion stays minimal — safety tool, feedback-only animation).

## Visual thesis
A serious operational instrument: ledger-like, left-aligned, sectioned by rules not cards. The differentiator is how lineage + uncertainty + response read at a glance. Restrained, human, legible; confident without flash.

## Tokens
- Ink `--ink:#1f2933` (tinted), muted `#5b6570`, line `#dfe4e8`, paper `#f7f8f7` (green-tinted gray), surface `#fff`.
- Accent (single): deep kitchen green `--acc:#0d5c40`, dark `#09422e`. No second accent.
- Status (always label + color, never color alone): CONFIRMED green, PROBABLE sage/olive, UNCERTAIN amber `#8a5a00` on `#fdf3df`, MISSING gray dashed outline, CONFLICTING red `#a4261c` on `#fbeae7`, OUTDATED strikethrough gray.
- Type: system stack; 4 sizes (1.35/1.05/0.95/0.82rem); weights 400/600/700; `tabular-nums` on all figures; sentence case; `text-wrap:balance` on headings.
- Shape: radius 6px controls / 8px panels; flat 1px borders, shadow only under topbar. No cards-in-cards: sections separated by rules.
- Spacing scale 4/8/12/16/24/32. Max width 1080px ops, 860px reading/forms.

## Composition rules
- Page header pattern: title + status line + primary action right; never centered.
- Eyebrows: max 1 per 3 sections (audit: use only on incident state + trace stage labels).
- One accent per page (the green); status colors reserved for states.
- Lineage > graph: vertical stepper with connector rail, grouped by stage (Lô→Mẻ→Món→Buổi→Nhóm); gap nodes dashed with explicit reason.
- Tables: strong primary column, secondary metadata muted, row hover, `aria-describedby` where useful; empty states composed, not blank.
- Forms: fieldsets with legends, labels above inputs, help below label, errors inline; kitchen actions ≥44px; defaults (today, own kitchen) prefilled.
- Motion: ≤200ms ease-out on interactive states only; `prefers-reduced-motion` disables; `:active{transform:translateY(1px)}`; visible `:focus-visible` ring.
- A11y: skip link, landmarks, `aria-current="page"`, real `<label>`, required markers, contrast AA.

## IA
Tổng quan (ops overview) / Vận hành (Tiếp nhận·Chế biến·Buổi ăn·Lưu mẫu) / Truy vết (Ngoại lệ) / Sự cố (list→case workspace: trace·holds·notify·report) / Hồ sơ (Minh chứng·Nhật ký·Dossier). Evidence/report enter nav; role-gated server-side as before.

## Anti-goals
No KPI grids, no decorative charts, no purple/blue gradients, no glassmorphism, no icon tiles, no modals for simple confirms, no chat/AI assistant, no analytics vanity.

## Critique resolutions (2026-09-16, dual-agent)
- Two chip vocabularies: filled `st-*` = provenance (data doubt); outline `hd-*` = hold work-state (action urgency). Legend line on case workspace.
- Bilingual provenance via `trace/templatetags/kitchen.py prov` filter ("Đã xác minh · CONFIRMED"); code retained for tests/audit.
- Exception rows deep-link to resolve surfaces (forward trace, samples, receiving, sessions, batches, batch-new).
- Incident trace opens with scope synthesis (chặng/khoảng trống/buổi + hold CTA); dossier §2 adds sessions + hold rollup; `@media print` strips chrome, forces black-on-white.
- Home exception links role-gated to match nav MATRIX (B P2-1). B P3s accepted as-is (aria-label inputs, layout-only inline styles).

## Visual lineage language (visual-first pass)
Explorer (`/trace/`) is the signature surface: server-computed nested tree
(`trace/tree.py`, additive over engine), SVG columns per stage, click node →
kin-highlight + side detail panel, focus mode dims chrome. No force graph.
Edge grammar (never color-alone): CONFIRMED solid 2.5 green; PROBABLE solid
thin 70% opacity; UNCERTAIN dashed amber; MISSING fine-dashed gray + diamond-gap
node; CONFLICTING solid red + triangular ! marker; OUTDATED dotted 60% opacity.
Nodes carry type+label+micro provenance text; arrowheads match edge family.
Incident command: scope flow strip (lô→mẻ→món→buổi→người), actions-vs-unknowns
columns, checklist glyphs ✓/!/○. Evidence uses time-rail; dashboard shows flow
strip + per-category health bars (counts only, no fake KPIs). Motion: 180ms
opacity fades on highlight; reduced-motion disables.

## Where the styles and texts live (PR-14)

- `static/css/tokens.css` holds the colors, space, type, radius, and focus ring.
- `static/css/base.css` holds the reset, the page layout, the header, the menu, and the footer.
- `static/css/components.css` holds the button, field, table, chip, alert, pagination, and lineage list.
- `static/css/pages.css` holds the rules for one page only, such as the explorer drawing.
- A page holds no `style` element, no `style` attribute, and no inline script.
- Shared markup lives in `templates/components/`.
- The source text is Vietnamese, and `locale/en/LC_MESSAGES/django.po` holds the English text.
