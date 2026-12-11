"""Deterministic dirty seed: 1 org, 5 suppliers, 20+ deliveries, 30+ batches, 12+ meals, 20+ sessions."""

import random
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandParser
from django.utils import timezone

from kitchentrace.accounts.models import Membership, Organization
from kitchentrace.core.enums import DeliveryState, Provenance, Role
from kitchentrace.operations.models import (
    BatchLotUse,
    Delivery,
    DeliveryLine,
    Lot,
    Meal,
    MealBatch,
    PreparationBatch,
    Product,
    RetainedSample,
    ServingLocation,
    ServingSession,
    SessionMeal,
    Supplier,
    SupplierAlias,
)


class Command(BaseCommand):
    help = "Seed dirty demo dataset (deterministic via --seed)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args: Any, **opts: Any) -> None:
        seed = opts["seed"]
        rng = random.Random(seed)
        now = timezone.now()
        user_model = get_user_model()
        org, _ = Organization.objects.get_or_create(name="An Phát Catering")
        # users per role
        roles = [
            Role.KITCHEN_STAFF,
            Role.STOREKEEPER,
            Role.SITE_MANAGER,
            Role.FOOD_SERVICE_MANAGER,
            Role.INCIDENT_MANAGER,
            Role.AUTHORITY_READONLY,
            Role.ORG_ADMIN,
        ]
        users = {}
        for r in roles:
            u, _ = user_model.objects.get_or_create(username=f"demo_{r.lower()}")
            u.set_password("DemoPass123!")
            u.save()
            Membership.objects.get_or_create(user=u, org=org, defaults={"role": r})
            users[r] = u
        # 5 suppliers + aliases (verbatim preserved)
        sup_names = [
            "NCC Hòa Phát",
            "Rau Xanh Đà Lạt",
            "Gạo Thơm ST25",
            "Thực phẩm Khô Sài Gòn",
            "Gia vị Chợ Lớn",
        ]
        suppliers = []
        for n in sup_names:
            s, _ = Supplier.objects.get_or_create(
                org=org, canonical_name=n, defaults={"external_ids": [f"EXT-{n[:3]}"]}
            )
            suppliers.append(s)
        SupplierAlias.objects.get_or_create(
            org=org, alias="Cty Hoa Phat", defaults={"supplier": suppliers[0]}
        )
        SupplierAlias.objects.get_or_create(
            org=org, alias="Công ty Hòa Phát", defaults={"supplier": suppliers[0]}
        )
        products = {}
        for pname in [
            "Thịt heo",
            "Rau cải",
            "Gạo",
            "Trứng gà",
            "Đậu hũ",
            "Cá",
        ]:
            p, _ = Product.objects.get_or_create(
                org=org, name=pname, defaults={"unit_options": ["kg"]}
            )
            products[pname] = p
        loc1, _ = ServingLocation.objects.get_or_create(org=org, name="Line 1 (ngày)")
        loc2, _ = ServingLocation.objects.get_or_create(org=org, name="Line 2 (đêm)")
        pork_sup, greens_sup = suppliers[0], suppliers[1]
        pork_product, greens_product = products["Thịt heo"], products["Rau cải"]
        # --- anchor pork proxy lot (suspect) + greens confirmed lot ---
        pork_lot = Lot.objects.create(
            org=org, supplier=pork_sup, product=pork_product, proxy_code="LOT-HP-0610-A"
        )
        greens_lot = Lot.objects.create(
            org=org, supplier=greens_sup, product=greens_product, external_code="LOT-X-0610"
        )
        d0 = Delivery.objects.create(
            org=org,
            supplier=pork_sup,
            received_at=now - timedelta(days=1, hours=3),
            receiver=users[Role.KITCHEN_STAFF],
            invoice_ref="HD-0610-HP",
        )
        DeliveryLine.objects.create(
            delivery=d0, product=pork_product, qty_received=Decimal("40"), unit="kg", lot=pork_lot
        )
        d1 = Delivery.objects.create(
            org=org,
            supplier=greens_sup,
            received_at=now - timedelta(days=1, hours=2),
            receiver=users[Role.KITCHEN_STAFF],
            invoice_ref="HD-0610-X",
        )
        DeliveryLine.objects.create(
            delivery=d1,
            product=greens_product,
            qty_received=Decimal("30"),
            unit="kg",
            lot=greens_lot,
        )
        # --- 20+ more deliveries (deterministic) ---
        pnames = list(products.keys())
        for i in range(22):
            s = suppliers[i % 5]
            p = products[pnames[i % len(pnames)]]
            ext = (
                None if (i % 4 == 0) else f"EXT-{seed}-{i:03d}"
            )  # every 4th: no-lot fresh -> proxy
            lot = Lot.objects.create(
                org=org,
                supplier=s,
                product=p,
                external_code=ext,
                proxy_code=None if ext else f"PROXY-{seed}-{i:03d}",
            )
            d = Delivery.objects.create(
                org=org,
                supplier=s,
                received_at=now - timedelta(days=rng.randint(0, 6), hours=rng.randint(0, 10)),
                receiver=users[Role.STOREKEEPER],
                invoice_ref=f"HD-{seed}-{i:04d}",
            )
            line = DeliveryLine.objects.create(
                delivery=d,
                product=p,
                qty_received=Decimal(str(rng.randint(5, 60))),
                unit="kg",
                lot=lot,
            )
            if i == 3:
                # quantity conflict invoice<->logbook (CONFLICTING)
                line.qty_invoiced = line.qty_received + 5
                line.save(update_fields=["qty_invoiced"])
            if i == 5:
                line.rejected = True
                line.reject_reason = "Hôi, nhiệt độ cao"
                line.save(update_fields=["rejected", "reject_reason"])
        # duplicate delivery (same supplier+date+lines -> flagged)
        ddup = Delivery.objects.create(
            org=org,
            supplier=pork_sup,
            received_at=d0.received_at,
            receiver=users[Role.KITCHEN_STAFF],
            invoice_ref="HD-0610-HP-DUP",
            state=DeliveryState.DUPLICATE_FLAGGED,
            duplicate_of=d0,
        )
        DeliveryLine.objects.create(
            delivery=ddup, product=pork_product, qty_received=Decimal("40"), unit="kg", lot=pork_lot
        )
        # --- batches: 30+ (anchor two first) ---
        b_pork = PreparationBatch.objects.create(
            org=org,
            dish="B-0610-THIT (thịt kho)",
            kitchen="Bếp trung tâm",
            started_at=now - timedelta(days=1, hours=1),
            cook=users[Role.KITCHEN_STAFF],
        )
        BatchLotUse.objects.create(
            batch=b_pork,
            lot=pork_lot,
            qty_used=Decimal("25"),
            provenance=Provenance.CONFIRMED,
            basis="entered at prep",
        )
        b_soup = PreparationBatch.objects.create(
            org=org,
            dish="B-0610-CANH (canh cải)",
            kitchen="Bếp trung tâm",
            started_at=now - timedelta(days=1),
            cook=users[Role.KITCHEN_STAFF],
        )
        BatchLotUse.objects.create(
            batch=b_soup,
            lot=greens_lot,
            qty_used=Decimal("20"),
            provenance=Provenance.CONFIRMED,
            basis="entered at prep",
        )
        all_lots = list(Lot.objects.filter(org=org))
        for i in range(30):
            b = PreparationBatch.objects.create(
                org=org,
                dish=f"Món {i:02d}",
                kitchen="Bếp trung tâm",
                started_at=now - timedelta(days=rng.randint(0, 6), hours=rng.randint(0, 12)),
                cook=users[Role.KITCHEN_STAFF],
                entered_late=(i == 7),
            )
            for lot in rng.sample(all_lots, k=rng.randint(1, 3)):
                prov = (
                    Provenance.PROBABLE
                    if (i == 7)
                    else (
                        Provenance.UNCERTAIN
                        if (i == 9 and lot == all_lots[0])
                        else Provenance.CONFIRMED
                    )
                )
                BatchLotUse.objects.get_or_create(
                    batch=b,
                    lot=lot,
                    defaults={
                        "qty_used": Decimal(str(rng.randint(1, 10))),
                        "provenance": prov,
                        "basis": "back-fill (late)" if i == 7 else "entered at prep",
                    },
                )
        # one batch with NO lots (missing transfer/use)
        PreparationBatch.objects.create(
            org=org,
            dish="Món mất liên kết",
            kitchen="Bếp trung tâm",
            started_at=now - timedelta(days=2),
            cook=users[Role.KITCHEN_STAFF],
            notes="missing transfer",
        )
        # --- meals 12+ (anchor: lunch S1/S2 share pork; night holdover reuses pork batch) ---
        meals = []
        lunch1 = Meal.objects.create(
            org=org, name="Cơm trưa ca ngày", date=(now - timedelta(days=1)).date()
        )
        MealBatch.objects.create(meal=lunch1, batch=b_pork)
        MealBatch.objects.create(meal=lunch1, batch=b_soup)
        meals.append(lunch1)
        night = Meal.objects.create(
            org=org, name="Cơm đêm holdover", date=(now - timedelta(days=1)).date()
        )
        MealBatch.objects.create(meal=night, batch=b_pork)  # holdover: one batch -> many sessions
        meals.append(night)
        all_batches = list(PreparationBatch.objects.filter(org=org))
        for i in range(12):
            m = Meal.objects.create(
                org=org,
                name=f"Suất {i:02d}",
                date=(now - timedelta(days=rng.randint(0, 6))).date(),
            )
            for b in rng.sample(all_batches, k=2):
                MealBatch.objects.get_or_create(meal=m, batch=b)
            meals.append(m)
        Meal.objects.create(
            org=org, name="Suất trống (no batches)", date=now.date()
        )  # unlinked-meal defect
        # --- sessions 20+ (anchor S1 day-line-1 headcount 1062) ---
        s1 = ServingSession.objects.create(
            org=org,
            location=loc1,
            date=(now - timedelta(days=1)).date(),
            slot="trưa",
            roster_ref="R-D1",
            headcount=1062,
            roster_count=1100,
            notes="S1 lunch",
        )
        SessionMeal.objects.create(session=s1, meal=lunch1)
        s2 = ServingSession.objects.create(
            org=org,
            location=loc2,
            date=(now - timedelta(days=1)).date(),
            slot="trưa",
            roster_ref="R-D2",
            headcount=1048,
            roster_count=1050,
            notes="S2 lunch",
        )
        SessionMeal.objects.create(session=s2, meal=lunch1)
        sn = ServingSession.objects.create(
            org=org,
            location=loc2,
            date=(now - timedelta(days=1)).date(),
            slot="đêm",
            roster_ref="",
            headcount=350,
            roster_count=0,
            notes="night holdover, headcount-only",
        )
        SessionMeal.objects.create(session=sn, meal=night)
        for i in range(20):
            loc = loc1 if i % 2 == 0 else loc2
            mm = rng.choice(meals)
            mismatch = i == 4
            extra = ServingSession.objects.create(
                org=org,
                location=loc,
                date=(now - timedelta(days=rng.randint(0, 6))).date(),
                slot=rng.choice(["sáng", "trưa", "tối", "đêm"]),
                roster_ref=f"R-{seed}-{i:02d}",
                headcount=1000 if not mismatch else 800,
                roster_count=1000,
                notes="",
            )
            extra.refresh_from_db()
            SessionMeal.objects.get_or_create(session=extra, meal=mm)
        # --- samples (one bound, one UNLINKED) ---
        RetainedSample.objects.create(
            org=org,
            meal=lunch1,
            batch=b_pork,
            session=s1,
            keeper=users[Role.KITCHEN_STAFF],
            storage_slot="T1-01",
            provenance=Provenance.CONFIRMED,
        )
        RetainedSample.objects.create(
            org=org,
            meal=lunch1,
            batch=None,
            session=None,
            keeper=users[Role.KITCHEN_STAFF],
            storage_slot="T1-99",
            provenance=Provenance.UNCERTAIN,
        )
        for i in range(5):
            m = rng.choice(meals)
            RetainedSample.objects.create(
                org=org,
                meal=m,
                storage_slot=f"T{i}",
                keeper=users[Role.KITCHEN_STAFF],
                provenance=Provenance.UNCERTAIN,
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"seeded org={org.pk} pork_lot={pork_lot.pk} s1={s1.pk} (seed {seed})"
            )
        )
