"""Template tags for the shared partials: chips, field controls, and the page header."""

from django import template
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from kitchentrace.core.enums import HoldState, Provenance

register = template.Library()


@register.filter
def prov(value):
    return f"{Provenance(value).label} · {value}"


@register.inclusion_tag("components/status_chip.html")
def status_chip(value, label=None, kind=""):
    """A chip with a text label.

    A provenance uses a fill, and a hold state uses an outline. `CONFIRMED` is in both
    sets, so a hold state must pass `kind="hold"`.
    """
    value = str(value)
    if kind != "hold" and value in Provenance.values:
        css, text = "st", label or prov(value)
    elif value in HoldState.values:
        css, text = "hd", label or HoldState(value).label
    else:
        css, text = "st", label or value
    return {"value": value, "kind": css, "label": text}


@register.simple_tag
def field_control(field):
    """Renders the control of a bound field with `aria-describedby` and `aria-invalid`."""
    described = []
    if field.help_text:
        described.append(f"{field.auto_id}_helptext")
    attrs = {}
    if field.errors:
        described.append(f"{field.auto_id}_error")
        attrs["aria-invalid"] = "true"
    if described:
        attrs["aria-describedby"] = " ".join(described)
    return field.as_widget(attrs=attrs)


@register.simple_block_tag(takes_context=True)
def page_header(context, content, eyebrow="", title=""):
    """The title block of a page. The body of the tag holds the action buttons."""
    # The body is markup that the template engine rendered, so it is safe.
    actions = mark_safe(content.strip())  # noqa: S308
    return render_to_string(
        "components/page_header.html",
        {"eyebrow": eyebrow, "title": title, "actions": actions},
        request=context.get("request"),
    )
