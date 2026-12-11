"""Deterministic dirty seed: 1 org, 5 suppliers, 20+ deliveries, 30+ batches, 12+ meals, 20+ sessions."""

import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Membership, Organization
from operations.models import (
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

    def add_arguments(self, parser):
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, **opts):
        seed = opts["seed"]
        rng = random.Random(seed)
        now = timezone.now()
        org, _ = Organization.objects.get_or_create(name="An Ph\u00e1t Catering")
        # users per role
        roles = [
            "KITCHEN_STAFF",
            "STOREKEEPER",
            "SITE_MANAGER",
            "FOOD_SERVICE_MANAGER",
            "INCIDENT_MANAGER",
            "AUTHORITY_READONLY",
            "ORG_ADMIN",
        ]
        users = {}
        for r in roles:
            u, _ = User.objects.get_or_create(username=f"demo_{r.lower()}")
            u.set_password("DemoPass123!")
            u.save()
            Membership.objects.get_or_create(user=u, org=org, defaults={"role": r})
            users[r] = u
        # 5 suppliers + aliases (verbatim preserved)
        sup_names = [
            "NCC H\u00f2a Ph\u00e1t",
            "Rau Xanh \u0110\u00e0 L\u1ea1t",
            "G\u1ea1o Th\u01a1m ST25",
            "Th\u1ef1c ph\u1ea9m Kh\u00f4 S\u00e0i G\u00f2n",
            "Gia v\u1ecb Ch\u1ee3 L\u1edbn",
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
            org=org, alias="C\u00f4ng ty H\u00f2a Ph\u00e1t", defaults={"supplier": suppliers[0]}
        )
        products = {}
        for pname in [
            "Th\u1ecbt heo",
            "Rau c\u1ea3i",
            "G\u1ea1o",
            "Tr\u1ee9ng g\u00e0",
            "\u0110\u1eadu h\u0169",
            "C\u00e1",
        ]:
            p, _ = Product.objects.get_or_create(
                org=org, name=pname, defaults={"unit_options": ["kg"]}
            )
            products[pname] = p
        loc1, _ = ServingLocation.objects.get_or_create(org=org, name="Line 1 (ng\u00e0y)")
        loc2, _ = ServingLocation.objects.get_or_create(org=org, name="Line 2 (\u0111\u00eam)")
        pork_sup, greens_sup = suppliers[0], suppliers[1]
        pork_product, greens_product = products["Th\u1ecbt heo"], products["Rau c\u1ea3i"]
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
            receiver=users["KITCHEN_STAFF"],
            invoice_ref="HD-0610-HP",
        )
        DeliveryLine.objects.create(
            delivery=d0, product=pork_product, qty=Decimal("40"), unit="kg", lot=pork_lot
        )
        d1 = Delivery.objects.create(
            org=org,
            supplier=greens_sup,
            received_at=now - timedelta(days=1, hours=2),
            receiver=users["KITCHEN_STAFF"],
            invoice_ref="HD-0610-X",
        )
        DeliveryLine.objects.create(
            delivery=d1, product=greens_product, qty=Decimal("30"), unit="kg", lot=greens_lot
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
                receiver=users["STOREKEEPER"],
                invoice_ref=f"HD-{seed}-{i:04d}",
            )
            line = DeliveryLine.objects.create(
                delivery=d, product=p, qty=Decimal(str(rng.randint(5, 60))), unit="kg", lot=lot
            )
            if i == 3:
                # quantity conflict invoice<->logbook (CONFLICTING)
                line.resolution = "UNRESOLVED"
                line.save(update_fields=["resolution"])
            if i == 5:
                line.rejected = True
                line.reject_reason = "H\u00f4i, nhi\u1ec7t \u0111\u1ed9 cao"
                line.save(update_fields=["rejected", "reject_reason"])
        # duplicate delivery (same supplier+date+lines -> flagged)
        ddup = Delivery.objects.create(
            org=org,
            supplier=pork_sup,
            received_at=d0.received_at,
            receiver=users["KITCHEN_STAFF"],
            invoice_ref="HD-0610-HP-DUP",
            state="DUPLICATE_FLAGGED",
            duplicate_of=d0,
            resolution="UNRESOLVED",
        )
        DeliveryLine.objects.create(
            delivery=ddup, product=pork_product, qty=Decimal("40"), unit="kg", lot=pork_lot
        )
        # --- batches: 30+ (anchor two first) ---
        b_pork = PreparationBatch.objects.create(
            org=org,
            dish="B-0610-THIT (th\u1ecbt kho)",
            kitchen="B\u1ebfp trung t\u00e2m",
            started_at=now - timedelta(days=1, hours=1),
            cook=users["KITCHEN_STAFF"],
        )
        BatchLotUse.objects.create(
            batch=b_pork,
            lot=pork_lot,
            qty_used=Decimal("25"),
            provenance="CONFIRMED",
            basis="entered at prep",
        )
        b_soup = PreparationBatch.objects.create(
            org=org,
            dish="B-0610-CANH (canh c\u1ea3i)",
            kitchen="B\u1ebfp trung t\u00e2m",
            started_at=now - timedelta(days=1),
            cook=users["KITCHEN_STAFF"],
        )
        BatchLotUse.objects.create(
            batch=b_soup,
            lot=greens_lot,
            qty_used=Decimal("20"),
            provenance="CONFIRMED",
            basis="entered at prep",
        )
        all_lots = list(Lot.objects.filter(org=org))
        for i in range(30):
            b = PreparationBatch.objects.create(
                org=org,
                dish=f"M\u00f3n {i:02d}",
                kitchen="B\u1ebfp trung t\u00e2m",
                started_at=now - timedelta(days=rng.randint(0, 6), hours=rng.randint(0, 12)),
                cook=users["KITCHEN_STAFF"],
                entered_late=(i == 7),
            )
            for lot in rng.sample(all_lots, k=rng.randint(1, 3)):
                prov = (
                    "PROBABLE"
                    if (i == 7)
                    else ("UNCERTAIN" if (i == 9 and lot == all_lots[0]) else "CONFIRMED")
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
            dish="M\u00f3n m\u1ea5t li\u00ean k\u1ebft",
            kitchen="B\u1ebfp trung t\u00e2m",
            started_at=now - timedelta(days=2),
            cook=users["KITCHEN_STAFF"],
            notes="missing transfer",
        )
        # --- meals 12+ (anchor: lunch S1/S2 share pork; night holdover reuses pork batch) ---
        meals = []
        lunch1 = Meal.objects.create(
            org=org, name="C\u01a1m tr\u01b0a ca ng\u00e0y", date=(now - timedelta(days=1)).date()
        )
        MealBatch.objects.create(meal=lunch1, batch=b_pork)
        MealBatch.objects.create(meal=lunch1, batch=b_soup)
        meals.append(lunch1)
        night = Meal.objects.create(
            org=org, name="C\u01a1m \u0111\u00eam holdover", date=(now - timedelta(days=1)).date()
        )
        MealBatch.objects.create(meal=night, batch=b_pork)  # holdover: one batch -> many sessions
        meals.append(night)
        all_batches = list(PreparationBatch.objects.filter(org=org))
        for i in range(12):
            m = Meal.objects.create(
                org=org,
                name=f"Su\u1ea5t {i:02d}",
                date=(now - timedelta(days=rng.randint(0, 6))).date(),
            )
            for b in rng.sample(all_batches, k=2):
                MealBatch.objects.get_or_create(meal=m, batch=b)
            meals.append(m)
        Meal.objects.create(
            org=org, name="Su\u1ea5t tr\u1ed1ng (no batches)", date=now.date()
        )  # unlinked-meal defect
        # --- sessions 20+ (anchor S1 day-line-1 headcount 1062) ---
        s1 = ServingSession.objects.create(
            org=org,
            location=loc1,
            date=(now - timedelta(days=1)).date(),
            slot="tr\u01b0a",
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
            slot="tr\u01b0a",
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
            slot="\u0111\u00eam",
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
            s = ServingSession.objects.create(
                org=org,
                location=loc,
                date=(now - timedelta(days=rng.randint(0, 6))).date(),
                slot=rng.choice(["s\u00e1ng", "tr\u01b0a", "t\u1ed1i", "\u0111\u00eam"]),
                roster_ref=f"R-{seed}-{i:02d}",
                headcount=1000 if not mismatch else 800,
                roster_count=1000,
                notes="",
            )
            s.refresh_from_db()
            SessionMeal.objects.get_or_create(session=s, meal=mm)
        # --- samples (one bound, one UNLINKED) ---
        RetainedSample.objects.create(
            org=org,
            meal=lunch1,
            batch=b_pork,
            session=s1,
            keeper=users["KITCHEN_STAFF"],
            storage_slot="T1-01",
            verification_state="CONFIRMED",
        )
        RetainedSample.objects.create(
            org=org,
            meal=lunch1,
            batch=None,
            session=None,
            keeper=users["KITCHEN_STAFF"],
            storage_slot="T1-99",
            verification_state="UNCERTAIN",
        )
        for i in range(5):
            m = rng.choice(meals)
            RetainedSample.objects.create(
                org=org,
                meal=m,
                storage_slot=f"T{i}",
                keeper=users["KITCHEN_STAFF"],
                verification_state="UNCERTAIN",
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"seeded org={org.pk} pork_lot={pork_lot.pk} s1={s1.pk} (seed {seed})"
            )
        )
