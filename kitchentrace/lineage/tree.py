"""Nested lineage trees for the visual Explorer. Additive over engine.py; same gap-node discipline."""

from kitchentrace.core.enums import DeliveryState, Provenance

COL_W = 200
ROW_H = 64
TOP = 30
LEFT = 24


def _node(key, ntype, label, sub, prov, basis, detail=None):
    return {
        "key": key,
        "type": ntype,
        "label": label,
        "sub": sub or "",
        "provenance": prov,
        "basis": basis or "",
        "detail": detail or {},
        "children": [],
        "x": 0,
        "y": 0,
        "depth": 0,
    }


def _lot_code(lot):
    return lot.external_code or lot.proxy_code or f"LOT-{lot.pk}"


def forward_tree(lot_id):
    """lot -> batches -> meals -> sessions -> groups, nested with explicit gaps."""
    from kitchentrace.operations.models import Lot

    lot = Lot.objects.select_related("product", "supplier").get(pk=lot_id)
    code = _lot_code(lot)
    lprov = Provenance.MISSING if not lot.external_code else Provenance.CONFIRMED
    dl = lot.delivery_lines.select_related("delivery").first()
    root = _node(
        f"lot:{lot.pk}",
        "lot",
        code,
        str(lot.product),
        lprov,
        "proxy nội bộ" if lprov == Provenance.MISSING else f"mã NCC {lot.external_code}",
        {
            "Sản phẩm": str(lot.product),
            "Nhà cung cấp": str(lot.supplier) if lot.supplier else "chưa rõ",
            "Hóa đơn": dl.delivery.invoice_ref if dl else "—",
        },
    )
    uses = list(lot.batch_uses.select_related("batch").all())
    if not uses:
        root["children"].append(
            _node(
                f"gap:lot{lot.pk}",
                "gap",
                "Chưa vào mẻ nào",
                "",
                Provenance.MISSING,
                "lô chưa được dùng",
                {"Gợi ý": "kiểm tra phiếu tiếp nhận"},
            )
        )
    for use in uses:
        b = use.batch
        bn = _node(
            f"batch:{b.pk}",
            "batch",
            b.dish,
            b.started_at.strftime("%d/%m %H:%M"),
            use.provenance,
            use.basis or "dùng lô",
            {
                "Bếp": b.kitchen,
                "Bắt đầu": b.started_at.strftime("%d/%m/%Y %H:%M"),
                "Ghi trễ": "có" if b.entered_late else "không",
            },
        )
        mbs = list(b.meal_batches.select_related("meal").all())
        if not mbs:
            bn["children"].append(
                _node(
                    f"gap:batch{b.pk}",
                    "gap",
                    "Mẻ chưa gắn món",
                    "",
                    Provenance.MISSING,
                    "thiếu liên kết mẻ→món",
                    {"Gợi ý": "gắn mẻ vào món ăn"},
                )
            )
        for mb in mbs:
            m = mb.meal
            mprov = Provenance.PROBABLE if b.entered_late else Provenance.CONFIRMED
            mn = _node(
                f"meal:{m.pk}",
                "meal",
                m.name,
                str(m.date),
                mprov,
                "ghi bù (trễ)" if b.entered_late else "gắn mẻ tại lúc nấu",
                {"Ngày": str(m.date)},
            )
            sms = list(m.session_meals.select_related("session", "session__location").all())
            if not sms:
                mn["children"].append(
                    _node(
                        f"gap:meal{m.pk}",
                        "gap",
                        "Món chưa phục vụ",
                        "",
                        Provenance.MISSING,
                        "chưa gắn buổi ăn",
                        {"Gợi ý": "tạo buổi ăn"},
                    )
                )
            for sm in sms:
                s = sm.session
                sprov = Provenance.UNCERTAIN if s.headcount_mismatch else Provenance.CONFIRMED
                sn = _node(
                    f"session:{s.pk}",
                    "session",
                    f"{s.location.name} · {s.slot}",
                    f"{s.date} · {s.headcount} suất",
                    sprov,
                    "lệch danh sách" if s.headcount_mismatch else "phục vụ",
                    {
                        "Điểm": s.location.name,
                        "Ngày": str(s.date),
                        "Ca": s.slot,
                        "Suất": str(s.headcount),
                        "Danh sách": s.roster_ref or "—",
                    },
                )
                gn = _node(
                    f"group:{s.pk}",
                    "group",
                    s.roster_ref or f"{s.headcount} người",
                    "nhóm ăn",
                    Provenance.MISSING if not s.roster_ref else sprov,
                    "chỉ đếm đầu người" if not s.roster_ref else "danh sách điểm danh",
                    {"Quy mô": str(s.headcount)},
                )
                sn["children"].append(gn)
                mn["children"].append(sn)
            bn["children"].append(mn)
        root["children"].append(bn)
    return _layout(root)


def backward_tree(session_id=None, meal_id=None):
    """session/meal -> batches -> lots -> deliveries -> suppliers, nested with gaps."""
    from kitchentrace.operations.models import Meal, ServingSession

    if session_id is not None:
        s = (
            ServingSession.objects.select_related("location")
            .prefetch_related("meals")
            .get(pk=session_id)
        )
        meals = list(s.meals.all())
        root = _node(
            f"session:{s.pk}",
            "session",
            f"{s.location.name} · {s.slot}",
            f"{s.date} · {s.headcount} suất",
            Provenance.UNCERTAIN if s.headcount_mismatch else Provenance.CONFIRMED,
            "buổi mục tiêu",
            {"Điểm": s.location.name, "Ngày": str(s.date), "Danh sách": s.roster_ref or "—"},
        )
    elif meal_id is not None:
        m0 = Meal.objects.get(pk=meal_id)
        meals = [m0]
        root = _node(
            f"meal:{m0.pk}", "meal", m0.name, str(m0.date), Provenance.CONFIRMED, "món mục tiêu", {}
        )
    else:
        raise ValueError("session_id or meal_id required")
    if not meals:
        root["children"].append(
            _node(
                "gap:nomeal",
                "gap",
                "Buổi chưa gắn món",
                "",
                Provenance.MISSING,
                "session has no meals",
                {"Gợi ý": "gắn món vào buổi"},
            )
        )
    for m in meals:
        mn = _node(
            f"meal:{m.pk}",
            "meal",
            m.name,
            str(m.date),
            Provenance.CONFIRMED,
            "trong buổi" if session_id else "mục tiêu",
            {},
        )
        if session_id is None:
            root = mn
        else:
            root["children"].append(mn)
        batches = list(m.batches.all())
        if not batches:
            mn["children"].append(
                _node(
                    f"gap:meal{m.pk}",
                    "gap",
                    "Món chưa rõ mẻ nấu",
                    "",
                    Provenance.MISSING,
                    "thiếu liên kết món→mẻ",
                    {"Gợi ý": "ghi bù mẻ (PROBABLE)"},
                )
            )
        for b in batches:
            bu = b.lot_uses.all()[0] if b.lot_uses.exists() else None
            bn = _node(
                f"batch:{b.pk}",
                "batch",
                b.dish,
                b.started_at.strftime("%d/%m %H:%M"),
                bu.provenance if bu else Provenance.MISSING,
                (bu.basis if bu else "") or "dùng lô",
                {"Bếp": b.kitchen},
            )
            uses = list(b.lot_uses.select_related("lot", "lot__supplier", "lot__product").all())
            if not uses:
                bn["children"].append(
                    _node(
                        f"gap:batch{b.pk}",
                        "gap",
                        "Mẻ mất dấu nguyên liệu",
                        "",
                        Provenance.MISSING,
                        "không rõ lô đã dùng",
                        {},
                    )
                )
            for u in uses:
                lot = u.lot
                code = _lot_code(lot)
                lprov = (
                    u.provenance
                    if u.provenance != Provenance.CONFIRMED
                    else (Provenance.MISSING if not lot.external_code else Provenance.CONFIRMED)
                )
                ln = _node(
                    f"lot:{lot.pk}",
                    "lot",
                    code,
                    str(lot.product),
                    lprov,
                    u.basis or "dùng lô",
                    {"Sản phẩm": str(lot.product)},
                )
                dl = lot.delivery_lines.select_related("delivery", "delivery__supplier").first()
                if dl is None:
                    ln["children"].append(
                        _node(
                            f"gap:lot{lot.pk}",
                            "gap",
                            "Lô không rõ phiếu giao",
                            "",
                            Provenance.MISSING,
                            "no delivery line",
                            {},
                        )
                    )
                else:
                    d = dl.delivery
                    cprov = (
                        Provenance.CONFLICTING
                        if dl.resolution == "UNRESOLVED"
                        or d.state == DeliveryState.DUPLICATE_FLAGGED
                        else Provenance.CONFIRMED
                    )
                    dn = _node(
                        f"delivery:{d.pk}",
                        "delivery",
                        d.invoice_ref or f"Phiếu {d.pk}",
                        d.received_at.strftime("%d/%m %H:%M"),
                        cprov,
                        "phiếu tiếp nhận",
                        {"NCC": d.supplier.canonical_name},
                    )
                    dn["children"].append(
                        _node(
                            f"supplier:{d.supplier.pk}",
                            "supplier",
                            d.supplier.canonical_name,
                            "nguồn",
                            Provenance.CONFIRMED,
                            "đầu mối",
                            {},
                        )
                    )
                    ln["children"].append(dn)
                bn["children"].append(ln)
            mn["children"].append(bn)
    return _layout(root)


def _layout(root):
    """Depth columns; leaves stacked; parents centered. Returns {nodes, edges, width, height}."""
    nodes, edges = [], []
    y = [TOP]

    def walk(n, depth):
        n["depth"] = depth
        n["x"] = LEFT + depth * COL_W
        if not n["children"]:
            n["y"] = y[0]
            y[0] += ROW_H
        else:
            for ch in n["children"]:
                walk(ch, depth + 1)
            n["y"] = sum(ch["y"] for ch in n["children"]) / len(n["children"])
        nodes.append(n)
        for ch in n["children"]:
            x1, y1, x2 = n["x"] + 168, n["y"], ch["x"] - 10
            edges.append(
                {
                    "fx": n["x"],
                    "fy": n["y"],
                    "tx": ch["x"],
                    "ty": ch["y"],
                    "prov": ch["provenance"],
                    "fkey": n["key"],
                    "tkey": ch["key"],
                    "mx": (x1 + x2) / 2,
                    "my": (y1 + ch["y"]) / 2,
                }
            )

    walk(root, 0)
    maxdepth = max(n["depth"] for n in nodes)
    return {
        "nodes": nodes,
        "edges": edges,
        "width": LEFT * 2 + maxdepth * COL_W + 190,
        "height": max(y[0], TOP * 2) + 10,
        "root": root["key"],
    }
