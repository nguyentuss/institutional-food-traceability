# Institutional Food Traceability & Incident Response — Research Document

Method note: 23-phase discovery executed as chained sub-tasks (decompose → evidence packs → self-critique → synthesis); key claims require ≥2-source or Tier-1 grounding; measurement separated from interpretation; anything not directly read is marked `unverified — confirm first`. No theory summarized. All sources accessed 2026-09-16 unless dated otherwise. No Tier-7 (anecdote) claims are used — no anecdotal sources were gathered; pain evidence comes from Tier-1 operational reports.

## 1. Executive Summary

**Problem.** When a suspicious food-safety event hits an institutional catering operation (school, factory, hospital, office, hotel, catering company), nobody can answer two time-critical questions: *which source lots went into the meals already served, and who ate them?* Lineage reconstruction (`Lot → Delivery → Kitchen → Preparation → Meal → Location → Served Group`) is manual, paper-based, and lossy; response coordination (verify, hold, notify, investigate, report) runs over phone/chat with no shared state.
**Target domain.** Institutional/managed food-service operations in Vietnam, with international regulation and incident evidence as control cases. Not school-specific; schools are one of six environments compared.
**Root failure.** Records exist (supplier invoices, the 3-step `kiểm thực ba bước` logbook, retained samples `lưu mẫu`) but are fragmented across paper logbooks, spreadsheets, accounting invoices, and chat messages — and the *links between* records (which delivery lot went into which preparation batch, which batch into which meal session) are never captured. A 2013 Đồng Nai investigation states verbatim `không lấy được mẫu thức ăn` (no food sample obtained) (Cục ATTP, 26/09/2013, Vietnam, Tier 1: https://vfa.gov.vn/tin-tuc/ket-qua-dieu-tra-xu-ly-vu-ngo-doc-thuc-pham-tai-xa-gia-tan-1-huyen-thong-nhat-tinh-dong-nai.html); in July 2026, 209 collective-kitchen operators in Khánh Hòa still reported difficulties in sourcing, storage, processing, and sample retention (Cục ATTP, 03/08/2026, Khánh Hòa/VN, Tier 1).
**Current gap.** Census of 15 products (upstream traceability, plant MES/QMS, K-12 nutrition/POS, catering event tools, checklist apps — all Tier-6 vendor docs read 2026-09-16): none reconstructs kitchen-level lineage forward *and* backward while coordinating a hold/recall across serving sites under missing/uncertain records. Upstream systems stop at the plant dock; downstream systems start at the menu/POS.
**Software opportunity.** A bounded, kitchen-legible *trace-and-respond* core for one catering operation (1–2 kitchens, multiple serving sites): capture delivery→preparation→meal→session links at the moment of work, then drive suspect-lot exposure tracing and response coordination with explicit uncertainty (confirmed/probable/uncertain/missing/conflicting).
**Major uncertainty.** Lot-level identifiers on domestic fresh-food invoices are inconsistent or absent (lot linkage at best Sometimes-available); paper-record digitization burden on kitchen staff is unvalidated without a partner site.
**Recommendation.** **Proceed with narrowing** — build the single-operation trace-and-respond core on the evidenced sub-chain (delivery → preparation → meal → session → group + retained-sample linkage), with a simulation strategy for missing links; cut cross-organization and national-platform scope. (Full justification: §25.)

## 2. Domain Overview

Institutional food service = organizations that plan, procure, produce, and serve a large number of set meals on a schedule to a defined population: school canteens, university dining, office/factory canteens (notably industrial-zone `bếp ăn tập thể` and ready-meal `suất ăn sẵn` suppliers in Vietnam), hospital catering, hotel banquets, and large catering companies. Common traits: fixed menus with daily/weekly cycles, bulk purchasing from a small supplier set, batch cooking, scheduled serving sessions at fixed locations, and a captive or semi-captive eating population whose membership is known (class rosters, shift lists, ward lists).

Vietnam framing (primary sources, Tier 1): the Food Safety Law (Luật 55/2010/QH12, effective 01/07/2011, national) imposes origin record-keeping, traceability, recall, and catering-hygiene duties; Nghị định 15/2018/NĐ-CP (02/02/2018) implements self-declaration/certification/inspection mechanics (signed original verified at https://datafiles.chinhphu.vn/cpp/files/vbpq/2018/02/15.signed.pdf); penalties sit in NĐ 115/2018 + 124/2021 (enforcement visible in Cục ATTP violator lists 01/7–21/10/2025, http://vfa.gov.vn/xu-ly-vi-pham-attp/cong-khai-danh-sach-co-so-vi-pham-hanh-chinh-ve-an-toan-thuc-pham-cap-nhat-tu-0172025-den-21102025.html); the operational core is Bộ Y tế QĐ 1246 (31/03/2017) — three-step inspection (`kiểm thực ba bước`: receiving → cooking → pre-serving, with logbook) plus retained samples (`lưu mẫu`: ≥30 servings/meal triggers retention; consultant-quoted spec 100 g solid / 150 ml liquid, 2–8 °C, ≥24 h — `requires primary-text confirmation`, Tier 4: https://atvstp.org.vn/quyet-dinh-1246-qd-byt-kiem-thuc-ba-buoc-luu-mau-thuc-an, updated 13/08/2026). 2025–2026 changes: NĐ 46/2026 + NQ 66.13/2026 (effective 16/04/2026) rebuild implementation mechanics incl. commune-level (`cấp xã`) delegation — district-level sign-off assumptions are outdated; a draft amended Food Safety Law is in 2nd consultation (Cục ATTP, 10/09/2026; do NOT cite a law number — still draft); HCMC's Sở ATTP runs standing rapid-response teams for school/exam windows (local, 2026); Khánh Hòa runs provincial response plan PA 7429/PA-UBND (18/11/2025, local). National vs local vs org vs voluntary verdicts per rule are tabulated in the evidence pack (agent Vietnam brief, 8+ Tier-1 citations); HCMC school-meal directives from Sở GD&ĐT were *not directly read* — gap flagged (§21 R6).

International framing (Tier 1 reads): EU Reg. 178/2002 Art. 18 = one-step-back/one-step-forward record duty (not a system; no lot-level database mandated), Art. 19 = operator withdrawal/recall duty (https://eur-lex.europa.eu/eli/reg/2002/178/oj); RASFF = authority alert exchange; US FSMA §204(d) Food Traceability Rule = KDE-per-CTE records producible to FDA within 24 h, enforcement *not before 2028-07-20* after Congressional direction (FDA page modified 2026-07-24: https://www.fda.gov/food/food-safety-modernization-act-fsma/fsma-final-rule-requirements-additional-traceability-records-certain-foods); GS1 EPCIS 2.0 (June 2022) is the mature event-data vocabulary but retail/CPG-led, not kitchen-led (https://www.gs1.org/standards/epcis); HACCP/Codex CXC 1-1969 and ISO 22000:2018 cover process control, not lineage. Net: the world has record *duties*, alert *exchanges*, and process *standards* — but no kitchen-legible lineage+coordination layer. That layer is this project's scope.

## 3. Problem Evidence

### 3.1 Vietnam

1. **Tuyên Quang suspected poisoning, 09/09/2026 (Tier 1).** Bắc Mê hospital received 3 patients in critical arrest after a shared plant-based drink; 2 died. Cục ATTP issued CV 1824/ATTP-NĐTT ordering treatment focus, sample seizure *if any exists*, commune-appropriate communication, and daily reporting (https://vfa.gov.vn/tin-ngo-doc-thuc-pham/khan-truong-xac-minh-xu-ly-vu-nghi-ngo-doc-thuc-pham-tai-xa-duong-hong-tinh-tuyen-quang.html). Failure shown: informal ingredient provenance (foraged/craft plant material, no supplier record) + conditional sampling — the exact missing-link case the provenance model must handle. (Interpretation, not measurement: response workflow matches §4's derived model.)
2. **Đồng Nai market-food poisoning, 2013 (Tier 1).** 6 ate / 5 ill from market-bought `bánh chưng`-context foods (suspected `chà bông, giò lụa, bánh tét`); investigation records verbatim that **no food sample could be obtained**, cause left as suspected microbial (same URL pattern, Cục ATTP 26/09/2013). Failure shown: without retained samples, trace-back ends at dish names from memory.
3. **HCMC bánh-mì poisoning cluster — enforcement response (Tier 1 existence, content unverified).** Cục ATTP's directive "đề nghị điều tra, xác định nguyên nhân các vụ ngộ độc thực phẩm sau khi ăn bánh mì trên địa bàn TP Hồ Chí Minh" is index-listed on vfa.gov.vn; the page body returned HTTP 500 this session, so only the directive's *existence* is claimed. Shows central→local investigation mechanics in a multi-vendor street-food setting (contrast case: no single kitchen logbook exists there — out of MVP scope, §15).
4. **Khánh Hòa collective-kitchen training, 30–31/7/2026 (Tier 1).** 209 delegates (owners, head cooks, handlers; industrial-zone kitchens included) trained on Law + penalties + 3-step/sample regime + PA 7429 response planning; businesses openly reported pain in `thu mua nguyên liệu, bảo quản, chế biến, lưu mẫu` (https://vfa.gov.vn/tin-dia-phuong/khanh-hoa-to-chuc-hoi-nghi-tap-huan-kien-thuc-an-toan-thuc-pham-cho-bep-an-tap-the-co-so-cung-cap-suat-an-san.html). Failure shown at scale: the mandated records themselves are the burden — digitization must *reduce*, not add, work (feeds kill condition K3).
5. **Enforcement disclosure cadence (Tier 1).** Quarterly violator lists with spreadsheets (e.g., 01/7–21/10/2025, published 22/10/2025) + live recall-decision index (https://vfa.gov.vn/quyet-dinh-thu-hoi-cbsp/) prove a real, usable enforcement dataset — but one of *outcomes*, not of kitchen lineage. No national farm-to-kitchen lot-traceability portal was found readable this session (`unverified — confirm first`).
6. **Formality failure of the 3-step logbook (Tier 4 — private consultant, treat as lead).** Inspectors spot fake logs via: back-filled entries, "đạt"-only rows without figures, zero rejected deliveries all year, logbook↔invoice/menu mismatch (ATVSTP.org.vn, updated 13/08/2026). Interpretation: any software that merely digitizes the checkbox reproduces the fraud; the design must require figures (quantities, supplier names, timestamps) and *expect* rejections and mismatches as first-class data (§17).

### 3.2 International

Seven incidents, five settings (evidence pack `agent://InternationalIncidents`; Tier 1 = CDC/FDA/EUR-Lex/EC/GS1/FAO/ISO reads; Tier 5 = encyclopedia narratives grounded in named official bodies):

| Incident (setting, date, geography) | Info/coordination failure | Trace method & outcome | Lesson for this project |
|---|---|---|---|
| McDonald's Q4 E. coli O157, slivered onions (Taylor Farms); 104 cases, 1 death, 14 US states; Sep–Oct 2024, USA (Tier 5, cites FDA/CDC/FSIS) | Ingredient ambiguity (onions vs beef) at detection | CORE + epi + state labs; patties cleared by negative lot tests → onions implicated Oct 30; grower behind Taylor Farms never identified | Menu→ingredient→lot linkage is the FSMA-204 gap; rapid menu-hold worked only after ingredient fixed |
| Boar's Head deli listeria; 61 cases, 10 deaths, 19 states; 2024–Jan 2025, USA (Tier 1 CDC) | Persistent plant sanitation failure, retail slicer recontamination | Epi linked "meats sliced at delis"; recall + FSIS deli best-practices push | Recall without serving-point hygiene loop fails — hold must reach the slicer/canteen |
| PCA peanut Salmonella; 714+ ill, 9 dead; 3,900+ products/360+ firms recalled; 2008–09, USA incl. schools/prisons/nursing homes (Tier 5) | Knowing shipment of positive lots; falsified labs | State-lab + CDC/FDA convergence on Blakely GA plant | Composite-ingredient forward-trace explosion; criminal liability (28-yr sentence 2015) |
| Germany EHEC O104:H4 sprouts; 3,950 ill, 53 dead; May–Jul 2011, DE/FR (Tier 5, cites RKI/EFSA/ECDC) | Premature blame of Spanish cucumbers (May 26) → €150–210M compensation, Russian ban | Epi (9× risk) + package isolate + joint EFSA/ECDC seed-shipment trace (Egyptian fenugreek, Dec 2009) | Evidence-discipline in communication matters as much as trace method |
| South Africa listeriosis ST6, polony; 1,060 confirmed, ~216 dead; 2017–18, SA (Tier 5, cites NICD/Ministry) | 8-month source ambiguity; 18-day disclosure lag after known listeria presence | Crèche-serving-site samples matched plant ST6 (announced Mar 4 2018) | Serving-site retained/sampled product is the trace anchor — directly supports retained-sample as MVP entity |
| Bihar midday-meal pesticide; 23 dead (official), 48 ill, ages 4–12; Jul 2013, India (Tier 5) | Cooking oil decanted into ex-insecticide container; cook's warning overruled | Clinical + forensic oil confirmation (Jul 20); no sample regime existed | Pre-service checks + retained samples + complaint channel; traceability = input-provenance + storage chain |
| WanaBana lead-chromate applesauce; CDC 519 cases; Oct 2023–Mar 2024, USA+ (Tier 1 FDA) | Tier-3 adulteration (cinnamon); recalled pouches still on Dollar Tree shelves months later | CORE (90 complaints) + blood-lead case-finding; Import Alerts 99-42/99-47 | Cross-border sub-supplier visibility + **recall-execution verification** (shelf-sweep confirmation) unsolved |

Solved internationally: one-step record duties, authority alert exchange, lab+epi convergence, recall procedure, EPCIS vocabulary, HACCP. Unresolved (every incident shows ≥1): kitchen-level lot→meal→group linkage; composite forward-trace explosion; cross-border sub-supplier visibility; communication discipline; recall-execution verification; serving-site sample anchors; lot-level compliance burden (FSMA-204 unenforced before 2028-07-20 → paper reality persists).

## 4. Real-World Workflow

Derived from evidence — the hypothesized 10-step template (`Detection → … → Documentation`) was **rejected** in self-critique: real cases show care-first, looped, authority-entangled flow. Transitions labeled with sources; `unverified` where inferred.

### 4.1 Domain food flow (normal operation)

| Step | School canteen | Factory/office canteen | Hospital catering | Hotel / large catering | Data normally captured (owner) | Where records disappear |
|---|---|---|---|---|---|---|
| Supplier + purchasing | Term caterer contract, daily fresh orders (school/caterer) | Long-term suất-ăn-sẵn vendor or on-site kitchen (facility mgmt) | Approved-supplier list, diet-specific orders (dietary dept) | Event-driven orders, premium suppliers (banquet mgr) | Contract, invoice/`hóa đơn chứng từ` (supplier→kitchen) | Lot codes on fresh-food invoices often absent (VN evidence: invoices prove origin, not lots) |
| Delivery + receiving | Morning gate check, 3-step book step 1 (kitchen staff) | Dock check per shift (storekeeper) | Strict temp + spec check (receiving nurse/kitchen) | Per-event intake (receiving) | 3-step logbook step 1: item, qty, supplier, sensory (kitchen) | Rejections unlogged; temps unlogged; paper stays at gate |
| Storage | Dry/cold rooms, FIFO by memory (storekeeper) | Bulk cold storage, shift handovers (storekeeper) | Segregated diet/allergen zones (kitchen) | Short-hold staging (kitchen) | Sometimes stock cards (storekeeper) | Inter-storage transfers never logged — **first lineage break** |
| Preparation + cooking | Batch cooking, 3-step step 2 (cooks) | High-volume batch, shift logs (cooks) | Diet-batch separation (cooks) | Event-batch production (chefs) | 3-step step 2: dish, ingredients, time, cook (kitchen) | Which delivery-lot entered which batch — **second lineage break** |
| Meal assembly + retained sample | Portioning, sample jars (kitchen) | Tray/line assembly (kitchen) | Tray labeling per ward (kitchen) | Plating per event (kitchen) | Retained-sample labels: dish, time, keeper (kitchen) | Sample↔batch link often missing — **third break** |
| Distribution + serving | Class lines, fixed session (canteen) | Shift windows, multiple lines (canteen) | Ward trolley delivery (nurses) | Event rooms / buffet (service) | 3-step step 3: pre-serve check (kitchen); session headcount sometimes (site) | Who ate which batch (roster↔session link) — **fourth break** |

```mermaid
flowchart LR
  S[Supplier] -->|invoice, no lot| D[Delivery/Receiving<br/>3-step §1]
  D -->|paper log| ST[Storage]
  ST -->|unlogged transfer ✕| P[Preparation/Cooking<br/>3-step §2]
  P -->|unlogged lot→batch ✕| M[Meal + retained sample]
  M -->|3-step §3| L[Serving location/session]
  L -->|roster unlinked ✕| G[Served group]
  style ST fill:#fee
```

### 4.2 Incident workflow (evidence-derived)

```mermaid
flowchart TD
  DET{Suspicion detected<br/>illness cluster / sample /<br/>supplier notice / inspection}
  DET --> CARE[Care first: treat, isolate<br/>VFA CV-1824 pattern, Tier 1]
  CARE --> REP[Report: kitchen→site mgr→<br/>authority hotline/rapid team]
  REP --> VER[Verify: case count, common meal,<br/>retained samples seized]
  VER -->|samples exist| LAB[Lab testing]
  VER -->|no samples: Đồng Nai pattern| HIST[History-only epi<br/>dish names from memory]
  LAB --> TR[Trace-back: meal→batch→delivery→supplier;<br/>forward: suspect lot→exposed groups]
  HIST --> TR
  TR --> HOLD[Hold suspect stock/batches;<br/>recall decision if distributed]
  HOLD --> NOT[Notify: sites, parents/staff,<br/>authority; evidence-disciplined]
  NOT --> INV[Investigate root cause + docs]
  INV --> RES[Resolve: corrective actions,<br/>final authority report]
  RES --> DOC[Archive evidence chain]
  HOLD -->|verification fail| VER
  NOT -->|premature blame: cucumber pattern| INV
```

Actors/deadlines/documents per transition come from Tier-1 reads: FSMA 24-h record production (USA), QĐ1246 logbook/sample seizure (VN), VFA directive→Sở Y tế→hospital chain with daily updates (Tuyên Quang 2026), HCMC rapid teams (local 2026), Khánh Hòa PA 7429 (local 2025). Real delays observed: lab waits, missing samples, disclosure lags (Tiger Brands 18 days), jurisdictional gaps (WanaBana foreign tiers). The system under design owns the *information* lane (links, state, evidence, notifications) — never the medical/safety determination.

## 5. Failure-Point Analysis

Each pain required an observed workaround (rejected otherwise):

| Problem | Affected users | Current workaround | Why it fails | Impact | Potential software intervention |
|---|---|---|---|---|---|
| F1. Lot→batch→meal links never captured | Kitchen staff, incident mgr | Phone around: ask cooks what they used | Memory + shift changes; unlogged transfers | Hours–days to list suspect meals; over-broad holds | One-tap batch composition logging at prep start (dish + delivery-lots used) |
| F2. Retained samples exist but unlinkable | Kitchen staff, lab/authority | Rummage sample fridge, read jar labels | Labels lack batch/session refs; fridge co-mingled | Samples unusable for dish attribution (Đồng Nai extreme: none) | Sample label ↔ preparation-batch ↔ session binding at portioning time |
| F3. Reverse query impossible ("yesterday's chicken → which lots?") | Incident mgr, inspector | Spread invoices + logbook on table, match by date | Invoices lack lots; dates mismatch (formality signs, Tier 4) | Trace-back stalls; reports speculative | Delivery-lot registry + batch linkage → one-query reverse trace with confidence flags |
| F4. Forward query impossible ("suspect pork lot → who ate it?") | Incident mgr, site mgrs | Call each site, ask what was served | No batch↔session↔roster link; sites answer from memory | Exposed groups unknown; notifications late/blanket | Forward trace: lot → batches → sessions → groups, per-link provenance shown |
| F5. Hold/recall coordination over chat | Incident mgr, site mgrs, storekeepers | Zalo/phone cascade, paper confirmations | No shared state; confirmations lost; shelf-sweep unverified (Dollar Tree pattern) | Stock re-served; recall theater | Hold/recall tasks with assignee + deadline + photo/ack confirmation + sweep verification |
| F6. Cross-shift/cross-site handoffs drop context | Cooks, storekeepers, nurses/servers | Verbal handover, notebook scraps | Night/weekend gaps; event staff rotate | Transfers vanish; session headcounts lost | Shift/session-scoped task lists with required close-out fields |
| F7. Final authority report assembled by hand | Food-service mgr, org admin | Copy logbook pages, retype timelines | Logbook↔invoice↔menu mismatch surfaces at worst moment | Report rejected/delayed; liability exposure | Evidence timeline auto-compiled from linked records + attached lab/authority docs |
| F8. Premature or silent communication | Org admin, authority, families | Ad-hoc announcements or silence | No evidence-discipline gate (cucumber pattern) vs cover-up perception (Tiger Brands pattern) | Panic or distrust; compensation fights | Notification templates gated on verification state; audience-scoped, logged sends |

## 6. Existing Solutions

Census 2026-09-16: 15 products, vendor homepages/docs read directly (Tier 6); search engines were bot-blocked so discovery used the candidate list + vendor cross-links. Depth claims are homepage/positioning-level verified; finer detail marked [positioning inference]. Geography: overwhelmingly US/global enterprise unless noted.

| Existing System/Product | Target Users | Main Capability | Traceability Depth | Incident/Recall Capability | Relevant Gap |
|---|---|---|---|---|---|
| Trustwell (FoodLogiQ + Genesis) — https://www.trustwell.com/ | Food manufacturers, suppliers, private-label brands; QA/compliance | Supplier compliance + recipe/nutrition + traceability ("From Recipe to Recall") | Upstream lot-level supplier→plant, FSMA-204-oriented [inference] | Recall workflow as platform pillar; CAPA-style corrective action [inference] | No kitchen→meal→session→group linkage; no retained-sample/3-step equivalent; recall is plant/shipment-scoped |
| TraceGains — https://www.tracegains.com/ | Food & bev manufacturers, suppliers, co-mans; QA/regulatory/NPD | Networked ingredients marketplace: supplier mgmt, compliance, audits, specs | Ingredient/spec-level upstream; document linkage, not per-delivery lineage | Supplier risk/audit/CAPA; no meal-level incident response | Entirely upstream of kitchen: no delivery, storage, preparation, meal, or group concepts |
| SafetyChain — https://safetychain.com/ | Food & bev plant operators, QA/operations | Digital plant management: compliance, quality, operations | In-plant lot tracking intake→production→shipment [inference] | Nonconformance/CAPA flows [inference]; no meal-incident workflow | Plant-bounded; no catering/kitchen, meal, site, or session layer |
| SG Systems V5 — https://www.sgsystemsglobal.com/v5-traceability-software/ | Process manufacturers incl. food processing, produce, bakery | MES+QMS+WMS: batch execution, quality, inventory, ERP-connected | Deepest in-plant genealogy: intake→batch→shipment, WMS lot control | Recall via lot genealogy; QMS nonconformance [inference] | Factory model forced on kitchens: no menu/meal/session, heavyweight MES vs kitchen usability |
| Ideagen Safefood 360 — https://safefood360.com/ | Food manufacturers; QA + supplier quality | Food-safety compliance + supplier quality; audits, monitoring | Supplier→plant prerequisite linkage; audit-centric, not per-meal genealogy | Recall keyword present; audit/CAPA logic [inference] | Document storage ≠ traceability; no exposure query, no cross-site hold/recall coordination |
| FoodDocs — https://fooddocs.com/traceability-system | Restaurants, hospitality, retail, central kitchens | Smart food-safety system: monitoring tasks, HACCP builder, mobile app | Only vendor naming "central kitchens" traceability (verified); still shallow lot linkage [inference] | Traceability page + recall keyword; no hold/recall orchestration observed | Closest kitchen fit but checklist-first: monitoring automation, not lineage reconstruction with uncertainty |
| MealSuite — https://www.mealsuite.com/ | Senior living, acute-care, skilled-nursing foodservice | All-in-one foodservice ops: menu, production, service | Menu/production-level (what was served), not ingredient-lot genealogy | None observed | Knows what was served, not which lots it came from; no reverse query |
| LINQ Nutrition (incl. Titan) — https://www.linq.com/ | US K-12 districts, nutrition directors, state agencies | K-12 suite: menu, back/front of house, ERP/finance, compliance reporting | Menu/transaction level; no lot/batch/traceability vocabulary on homepage (verified) | Compliance reporting only | Zero upstream lineage, zero incident workflow in the dominant K-12 software layer |
| PCS Revenue Control — https://pcsrcs.com/ | US K-12 foodservice: POS operators, admins, families | School lunch POS + accountability: eligibility, portal, inventory | POS/accountability (who was served); lot genealogy not evidenced | Site-inspection checklist only; no recall/hold | Accountability system, not traceability: cannot answer meal→lots or lot→students |
| Heartland / Mosaic — https://heartlandschoolsolutions.com/ | US K-12 districts | K-12 nutrition: POS, menu, eligibility, payments | POS/menu-level; no lot-level evidenced [`unverified — confirm first`: homepage fetch 403] | None known [`unverified`] | Same category gap presumed; MUST re-verify before citation beyond category membership |
| Caterease — https://www.caterease.com/features/ | Caterers, event venues | Event/catering management: booking, menus, production | Menu/event-level (menu per event); no batch/lot genealogy | None: no recall/incident/exposure | Event-centric, not lineage-centric |
| Aptean Food & Bev ERP — https://www.aptean.com/ | Food manufacturers/distributors | Industry ERP: supply chain, production, inventory | ERP lot-controlled inventory [category inference; subpage 404] | Typical lot-where-used recall [`unverified`] | Single-company lot-where-used; no kitchen/meal/session model, no cross-org tracing, no missing-link tolerance |
| AuditComply → Nulogy MOS — https://www.auditcomply.com/ → https://nulogy.com/ | Food & bev manufacturers, co-packers/3PLs | Audit/compliance + manufacturing operations (redirect verified) | Audit-finding linkage; QMS-style, not meal-level | QMS + EHS incident-prevention; plant-scoped | Audit findings ≠ meal-exposure tracing; vendor identity unstable — confirm relationship before citing |
| Zip HACCP — https://www.ziphaccp.com/ | Restaurants, food service, small manufacturers | HACCP checklists: tasks, temperature monitoring, training | None: task/checklist level | None: no hold/recall orchestration | Checklist ≠ traceability ≠ incident response |
| Safe Food Pro — https://www.safefoodpro.com/ | Food service/retail/hospitality | Food Control Plan app: audit-ready reports, insights | None: plan/task/report level | Audit reporting only | Evidence organized for auditors, not for trace-back or response |

Per-product limitation paragraphs and residual-problem statement are retained in the census pack (`agent://ProductCensus`); the one-line gaps above are its verdicts. Nothing surveyed was labeled novel without this census. Confusions avoided throughout: document storage ≠ traceability; checklist ≠ incident response.

## 7. Market / Solution Gap

The market splits into three layers that never meet in the kitchen. **Upstream** (Trustwell, TraceGains, SafetyChain, SG V5, Safefood 360, Nulogy): lot genealogy ends at the plant dock or shipment; their "recall" is manufacturer→distributor, never kitchen→served-group. **Downstream** (MealSuite, LINQ, PCS, Mosaic, Caterease): menu/POS/event layers know *what was served to whom* but not *which lots it came from* — the reverse query dies at the menu item. **Checklist** (FoodDocs, Zip HACCP, Safe Food Pro): digitize monitoring tasks without lineage objects; FoodDocs comes closest (central-kitchen traceability page) but stays task-automation, not reconstruction. Generic ERP (Aptean) offers single-enterprise lot-where-used with no kitchen/meal/session model and no tolerance for inconsistent identifiers or paper intermediaries.
The unoccupied niche — the core value proposition (§10) — is **institutional-kitchen lineage reconstruction fused with time-critical incident coordination under explicit uncertainty**: forward (suspect lot → affected meals → sessions → exposed groups) and backward (served meal/session → source lots), plus report→verify→hold→notify→investigate→resolve→document as one shared-state workflow, where missing/conflicting links are first-class data rather than errors. No surveyed product does this; incumbents' data models (plant-batch, menu-item, checklist-task) cannot express it without redesign, which is the differentiation (§22 K1, K10).

## 8. Data Reality

Gate rule (binding on §15): no MVP entity without a source of at least Sometimes-available or an explicit simulation strategy.

| Data Element | Real Availability | Typical Source | Quality Problem | MVP Feasibility |
|---|---|---|---|---|
| Supplier identity | Available | Contract + invoice/`hóa đơn` (caterer office) | Name variants across documents (no ID standard) | Feasible: local supplier registry with alias merge |
| Delivery record (date, items, qty) | Usually available | 3-step logbook step 1 + invoice (kitchen gate) | Paper; dates mismatch logbook↔invoice (formality signs) | Feasible: mobile receiving entry that *replaces* the paper row |
| Lot identifier | Sometimes available | Printed on packaged goods; absent on fresh/loose items | Inconsistent/absent for domestic fresh food; no coding standard | Feasible with simulation: optional lot field + generated internal lot proxy per delivery line; missing = explicit Missing link |
| Quantity (received / used) | Usually available | Logbook + stock cards (kitchen) | Units vary (kg/bag/bundle); partial-use unrecorded | Feasible: quantity with unit + allow partial-use estimates flagged Uncertain |
| Ingredient usage (which lot → which batch) | Difficult | Cook memory (no record today) | The central lineage break (§4); shift amnesia | Feasible only via one-tap prep logging (F1 intervention); seed by simulation pre-partner |
| Recipe / dish composition | Usually available | Menu + cook knowledge (kitchen) | Versions drift; substitutions unlogged | Feasible: dish↔ingredient template with substitution override |
| Meal schedule (dish ↔ session) | Available | Weekly menu + session timetable (site mgr) | Last-minute dish swaps unlogged | Feasible: schedule entity with swap log |
| Serving group (who ate) | Sometimes available | Class rosters / shift lists / ward lists (site) | Roster↔session attendance link missing; visitors unlisted | Feasible: session↔roster-list link + headcount; individual attribution out of scope |
| Transfer record (storage↔storage, kitchen↔site) | Rare | Memory / scrap notes | Never logged — accepted as lossy | Simulation strategy: transfer entries optional; absent transfer = Uncertain link, surfaced in exception queries |
| Retained-sample linkage | Sometimes available | Sample jars + labels (kitchen fridge) | Labels lack batch/session refs (§4 third break) | Feasible: sample↔batch↔session binding at portioning; legacy jars importable as Unverified |
| Supplier identifier standardization | Difficult | Invoices from many small vendors | No shared IDs; same vendor, many spellings | Feasible: internal canonical IDs + alias table; cross-org exchange out of scope |
| Duplicate-entry burden (same fact in logbook + invoice + spreadsheet) | Usually available (as burden) | Kitchen staff time | Triple recording is the adoption killer (F-benchmark; Khánh Hòa pain) | MVP must *replace* one paper artifact (the 3-step row), never add a parallel system — kill-linked (K3) |
| Digital-vs-paper baseline | Difficult | Paper logbooks at gate/kitchen | Back-filling, "đạt"-only rows (Tier 4) | Feasible: require figures (qty, supplier, time), reject empty "pass" entries by validation |

Verdict: a realistic simulated dataset CAN be built without unrealistically clean data — indeed it must be dirty by design (§15 testable scenario seeds missing lots, missing transfers, duplicates, quantity conflicts). Entities below Sometimes-available (transfers) enter the MVP only as optional/uncertain, never as required input. Gate passes with that constraint.

## 9. Cross-Domain Comparison

| Environment | Problem Presence | Data Availability | Operational Complexity | Software Opportunity |
|---|---|---|---|---|
| School | High: captive minors, parental pressure, authority scrutiny (HCMC rapid teams, local 2026) | Medium: rosters exist; kitchen often outsourced to caterer → split records | Medium: fixed sessions, one site, term cycles; caterer↔school boundary | Strong: clear bounded use case, but split-record boundary must be modeled, not wished away |
| University | Medium: dispersed outlets, voluntary attendance | Low–Medium: no stable rosters; POS data fragmented per outlet | High: many vendors/outlets, free choice | Weak for MVP: exposure groups ill-defined; revisit post-MVP |
| Office | Medium: shift meals, vendor-run canteens | Medium: headcounts per shift; vendor invoices | Medium: 1–2 sites, routine menus | Moderate: like a small factory case |
| Factory | High: thousands of set meals/day, industrial-zone kitchens under active training/enforcement (Khánh Hòa 209 delegates, Tier 1 2026) | Medium: shift lists + vendor delivery notes; paper-heavy | Medium–High: volume, shifts, on-site + suất-ăn-sẵn mix | Strongest operational fit: volume × routine × defined shifts; language/record reality matches MVP design |
| Hospital | High: vulnerable population, diet-batch separation, 24-h service | Medium–High: ward lists, strict receiving checks | High: diets, allergies, round-the-clock, clinical overlap | Strong but complex: diet/allergen dimensions exceed semester scope — phase 2, not MVP |
| Catering company | High: multi-site production (central kitchen → events/sites) | Low–Medium: event sheets; per-site records thin | High: transfers between kitchen and sites are the norm (the Rare transfer record!) | Strong problem, hardest data: central-kitchen→site transfer chain is exactly the Rare row — include one catering-style transfer leg in MVP scenario as stretch, not core |

What changes across domains: who owns each record, whether eaters are enumerable (roster vs free choice), transfer intensity, and regulatory spotlight. What is common: the four lineage breaks (§4), paper 3-step-style logs, chat-coordinated response. No simplistic winner ranking is given; instead: the clearest bounded student-project use case is a **factory or school canteen run by one caterer across 1–2 kitchens and its serving sites** — enumerable groups, routine menus, and the full record set within one organization's control. Hospital diet complexity and university free-choice dining are explicitly deferred.

## 10. Product Definition

- **Name.** KitchenTrace Respond (working title; `bếp-ăn truy xuất & ứng phó`).
- **One-sentence description.** A kitchen-legible lineage + incident-coordination tool that lets one catering operation record which delivery lots go into which meals and, when suspicion arises, trace exposed groups and run the hold–notify–investigate–report workflow on shared, uncertainty-explicit state.
- **Target users.** Caterer operations (food-service manager, kitchen staff, storekeeper), serving-site managers (canteen lead, shift supervisor), and the incident manager role during events; inspectors/health authorities and families/staff-eaters are notified parties with read-only evidence views, not system users (§13 actors).
- **Primary problem.** F1–F5: lineage links are never captured and response coordination has no shared state, so suspect-lot exposure tracing takes hours–days or fails outright (Đồng Nai no-sample pattern; McDonald's 3-week ingredient ambiguity at global scale).
- **Core value.** The single most important capability incumbents do poorly: **uncertainty-explicit lineage reconstruction fused with response coordination** — forward and backward trace queries over confirmed/probable/uncertain/missing/conflicting links, driving holds, notifications, and the authority report from the same state.
- **Product boundary.** Traceability (kitchen-leg) + incident coordination + evidence/audit trail + constrained recall/hold execution. NOT: upstream supplier compliance, ERP/POS/accounting, national alert exchange, lab diagnostics, or any food-safety determination. One inline boundary note per temptation is kept in §15; the MVP never crosses them.

## 11. Core System Concept

Three fused loops, one shared state:
1. **Capture loop (normal operation).** Receiving entry (delivery → lots, replaces the 3-step step-1 paper row), preparation logging (batch ← lots, one-tap at prep start), meal/session binding (meal ← batches; session ← roster-list + headcount), retained-sample binding (sample ← batch ← session). Each capture takes seconds and *replaces* a paper artifact — the adoption contract (K3).
2. **Trace loop (suspicion).** Forward query (suspect lot → batches → meals → sessions → exposed groups) and backward query (meal/session → batches → lots → suppliers), every hop showing provenance status; exception queries list exposure with unknown lots, unlinked samples, unverified holds. Dropped queries (any without a user need) were cut: no analytics dashboards, no supplier scoring, no nutrition analysis.
3. **Respond loop (incident).** The §18 state machine drives tasks (assignee + deadline + confirmation + sweep evidence), audience-scoped notifications gated on verification state, and an auto-compiled evidence timeline ending in the authority report. The system never determines safety — it determines *exposure and completeness of response*.
Conceptual relationship model only (§16); no database or stack selected anywhere in this document (verification requirement).

## 12. Core User Stories

Format `As a [user], I want to [action], so that [outcome]` (19 stories; each traces to a failure F1–F8 or evidence item):
1. As kitchen staff, I want to log a delivery's items, quantities, and supplier in under a minute, so that receiving records exist without extra paperwork (F1, K3).
2. As kitchen staff, I want to record which delivery lots went into a preparation batch with one tap per lot, so that lot→batch links survive shift changes (F1).
3. As kitchen staff, I want rejected deliveries logged with reason and photo, so that our inspection record proves real checking, not "đạt"-only formality (1246 formality evidence).
4. As kitchen staff, I want retained-sample jars bound to batch and session at portioning time, so that samples are attributable when seized (F2; SA crèche lesson).
5. As a storekeeper, I want optional transfer entries between storages/kitchens, so that known movements are captured while unknown ones stay explicitly uncertain (Rare transfer row).
6. As a food-service manager, I want the backward query "this session's meals → source lots + suppliers", so that trace-back completes in minutes (F3).
7. As an incident manager, I want the forward query "suspect lot → affected meals, sessions, exposed groups", so that exposure scope is known before notifications (F4).
8. As an incident manager, I want exception lists (meals with unknown lots, unlinked samples, conflicting quantities), so that uncertainty is worked, not hidden (F4, §17).
9. As an incident manager, I want to place holds on lots/batches/meals with assignee, deadline, and photo/ack confirmation, so that suspect stock is verifiably stopped (F5; Dollar Tree lesson).
10. As a site manager, I want my hold/recall tasks with deadlines in one list, so that nothing is lost in chat scroll (F5).
11. As an incident manager, I want notification templates gated on verification state per audience, so that communication is fast yet evidence-disciplined (F8; cucumber lesson).
12. As a site manager, I want to confirm session headcounts against roster lists, so that exposed-group estimates are grounded (F4).
13. As a food-service manager, I want supplier aliases merged to canonical IDs, so that "Cty A" and "Công ty A" don't split traces (identifier row).
14. As an incident manager, I want every action, lab result, and authority document on one evidence timeline, so that the final report compiles itself (F7).
15. As org admin, I want read-only evidence views for inspectors/authorities, so that cooperation doesn't mean handing over edit rights (§13).
16. As kitchen staff, I want shift/session close-out checklists (temps, leftovers, samples stored), so that handovers don't drop context (F6).
17. As a food-service manager, I want dish↔ingredient templates with substitution overrides, so that recipe drift is recorded, not hidden (recipe row).
18. As an incident manager, I want to escalate an incident to authority-reporting state with required attachments, so that nothing legally required is forgotten (CV-1824 pattern).
19. As org admin, I want user roles limited to kitchen/site/manager/incident duties, so that cooks never face inspector-grade complexity (adoption; K3).

## 13. Core Use Cases

Only research-justified use cases retained (losers cut: supplier onboarding portals, nutrition analytics, POS integration, multi-org exchange, predictive risk scoring — none evidenced as user need):
- **UC1 Log receiving** (actor: kitchen staff; in: delivery note/invoice; out: delivery + lot/proxy records; exception: no-lot fresh items → internal proxy + Missing flag).
- **UC2 Log preparation batch** (actor: cook; in: dish + lots used; out: batch←lot links; exception: forgotten entry → back-fill marked Late/Uncertain).
- **UC3 Bind meal/session/samples** (actor: kitchen staff + site mgr; in: batches, roster-list, headcount; out: session record + sample bindings; exception: headcount-only sessions → group-level exposure).
- **UC4 Report suspicion** (actor: anyone internal; in: symptom/source description; out: incident in Reported state; exception: duplicate reports → merge, not fork).
- **UC5 Run forward/backward trace** (actor: incident mgr; in: suspect lot or meal/session; out: exposure scope with per-link provenance; exception: missing links → exception list entries).
- **UC6 Place and verify holds** (actor: incident mgr → storekeeper/site mgr; in: scope from UC5; out: confirmed hold states + sweep evidence; exception: unverified after deadline → escalate).
- **UC7 Notify audiences** (actor: incident mgr; in: verification state + templates; out: logged sends per audience; exception: state gate blocks premature external notification).
- **UC8 Compile authority report** (actor: food-service mgr; in: evidence timeline; out: report dossier; exception: required attachment missing → checklist blocks submission).
- **UC9 Record rejection / substitution / transfer** (actor: kitchen staff/storekeeper; in: observation; out: first-class exception records feeding §17 statuses).

## 14. End-to-End Incident Scenario

Setting (deliberately not the school default): **An Phát Catering runs the canteen for Tân Bình Industrial Zone Factory B** — 1 central kitchen, 2 serving lines (day shift 1,100; night shift 350), 4 fresh suppliers + 1 dry-goods supplier. Tuesday 06:10: receiving logs 40 kg pork (`NCC Hòa Phát`, no lot code → internal proxy LOT-HP-0610-A) and 30 kg leafy greens (supplier lot printed → LOT-X-0610). 09:40: cook starts batch `B-0610-CANH` (cabbage soup, greens LOT-X-0610) while pork goes to `B-0610-THIT` (braised pork, 2 lunch lines + night-shift holdover). 11:30–13:00: lunch sessions S1 (day line 1, roster-list R-D1, headcount 1,062) and S2 (line 2, 1,048); samples bound per dish. 14:05: site lead reports 9 workers with vomiting after S1 (incident INC-0610-01 → Reported). 14:20: incident manager verifies common meal (braised pork + rice, S1) and seizes samples (Under Investigation). 14:26: backward trace S1 pork → `B-0610-THIT` → LOT-HP-0610-A (Confirmed for 70% of batch; one top-up from an unlogged morning transfer → Uncertain). 14:35: forward trace LOT-HP-0610-A → S1 (1,062 exposed, Confirmed/Probable), night-shift holdover portions (350, Probable) → holds placed on remaining pork + holdover meals with photo confirmations; night line notified, supplier Hòa Phát notified of suspect proxy-lot; authority hotline informed per PA-style plan (Contained). 16:00: lab takes seized samples (lab docs attached to timeline). Wednesday: night-shift hold cleared after lab clears the *transfer* portion; day-line pork stays held; final report compiles deliveries, batches, sessions, headcounts, notifications log, and lab result (Resolved → Documented). Intentional defects exercised: missing fresh-produce lot (proxy), unlogged transfer (Uncertain), headcount/roster mismatch of 14 (flagged), one unverified hold confirmation (escalated). No safety determination is made by the system at any point — only exposure and response completeness.

## 15. MVP

Scope: **one catering operation — 1 org, 2–5 suppliers, 1–2 kitchens/sites, multiple ingredients/lots/deliveries/meals/sessions** (volumes per §14 scenario). Future-expansion temptations get one inline boundary note each and stay out.

- **Must Have.** Receiving entry (delivery + lot/proxy + rejection-with-reason); preparation batch logging (batch←lots); meal/session binding (meal←batches, session←roster-list+headcount); retained-sample binding; forward/backward/exception trace queries; incident lifecycle with tasks (assignee/deadline/confirmation); audience-scoped gated notifications + send log; evidence timeline + authority-report export; supplier alias→canonical registry; role model (kitchen/site/manager/incident/read-only authority view). *Boundary: replaces the 3-step paper rows — never a parallel system (K3).*
- **Should Have.** Transfer entries (optional, uncertainty-flagged); dish↔ingredient templates with substitution override; shift close-out checklists; hold sweep-evidence (photo) requirements; duplicate-delivery detection; Vietnamese-language UI with regulation names retained. *Boundary: no OCR/photo-reading of invoices unless F-workarounds demand it later — manual entry first (anti-AI rule).*
- **Later.** Multi-kitchen transfer chains (catering-company pattern); hospital diet/allergen dimensions; university free-choice/POS linkage; cross-organization supplier exchange; EPCIS-compatible export; analytics beyond trace completeness. *Boundary: each is a validated-learning gate, not a roadmap promise.*
- **Out of Scope.** Generic ERP/POS/inventory/accounting; school-platform or national-platform ambitions; upstream supplier-compliance networks; lab diagnostics or any safety adjudication; AI/ML risk prediction, blockchain provenance, IoT sensors. *Boundary: any of these re-entering scope fails K10 (graph/tech without value) and K8 (semester feasibility) until an evidenced pain requires it.*

Testable MVP scenario = §14 executed against seeded data: org tree (1 caterer, 5 suppliers, 1 kitchen, 2 lines), record sets (≥20 deliveries, ≥30 batches, ≥12 meals, ≥20 sessions, sample bindings), intentional defects (missing lot → proxy; missing transfer; duplicate delivery; quantity conflict invoice↔logbook; unresolved sample link), then INC-0610-01 run end-to-end measuring §19 metrics against a paper-baseline control.

## 16. Conceptual Domain Model

No database technology selected — concepts and relationships only (graph challenge resolved in prose: the domain *is* a lineage graph of linked records, but that justifies linked-record modeling with traversal queries, not a graph database; §22 K9).
Core entities: Supplier (canonical + aliases) → Product/Ingredient → Lot (or internal LotProxy per delivery line) → Delivery (date, supplier, lines, quantities, invoice ref) → Storage (location; Transfer optional) → PreparationBatch (dish, time window, cook) → Meal (dish instances per session) → ServingLocation → ServingSession (time, roster-list ref, headcount) → ServedGroup (roster-list entries; group-level, not per-person tracking) → RetainedSample (dish, time, keeper, storage slot). Cross-cutting: Incident, Hold/RecallAction (scope, assignee, deadline, state, evidence), Notification (audience, template, state-gate, send log), EvidenceItem (document/lab result/photo/authority letter), Task, User/Role, AuditEntry (who/when/changed-what).
Key relationships (with required provenance, §17): DeliveryLine→Lot (Confirmed/Uncertain/Missing), Batch←Lot usage (Confirmed/Late/Uncertain), Meal←Batch, Session←Meal, Session←RosterList + headcount, Sample←Batch←Session, Hold→Scope, Notification→IncidentState gate. Multiplicity reality: one batch → many sessions (holdover pattern, §14); one delivery line → many batches; sessions share roster-lists across days. Identity rules: internal canonical IDs for suppliers/lots/batches; supplier/lot external codes stored verbatim alongside, never trusted as keys.

## 17. Uncertainty / Provenance Model

A record's existence never equals truth (1246 formality evidence). Every critical relationship carries: source (who entered + role), timestamp (entry vs claimed-event time, late-entry flagged), author, supporting document (invoice/photo/lab ref, optional), confidence, verification status, last update. Statuses:
- **Confirmed:** entered at time of work by responsible role with corroborating artifact (e.g., delivery row + invoice photo). Required fields: author, event-time, entry-time, artifact ref.
- **Probable:** entered from reliable secondary account (e.g., shift-lead reconstruction same day) or partial corroboration. Required: basis note + corroborator.
- **Uncertain:** estimates (partial-use quantities), headcount/roster mismatches, unlogged-transfer spans. Required: range or note + who accepted the uncertainty.
- **Missing:** expected link absent (no lot on fresh line, no transfer record). Required: explicit Missing marker — never null-silence; drives exception queries.
- **Conflicting:** two sources disagree (invoice qty ≠ logbook qty; duplicate deliveries). Required: both values preserved + resolution state (Unresolved/Resolved-with-basis).
- **Outdated:** superseded by correction while retaining history (late back-fills, lab overrides). Required: supersede-chain pointer.
Transition discipline: Missing→Probable/Confirmed needs named basis; Conflicting blocks incident closure for in-scope links; all transitions append AuditEntry. UI rule: provenance chips on every trace hop; exception queries are the working surface for Missing/Conflicting/Uncertain.

## 18. Incident State Model

Derived from VFA/CV-1824, HCMC rapid-team, PA-7429, and international response patterns — not the rejected 10-step template. Per transition: actor, trigger, required evidence, generated actions, notification, completion, failure path.
- **Normal → Reported.** Actor: any staff/site reporter. Trigger: suspicion report (illness cluster, sample flag, supplier notice, inspection finding). Evidence: report text + reporter + time. Actions: incident opened, manager paged. Notify: internal only. Fail: duplicate → merge.
- **Reported → Under Investigation.** Actor: incident manager. Trigger: verification of common meal/group + sample seizure attempt. Evidence: case count, common session(s), sample availability (or Đồng Nai-style absence note). Actions: trace queries run (UC5). Notify: internal + authority hotline per local plan. Fail: no commonality → close as False Alarm (logged).
- **Under Investigation → Contained.** Actor: incident manager. Trigger: exposure scope computed (with uncertainty bands). Evidence: forward/backward trace result. Actions: holds placed (UC6), audiences notified per gate (UC7). Notify: sites, supplier(s), authority, affected-group reps. Fail: unverified holds past deadline → escalate.
- **Contained → Resolved.** Actor: incident manager + authority. Trigger: lab/result + root-cause finding + corrective actions defined. Evidence: lab docs, cause statement, corrective list. Actions: holds lifted or converted to recall/disposal with sweep evidence. Notify: all-clear per audience. Fail: cause unknown → resolve with monitoring conditions, explicitly marked.
- **Resolved → Documented.** Actor: food-service manager. Trigger: report dossier complete (UC8 checklist). Evidence: full timeline + attachments. Actions: archive; authority submission logged. Fail: missing required attachment → submission blocked.
Recall is a scoped action inside Contained (distributed product: supplier notification + authority-ordered recall mirroring VFA recall-decision mechanics), not a separate universe. Every transition is permission-checked and audit-logged; notifications are state-gated (no external blame before Under Investigation — the cucumber guard).

## 19. Evaluation Plan

Scenarios: (a) §14 incident run on seeded dirty data; (b) no-sample variant (Đồng Nai pattern: trace from dish-memory only); (c) supplier-notice variant (suspect lot flagged pre-illness → forward trace + preventive hold). Datasets: seeded operation set (§15 volumes + intentional defects) and a clean-control subset to isolate uncertainty-handling value. Manual baseline: the same scenarios executed by a two-person team using paper logbooks + invoices + phone (timed). Experiments: within-subjects run of the three scenarios on paper vs system, order counterbalanced; lab-result and authority-report completeness judged against a checklist derived from CV-1824 + UC8. Metrics (each justified): trace-back accuracy (% correct lots for target sessions vs ground truth), false inclusion (% wrongly included lots/meals — over-hold cost), trace completeness (% exposure links resolved vs Missing), missing-link detection (% seeded defects surfaced in exception lists), response time (report→exposure-scope, report→holds-confirmed), action completion (% holds confirmed with evidence by deadline), report completeness (checklist score), usability (task time + error rate for receiving/prep logging by non-technical staff). Expected improvement evidence: system beats paper on response time and completeness while holding false inclusion flat or better — the claim the build must earn, not assume.

## 20. Software Engineering Analysis

This is an SE project, not CRUD, because the hard parts are domain, coordination, and integrity problems: (1) **Domain modeling with identity chaos** — supplier aliases, lot proxies, verbatim-vs-canonical codes, supersede chains; naive tables silently split traces. (2) **Multi-actor workflows with permissions** — kitchen/site/manager/incident/authority-read-only roles over shared mutable incident state, with concurrent edits during an event (two sites confirming holds simultaneously; conflict-safe task states). (3) **Temporal/lineage relations** — batch→session holdover across days, late back-fills that must not rewrite history (Outdated chains), traversal queries in both directions with per-hop provenance. (4) **State-machine integrity** — §18 transitions with evidence preconditions and notification gates; illegal jumps (e.g., external notification from Reported) rejected by construction. (5) **Incomplete/conflicting data as normal input** — validation that *requires* figures yet *accepts* Missing/Conflicting as explicit states (the opposite of typical form validation). (6) **Evidence/audit immutability** — append-only audit trail, attachment integrity, report reproducibility. (7) **Task coordination semantics** — deadlines, escalation, confirmations with evidence, sweep verification. None of this is buzzword-driven: each item maps to an observed failure (F1–F8) or incident lesson; the boring parts (auth, CRUD screens) are scaffolding around these seven.

## 21. Risks

| Risk | Why it matters | How to test | Mitigation |
|---|---|---|---|
| R1. Kitchen-staff adoption burden | Triple recording kills usage (Khánh Hòa pain; K3) | Timed receiving/prep logging vs paper during scenario runs (§19 usability) | Replace-one-artifact contract; one-tap batch logging; no parallel system |
| R2. Lot-proxy proliferation | Proxies could degrade into meaningless IDs without standards | Metric: % forward traces resolving to Confirmed vs proxy-only chains | Proxy namespaced per delivery line + supplier; merge tooling; Confirmed-share reported honestly |
| R3. Formality gaming ("đạt"-only digitized) | Reproduces the exact fraud inspectors already detect | Attempt empty/pass-only entries in testing; verify validation blocks | Require figures (qty, supplier, time); rejection logging celebrated in UX |
| R4. Over-hold cost from Uncertain links | False inclusion wastes food and trust | False-inclusion metric vs paper baseline | Uncertainty bands shown; hold scope recommends Confirmed-first with explicit expansion |
| R5. Premature-notification liability | Cucumber-pattern blame destroys credibility | Gate tests: attempt external notify from Reported state | State-gated templates; send log; legal-review note in report export |
| R6. School-directive gap (Sở GD&ĐT unread) | School-specific duties may exceed QĐ1246 baseline | Partner/school-contract review before school pilot | Flagged as pre-pilot validation task; factory-canteen pilot unaffected |
| R7. No partner site yet | Workflows stay simulation-validated | Semester-week-X partner checkpoint; paper-baseline runs with real kitchen staff if reachable | Simulation-first design (§15); partner need bounded to validation, not to build |
| R8. Scope creep into ERP/POS/national platform | Semester death by ambition (K8) | Every feature mapped to F1–F8 or cut | §15 boundary notes enforced at planning; kill-test re-run per milestone |

## 22. Kill Conditions

Adjudicated honestly; any holding condition narrows or rejects per verdict:
- **K1. Existing-system sufficiency.** *Verdict: does not hold.* 15-product census (§6): no product fuses kitchen lineage with incident coordination; closest (FoodDocs) is checklist-first. Differentiation is structural (data model), not cosmetic.
- **K2. Missing data.** *Verdict: holds partially → narrowed.* Lot IDs and transfers are Sometimes-available/Rare (§8). Response: proxies + Missing-as-first-class + simulation strategy; transfers optional. MVP entities all clear the gate.
- **K3. Admin burden.** *Verdict: holds as constraint → design-bound.* Khánh Hòa 2026 pain is direct evidence. Response: replace-one-artifact contract + usability metric (§19); violation = build failure, not user failure.
- **K4. Identifier inconsistency.** *Verdict: holds → modeled.* Alias→canonical registry + verbatim code preservation (§16); cross-org standardization explicitly out of scope.
- **K5. Cross-org impracticality.** *Verdict: holds → scoped out.* Single-operation MVP; supplier/authority are notified parties, not co-tenants. Multi-org exchange is Later.
- **K6. No gain over paper.** *Verdict: testable, must earn.* Paper-baseline experiments (§19) decide; if system doesn't beat paper on response time/completeness, the project fails on its own terms.
- **K7. Non-information bottleneck.** *Verdict: does not hold as blocker.* Incidents show information/coordination as *a* binding constraint (ambiguity, disclosure lag, unverified sweeps) alongside labs and care — the system claims only the information lane, never diagnosis.
- **K8. Semester infeasibility.** *Verdict: holds → narrowed.* Full chain + hospital diets + cross-org would not fit. Response: §15 MVP (one operation, CRUD-plus-workflows, no AI/OCR/sensors) is sized to a semester team; Later list is gated.
- **K9. Graph without value.** *Verdict: holds against graph tech → conceptual only.* Lineage traversal justifies linked records + queries, explicitly not a graph database or any stack (§16). No technology selected.
- **K10. ERP-with-new-UI.** *Verdict: guarded.* Differentiation test: any release must demo a forward or backward trace over uncertain links that no surveyed ERP/POS/checklist flow can express. Otherwise it is a UI, not a product — cut it.
No condition forces rejection; K2–K5 and K8 forced the narrowing recorded in §15 and §25.

## 23. Alternative Product Directions

| Direction | Problem fit | Unmet need | Software leverage | Data feasibility | Student feasibility | Differentiation |
|---|---|---|---|---|---|---|
| A. Traceability-first (lineage registry) | Medium: records without response leave F5–F8 | Medium: upstream tools exist | Low–Medium: links without workflow | Same lot pain, no coordination payoff | High: simpler | Low: resembles ERP lot-where-used |
| B. Incident-first (response coordination) | Medium: fast chat-ops without lineage = blind holds | Medium: generic incident tools exist | Medium: tasks/notifications | Avoids lot pain but loses precision | High | Low: generic ITSM-for-kitchens |
| C. Recall-first (hold/recall execution) | Narrow: only the Contained slice | Low: plant recall tools exist | Medium: sweep verification is real leverage | Needs lineage anyway | Medium | Medium: execution focus is fresh but orphaned |
| D. Evidence-first (audit/report compiler) | Narrow: only F7 + inspection readiness | Low: checklist tools + spreadsheets cope | Low: document assembly | Easiest data | High | Low: Safe Food Pro adjacent |
| E. Compliance-first (3-step digitization) | Medium: eases K3 but preserves formality risk | Low: FoodDocs/Zip HACCP adjacent | Low: digitized checkbox | Easiest, but R3 | High | None: checklist ≠ traceability |
| **F. Trace-and-respond (chosen)** | High: F1–F8 as one loop | High: census void (§7) | High: lineage × coordination × uncertainty | Gated but feasible (§8) | Medium: 7 hard SE problems (§20), semester-sized after narrowing | High: no incumbent data model expresses it |
Selection: **F**, because only the fusion earns software leverage over paper (K6) and over incumbents (K1/K10): lineage without coordination is a registry; coordination without lineage is a chat app. R3 eliminates E; A–D each abandon half the evidenced failures.

## 24. Final Refined Concept

**Who for.** One institutional catering operation — e.g., a caterer running a factory canteen (1 kitchen, 2 serving lines, ~1,500 set meals/day) — its kitchen staff, storekeeper, site leads, food-service manager, and whoever takes the incident-manager role that day.
**Exact problem.** When suspicion arises, the operation cannot say which source lots went into the meals served or who ate them, and it coordinates the response over chat with no shared state — so exposure tracing takes hours or fails (no-sample cases), holds are unverified, notifications are late or reckless, and the authority report is hand-assembled from mismatching papers.
**Today instead.** Paper 3-step logbooks with back-filled "đạt" rows, invoices that prove purchase but not lots, sample jars with unlinked labels, Zalo/phone cascades, and retyped timelines — the exact workaround chain in F1–F8, confirmed by 2026 enforcement-training evidence.
**Software change.** Capture delivery→batch→meal→session links in seconds as a replacement for paper rows; on suspicion, run forward/backward/exception traces over uncertainty-explicit links, drive holds/notifications/evidence from the same state machine, and export the authority dossier. Never a safety verdict — exposure and response completeness only.
**Why meaningful.** Every hour of exposure ambiguity is unconsumed-or-re-served risk plus eroding trust with workers, parents, and authorities; every unverified hold is a potential re-service; every hand-built report is a liability surface. The system attacks exactly those three.
**Why unsolved.** Upstream traceability stops at the plant dock, downstream meal systems start at the menu, checklist apps have no lineage objects, and ERPs model one company's inventory — none models kitchen→meal→session→group links with missing/conflicting tolerance plus coordinated response (15-product census, §6).
**Smallest useful version.** §15 Must-Have slice running the §14 scenario on dirty seeded data: receive, batch-log, bind, trace both directions, hold with confirmation, notify through gates, export the report. Explainable in one paragraph (this section); demonstrable experimentally (§19).

## 25. Final Decision

**Proceed with narrowing.**
The problem is specific and evidenced (Tier-1 Vietnam operational pain + no-sample investigations + 2026 fatal cases; seven international incidents with matching info/coordination bottlenecks); reachable users exist (caterers, kitchen staff, site managers — the Khánh Hòa 209-delegate population is the recruiting pool archetype); alternatives were investigated (15 products, 6 directions) with a structural — not cosmetic — differentiation; the workflow is genuinely unresolved (four lineage breaks, no incumbent); software leverage is material (shared lineage+coordination state vs paper+chat); data is realistically obtainable under the gate (proxies, Missing-as-data, simulation-seeded dirt); semester scope fits after the cuts (single operation, no AI/OCR/sensors/ERP/POS/national platform, no graph tech); and nothing in the system determines food safety. The narrowing — single-operation trace-and-respond on the evidenced sub-chain, transfers optional, hospital/university/cross-org deferred — is the evidence speaking, not ambition shrinking silently: each cut traces to an adjudicated kill condition (K2–K5, K8). Pre-build obligations: confirm QĐ1246 gram/hour specs from primary text, read applicable school-directive before any school pilot (R6), and secure at least validation access to one real kitchen before claiming paper-baseline victory (R7/K6).
