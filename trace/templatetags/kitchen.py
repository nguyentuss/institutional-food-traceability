"""Bilingual provenance labels: Vietnamese-primary, code retained for tests/audit."""

from django import template

register = template.Library()
VI = {
    "CONFIRMED": "\u0110\u00e3 x\u00e1c minh",
    "PROBABLE": "C\u00f3 th\u1ec3",
    "UNCERTAIN": "Ch\u01b0a ch\u1eafc",
    "MISSING": "Thi\u1ebfu",
    "CONFLICTING": "M\u00e2u thu\u1eabn",
    "OUTDATED": "C\u0169",
}


@register.filter
def prov(value):
    return f"{VI.get(value, value)} \u00b7 {value}"
