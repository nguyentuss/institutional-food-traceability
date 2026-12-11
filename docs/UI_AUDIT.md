# UI Audit — KitchenTrace Respond (pre-redesign)

Scope: 27 Django templates + `templates/base.html` shell. No JS framework and no remote script.
Mode per Impeccable: Operate. Design read: operational incident-response tool for kitchen/site/incident staff under time pressure; calm trust-first language; native CSS + lineage trees + tabular data.

## Information architecture (current)
Single flat topbar: Trang chủ / Tiếp nhận / Chế biến / Buổi ăn / Ngoại lệ / Sự cố + login state. Evidence (`/evidence`, `/audit`) and report reachable only via deep links — no nav presence. No grouping; ops vs response vs records not separated. No active-page state.

## Findings
1. Home is a link list, not a command surface: answers none of what-happened/affected/uncertain/action/owner/evidence. (P0, IA)
2. Trace screens (signature feature) are raw 4-column dumps: hop type codes (`lot`, `gap`), raw provenance strings, no stage grouping, no gap emphasis. Uncertainty invisible at a glance. (P0)
3. Exceptions list names categories but not why-it-matters, severity, owner, or next action; no counts summary. (P1)
4. Incident detail is flat h2 soup: identity/situation/trace/actions/evidence/timeline undifferentiated; state shown as `[STATE]` text, no stepper. (P1)
5. Provenance shown as text or single-style chip only on some pages; no consistent semantic color; color-alone risk where chips exist. (P1, a11y)
6. Tables: every DB row, weak primary column, no tabular numerals, no empty states (blank tables). (P2)
7. Forms: `{{ form.as_p }}` dumps, no grouping, no progressive disclosure; help text raw. (P2)
8. One global `.card` wraps all content: card-in-card wherever a section needs emphasis; shadow+border+radius everywhere. (P2, slop)
9. Single 640px breakpoint; tables overflow horizontally on phones; touch targets <44px on confirm buttons. (P1, responsive)
10. Missing: skip link, `aria-current`, visible focus ring, required indicators, reduced-motion guard. (P1, a11y)
11. Emoji brand (🍲) + pill chips + green-everything: generic SaaS tone, not an operational instrument. (P2)
12. Copy: Title-ish_HOME good; keep regulation terms verbatim (`kiểm thực ba bước`, `lưu mẫu`), keep `THIẾU (MISSING)` explicit-gap convention. Strong — preserve.

## Preserve
- URL structure + workflow order receive→report; form field names; permission gating.
- Explicit-gap convention (`THIẾU (MISSING)`, gap nodes); Vietnamese kitchen copy; SIMULATED-external labeling.
- Server-rendered simplicity: no JS build step.

## Test-bound strings (must survive redesign)
- Exceptions headings: `Lô thiếu mã`, `Mẫu chưa liên kết`, `Xung đột số lượng`, `Trùng phiếu`, `Lệch headcount`, `Nhập trễ`, `Món chưa có mẻ`.
- Dossier must render `MISSING`; no banned phrasing; kitchen views contain no `/admin` links.
