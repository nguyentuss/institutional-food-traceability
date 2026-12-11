# Onboarding: User Workflow — KitchenTrace Respond

This guide is for people who **use** the app: kitchen staff, storekeepers, site
managers, food-service and incident managers, authority inspectors and org admins.
It explains what each role does, screen by screen, and what the app will block.

The UI is in Vietnamese. Menu names are given as **Vietnamese (English)**.
For who-can-do-what at a glance, see [USER_DIAGRAM.md](USER_DIAGRAM.md).

---

## 1. Before you start

### Try it with demo data

```bash
cp .env.example .env
python manage.py migrate
python manage.py seed_demo --seed 42
python manage.py seed_incident
python manage.py runserver
```

Open http://127.0.0.1:8000/accounts/login/. The demo organization is **An Phát
Catering**. Every demo user has the password `DemoPass123!`:

| Username | Role |
|---|---|
| `demo_kitchen_staff` | Kitchen staff |
| `demo_storekeeper` | Storekeeper |
| `demo_site_manager` | Site / shift manager |
| `demo_food_service_manager` | Food-service manager |
| `demo_incident_manager` | Incident manager |
| `demo_authority_readonly` | Authority inspector (read-only) |
| `demo_org_admin` | Org admin |

The demo incident is **INC-0610-01: 9 ca nôn sau S1** (9 vomiting cases after
session S1), already in state REPORTED with a suspect pork lot.

### The menu

You only see the menu items your role can use. After login you land on
**Tổng quan (Overview)**.

| Menu | Page | What it is for |
|---|---|---|
| Tổng quan (Overview) | `/` | Today's counts, active incidents, overdue holds, data gaps, recent activity |
| Tiếp nhận (Receiving) | `/receiving/` | Record supplier deliveries |
| Chế biến (Prep) | `/batches/` | Record cooking batches and which lots went in |
| Buổi ăn (Sessions) | `/sessions/` | Record serving sessions and headcounts |
| Lưu mẫu (Samples) | `/samples/` | Log retained food samples |
| Explorer | `/trace/` | Visual trace: lot → batch → meal → session, both directions |
| Ngoại lệ (Exceptions) | `/exceptions/` | Missing or inconsistent records to fix |
| Sự cố (Incidents) | `/incidents/` | Report and manage incidents |
| Minh chứng (Evidence) | `/evidence/` | Photos, lab documents, notes |
| Nhật ký (Audit log) | `/audit/` | Every change, who and when; cannot be edited |

If you open a page your role cannot use, you get a 403 page that names your role.

---

## 2. The daily workflow (every service day)

The chain the app builds every day is:

**Delivery → Lot → Prep batch → Meal → Serving session → Retained sample**

If any link is missing, the trace still works but shows a gap
(**THIẾU (MISSING)**) instead of hiding it. Record each step **at the moment you
do the work**; late entries are marked and count as less certain.

### Step 1 — Receive a delivery (kitchen staff, storekeeper, site manager)

Menu **Tiếp nhận** → new delivery (`/receiving/new/`).

1. Pick the **supplier** and type the **invoice reference**.
2. In the lines box, type one line per item: `product,quantity,unit`
   — for example `Thịt heo,40,kg`. Unit defaults to `kg` if left out.
3. Save.

What happens:
- Each line becomes a **lot**. Items with no supplier lot code get a proxy code
  such as `PROXY-12-01`; that is expected for fresh produce.
- A new product name creates the product automatically.
- If the same supplier already delivered **today**, the delivery is saved but
  flagged **duplicate** with a warning. Nothing is overwritten; a manager resolves it
  from **Ngoại lệ**.

### Step 2 — Record a prep batch (kitchen staff, storekeeper)

Menu **Chế biến** → new batch (`/batches/new/`).

1. Enter the **dish**, **kitchen**, and any notes.
2. **Lot IDs**: type the IDs of the lots you used, separated by commas. The form
   lists today's lots to help. **If you leave it blank, the app links up to 5 of
   today's lots automatically** — check this is what you want.
3. Tick **entered late** if you are filling this in after cooking.
4. Save.

Lot links from a normal entry are **CONFIRMED**; from a late entry, **PROBABLE**.

> Site managers cannot create batches.

### Step 3 — Record a serving session (kitchen staff, storekeeper, site manager)

Menu **Buổi ăn** → new session (`/sessions/new/`).

1. Pick the **location**, **date** and **slot**.
2. Enter the **roster reference**, the **headcount** (people actually served)
   and the **roster count** (people on the list).
3. **Meal IDs**: the meals served, separated by commas.
4. Save.

If headcount and roster count differ by more than 5 people or 5%, the app
warns **Lệch sĩ số lượng** (headcount mismatch) and lists it under Exceptions.

### Step 4 — Log the retained sample (kitchen staff, storekeeper)

Menu **Lưu mẫu** → new sample (`/samples/new/`).

1. Pick the **meal**, the **batch** and the **session**, and the **storage slot**.
2. Save.

If you leave the batch or session empty, the sample is saved as **UNCERTAIN**
and shows up as an unlinked sample in Exceptions. Fill both whenever you can.

> Site managers cannot log samples.

### Step 5 — Clear exceptions (storekeeper, site manager, managers)

Menu **Ngoại lệ** shows what would weaken a trace later:

| Exception | Meaning | Usual fix |
|---|---|---|
| Lô thiếu mã | Lot has no supplier code (proxy only) | Add the code from the invoice if there is one |
| Mẫu chưa liên kết | Sample missing its batch or session | Link it |
| Xung đột số lượng | Two different quantities recorded for a line | Decide which is right; both are kept |
| Trùng phiếu | Possible duplicate delivery | Confirm duplicate or genuine second delivery |
| Lệch headcount | Headcount vs roster mismatch | Check the roster |
| Nhập trễ | Batch entered late | Nothing to fix; it stays PROBABLE |
| Món chưa có mẻ | Meal with no batch linked | Link the batch |

The overview page shows the same counts.

---

## 3. The incident workflow (when people fall ill)

Care for the affected people first. Then follow the stages below. Each stage
needs certain information before the app lets you move on, and it tells you what
is missing if you try too early.

```
REPORTED → UNDER_INVESTIGATION → CONTAINED → RESOLVED → DOCUMENTED
    └──────────────┴──→ FALSE_ALARM (with a reason)
```

### Stage 1 — Report (anyone except the authority inspector)

Menu **Sự cố** → new incident (`/incidents/new/`). Fill in:

- **Title** — short and factual, for example "9 ca nôn sau S1".
- **Case count** — how many people are affected.
- **Common meals** — what the affected people ate in common.
- **Common sessions** — serving session IDs, comma-separated.
- **Sample status** — where the retained sample is, or say explicitly that there
  is none.
- **Suspect lot ID** — if one is suspected. The trace and exposure numbers
  depend on this.

The incident starts as **REPORTED**. At this stage you can notify **internal**
staff only; the app refuses to notify suppliers, the authorities, sites or group
representatives until the report is verified.

### Stage 2 — Investigate (incident manager, food-service manager)

On the incident page, choose **change state** (`/incidents/<id>/transition/`) →
**Điều tra (UNDER_INVESTIGATION)**.

Needs: case count, common meals and a sample note (all from the report).

Then open the incident's **trace** (`/incidents/<id>/trace/`):
- **Forward**: from the suspect lot to every batch, meal and session it reached,
  with the number of people served (exposure scope).
- **Backward**: from the common sessions back to the suppliers.
- Every link carries a label; read section 5 before drawing conclusions.

You can also use **Explorer** (`/trace/`) to look at any lot, meal or session.

### Stage 3 — Contain (managers create holds; floor staff confirm them)

**Create holds** (incident manager, food-service manager):
`/incidents/<id>/holds/new/`. Pick the scope (**lot, batch, meal or session**),
the lot if relevant, a description and a **deadline**.

**Confirm holds** (kitchen staff, storekeeper, site manager, managers):
open the incident's **holds** page (`/incidents/<id>/holds/`) and confirm each one
with a **photo** or a written **acknowledgement**. Without one of those the app
refuses: *"CONFIRMED cần ảnh hoặc xác nhận (photo/ack)"*.

A hold that passes its deadline unconfirmed becomes **ESCALATED** the next time
anyone opens the incident list or holds page. Overdue holds also show on the
overview page.

Then change the state to **Khoanh vùng (CONTAINED)**. Needs: at least one hold.

### Stage 4 — Notify (incident manager, food-service manager)

`/incidents/<id>/notify/`. Choose the audience:

| Audience | Vietnamese | Allowed from |
|---|---|---|
| INTERNAL | Nội bộ | Any state |
| SITE | Điểm phục vụ | After REPORTED |
| SUPPLIER | Nhà cung cấp | After REPORTED |
| AUTHORITY | Cơ quan | After REPORTED |
| GROUP_REPS | Đại diện nhóm ăn | After REPORTED |

Fill in **why**, **what next**, **by when** and an **evidence reference**. Some
audience and state pairs have a ready-made template. Supplier and authority
messages are marked **SIMULATED** in this build: they are logged, not sent.

### Stage 5 — Resolve (incident manager, food-service manager)

Change state to **Giải quyết (RESOLVED)**. On the same form fill in:
- **Nguyên nhân (cause)**
- **Khắc phục (corrective actions)**
- **Ghi chú lab (lab note)** — this attaches a LAB evidence item. You can also
  upload the lab PDF from **Minh chứng** with kind **Lab**.

Needs: cause, corrective actions and at least one LAB evidence item. The app
attaches lab documents; it never interprets results.

### Stage 6 — Document (incident manager, food-service manager)

Change state to **Hồ sơ (DOCUMENTED)**. Needs: cause, corrective actions, at
least one evidence item and at least one notification. If anything is missing,
the error lists it.

Open the **dossier** (`/incidents/<id>/report/`): summary, exposure scope, trace,
unresolved gaps, evidence, holds, notifications, timeline and resolution. Add
`?format=csv` to download the trace edges as CSV.

### False alarm

From REPORTED or UNDER_INVESTIGATION, choose **Báo động giả (FALSE_ALARM)** and
give a reason. It is final.

### Tasks the app creates for you

Each stage change adds a task: *Run trace + verify samples*, *Verify all holds
confirmed*, *Prepare dossier checklist*, *Archive evidence chain*.

---

## 4. Role cheat sheets

### Kitchen staff
Daily: receive deliveries, record batches, record sessions, log samples.
Incidents: report one, confirm holds with a photo, upload photo evidence.
Can view incidents and traces. Cannot see Exceptions or the dossier.

### Storekeeper
Daily: receive deliveries (morning rush), batches, sessions, samples, and work
through **Ngoại lệ**. Incidents: report, confirm holds, upload evidence.

### Site / shift manager
Daily: receive deliveries, record sessions and **check headcounts**, review
Exceptions. Incidents: report, carry out and confirm holds, read the dossier and
audit log. Cannot record batches or samples.

### Incident manager
Runs incidents end to end: stage changes, trace, holds, notifications, evidence,
dossier. Does **not** do daily recording.

### Food-service manager
Everything above except user administration. Usually the backup incident lead.

### Authority inspector (read-only)
Sees: Overview, Explorer, Incidents, Evidence, Audit log, and each incident's
dossier. **Cannot change anything**: every save is refused with *"Read-only role:
no mutations."*

### Org admin
Has every permission in the app. User and role management is done in Django
admin (`/admin/`); see the known gaps below.

---

## 5. Reading the labels

Labels describe **how sure the record is**, never whether food is safe. The app
never says "contaminated", "safe" or "guilty".

| Label | Meaning |
|---|---|
| CONFIRMED | Recorded at the time of work, links complete |
| PROBABLE | Likely right, e.g. entered late |
| UNCERTAIN | Some link is missing or unverified, e.g. sample with no batch |
| MISSING (THIẾU) | The link does not exist in the records; a gap to investigate |
| CONFLICTING | Two records disagree; both values are kept |
| OUTDATED | Replaced by a newer record (corrections never overwrite) |

Hold states you will see: PENDING, ASSIGNED, CONFIRMED, ESCALATED.

---

## 6. 20-minute demo walkthrough

Uses the demo data from section 1.

1. **`demo_storekeeper`** → Tiếp nhận → add a delivery with two lines, e.g.
   `Rau muống,5,kg` and `Đậu,3`. The demo data already has deliveries from
   every supplier today, so even this first one shows the duplicate warning.
   Open Ngoại lệ → Trùng phiếu to find it.
2. **`demo_kitchen_staff`** → Chế biến → add a batch, tick *entered late*.
   Note the menu has no Ngoại lệ.
3. **`demo_incident_manager`** → Sự cố → open INC-0610-01 → Trace. Note the
   exposure scope and any MISSING gaps.
4. Try **Notify → Nhà cung cấp** now: it is blocked (still REPORTED).
5. Change state → **UNDER_INVESTIGATION** (the demo report already has the
   case count, common meals and sample note).
6. Try **CONTAINED**: blocked, no hold yet. Create a hold on the suspect lot with
   a deadline, then change state → **CONTAINED**.
7. **`demo_site_manager`** → the incident's holds page → confirm the hold with a note.
8. **`demo_incident_manager`** → Notify → Nhà cung cấp (shows SIMULATED).
9. Change state → **RESOLVED** with a cause, corrective actions and a lab note.
10. Change state → **DOCUMENTED**, then open the dossier.
11. **`demo_authority_readonly`** → open the dossier and audit log; there are no
    buttons to change anything.

---

## 7. Known gaps in this build (read before training real users)

These come from the current code. Trainers should know them; developers should
fix them before a pilot.

1. **No screen to add suppliers, serving locations or meals, or to link a
   batch to a meal.** These exist only in the demo seed. The
   operations models are not in Django admin either. Without meal↔batch links,
   new data cannot be traced from lot to session.
2. **Holds cannot be assigned to a person.** The hold form has no assignee and the
   code does not save one, so holds stay PENDING until confirmed.
3. **Auto-created incident tasks have no assignee**, so "my tasks" on the incident
   list stays empty.
4. **Org admin cannot use `/admin/` by default.** Demo users are not staff
   accounts; someone must run `python manage.py createsuperuser` and add users and
   memberships there.
5. **Batch, session and suspect-lot fields take numeric IDs** typed by hand, so
   staff need the ID from the list pages.
6. **A user in two organizations** is placed in whichever membership the database
   returns first.
