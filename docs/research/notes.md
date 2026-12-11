# Research Notes — Institutional Food Traceability & Incident Response

Method: decompose 23 phases into chained sub-tasks (prompt chaining); generate-knowledge before synthesis; self-consistency via ≥2 sources for key claims; self-critique pass before final synthesis.
Tooling: web_search + read (URLs, PDFs); minimum sufficient. CloakBrowser fallback only if blocked primary source materially important.

## Claim log format
`claim | source URL | date | geography | tier | verbatim measurement vs interpretation`

Tiers: 1=law/regulation/authority, 2=official stats/peer-review/standards, 3=reputable news, 4=industry reports, 5=case studies/academic cases, 6=vendor docs, 7=anecdote/social — pain leads only.

## Log
(append below; nothing directly read this session = `unverified — confirm first`)

## Claim log (session 2026-09-16)
- QĐ 1246/QĐ-BYT 31/3/2017: 3-step check + retained sample ≥30 suất | https://atvstp.org.vn/quyet-dinh-1246-qd-byt-kiem-thuc-ba-buoc-luu-mau-thuc-an (updated 13/08/2026) | Vietnam national | Tier 4 (private consultant summary; primary text not rendered) | verbatim: applies to bếp ăn tập thể etc.; interpretation: 100g/24h figures need primary confirmation
- Khánh Hòa training 30–31/7/2026, 209 delegates, PA 7429/PA-UBND 18/11/2025, business pain in thu mua/bảo quản/lưu mẫu | https://vfa.gov.vn/...khanh-hoa... (03/08/2026) | Khánh Hòa, VN | Tier 1 | verbatim as published
- Tuyên Quang suspected poisoning 09/09/2026: 3 critical, 2 dead, plant-based drink, CV 1824/ATTP-NĐTT | https://vfa.gov.vn/...tuyen-quang... | Tuyên Quang, VN | Tier 1 | verbatim counts
- Đồng Nai 2013: 6 ate/5 ill, suspected chà bông/giò lụa/bánh tét, `không lấy được mẫu thức ăn` | https://vfa.gov.vn/...dong-nai... (26/09/2013) | Đồng Nai, VN | Tier 1 | verbatim: no sample obtained
- HCMC bánh-mì investigation directive exists (index listing); body HTTP 500 | https://vfa.gov.vn (index) | HCMC, VN | Tier 1 (existence only) | content unverified
- FDA FSMA-204: KDE/CTE, 24h; enforcement not before 2028-07-20; page modified 2026-07-24 | https://www.fda.gov/...traceability... | USA | Tier 1 | verbatim
- EU Reg 178/2002 Art 18 one-step-back/forward; Art 19 withdrawal/recall | https://eur-lex.europa.eu/eli/reg/2002/178/oj + https://food.ec.europa.eu/... | EU | Tier 1 | verbatim duty, interpretation: record-linkage not system
- 7 international incidents (McDonald's 2024, Boar's Head 2024, PCA 2008-09, Germany EHEC 2011, SA listeriosis 2017-18, Bihar 2013, WanaBana 2023-24) | agent://InternationalIncidents | various | Tier 1 (CDC/FDA) + Tier 5 (narratives) | see pack
- 15 products surveyed, none covers kitchen lineage + incident coordination | agent://ProductCensus | mostly US/global | Tier 6 | positioning-level verified, sub-detail marked inference

## Self-critique (pre-synthesis, 2026-09-16)
1. Weakest link: Vietnam school-specific directives (Sở GD&ĐT) not directly read — final doc MUST NOT claim school-meal rules beyond QĐ1246 + HCMC/Khánh Hòa operational evidence; mark gap.
2. Search engines fully bot-blocked — incident/product discovery leaned on direct reads + candidate lists; mitigated by Tier-1 anchoring, but Vietnam case counts beyond VFA pages are unverified — do not cite.
3. 1246 gram/hour figures from Tier-4 consultant — hedge in final doc, require primary confirmation before build.
4. Starting hypothesis chain (Supplier→...→Served Group) partially contradicted: transfers/preparation often unrecorded — MVP MUST narrow to evidenced sub-chain + simulation strategy, not assume full chain.
5. Forced 10-step incident template rejected: evidence shows detection→care→report→verify→trace→hold→notify→resolve→document with loops; state model derived from that.
6. Decision tension: Proceed vs Conditional (no partner yet). Resolve: Proceed WITH NARROWING — problem/users/data-feasibility evidenced; partner need listed as risk with test, not blocker, since single-operation scope is simulatable.
