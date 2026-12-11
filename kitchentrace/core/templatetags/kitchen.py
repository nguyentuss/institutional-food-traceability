"""Bilingual provenance labels: Vietnamese-primary, code retained for tests/audit."""

from django import template

from kitchentrace.core.enums import Provenance

register = template.Library()


@register.filter
def prov(value):
    return f"{Provenance(value).label} · {value}"
