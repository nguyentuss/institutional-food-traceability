"""Builds the POST data of the delivery form: two fields and one formset with the prefix `lines`."""


def delivery_data(supplier, rows=(), *, invoice_ref="", total=5):
    """Rows beyond `rows` up to `total` are empty, as a browser sends them (unit `kg` only)."""
    data = {
        "supplier": supplier.pk,
        "invoice_ref": invoice_ref,
        "lines-TOTAL_FORMS": max(total, len(rows)),
        "lines-INITIAL_FORMS": 0,
        "lines-MIN_NUM_FORMS": 0,
        "lines-MAX_NUM_FORMS": 50,
    }
    for index in range(data["lines-TOTAL_FORMS"]):
        row = {"unit": "kg", **(rows[index] if index < len(rows) else {})}
        for name, value in row.items():
            data[f"lines-{index}-{name}"] = value
    return data
