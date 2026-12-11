import pytest
from django.template import engines

from kitchentrace.core.enums import Provenance


def _render(source, **context):
    return engines["django"].from_string(source).render(context)


def test_field_partial_links_errors():
    from django import forms

    class SampleForm(forms.Form):
        name = forms.CharField(label="Tên", help_text="Gợi ý")

    form = SampleForm(data={"name": ""})
    assert not form.is_valid()
    html = _render('{% include "components/field.html" with field=form.name %}', form=form)
    assert 'aria-invalid="true"' in html
    assert 'id="id_name_error"' in html
    assert "id_name_error" in html.split("aria-describedby=")[1].split(">")[0]
    assert "id_name_help" in html.split("aria-describedby=")[1].split(">")[0]


@pytest.mark.parametrize("value", [p.value for p in Provenance])
def test_chip_shows_label_text(value):
    html = _render("{% load kitchen %}{% status_chip value %}", value=value)
    assert str(Provenance(value).label) in html
    assert f"st-{value}" in html


def test_page_header_shows_actions_as_markup():
    html = _render(
        '{% page_header eyebrow="Mục" title="Tiêu đề" %}<a class="btn" href="/x/">Đi</a>'
        "{% endpage_header %}"
    )
    assert html.count("<h1>") == 1
    assert '<a class="btn" href="/x/">Đi</a>' in html
