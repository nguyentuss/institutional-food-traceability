"""Bilingual provenance labels: Vietnamese-primary, code retained for tests/audit."""

from django import template

register = template.Library()
VI = {
    "CONFIRMED": "Đã xác minh",
    "PROBABLE": "Có thể",
    "UNCERTAIN": "Chưa chắc",
    "MISSING": "Thiếu",
    "CONFLICTING": "Mâu thuẫn",
    "OUTDATED": "Cũ",
}


@register.filter
def prov(value):
    return f"{VI.get(value, value)} · {value}"
