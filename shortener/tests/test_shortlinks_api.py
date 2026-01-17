from __future__ import annotations

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from shortener.models import ClickEvent, CodeTemplate, ShortLink


@pytest.mark.django_db
def test_create_short_link_custom_code(api_client: APIClient):
    resp = api_client.post(
        "/api/v1/short-links-create/",
        data={"original_url": "https://example.com/a", "custom_code": "MYCODE123"},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["code"] == "MYCODE123"
    assert resp.data["original_url"] == "https://example.com/a"

    obj = ShortLink.objects.get(code="MYCODE123")
    assert str(obj.id) == resp.data["id"]


@pytest.mark.django_db
def test_create_short_link_generated_code(api_client: APIClient):
    resp = api_client.post(
        "/api/v1/short-links-create/",
        data={"original_url": "https://example.com/b"},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["original_url"] == "https://example.com/b"
    assert isinstance(resp.data["code"], str)
    assert len(resp.data["code"]) >= 4

    obj = ShortLink.objects.get(id=resp.data["id"])
    assert obj.code == resp.data["code"]


@pytest.mark.django_db
def test_create_short_link_template(api_client: APIClient):
    tpl = CodeTemplate.objects.create(
        name="t1",
        template_text="SOCHI-$seq-$rand",
        rand_len=4,
        seq_start=1,
        active=True,
    )

    resp = api_client.post(
        "/api/v1/short-links-create/",
        data={"original_url": "https://example.com/c", "template_id": str(tpl.id)},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["original_url"] == "https://example.com/c"
    assert resp.data["code"].startswith("SOCHI-1-")
    assert len(resp.data["code"]) <= 32


@pytest.mark.django_db
def test_redirect_creates_click_event(client):
    obj = ShortLink.objects.create(original_url="https://example.com/r", code="R1")

    resp = client.get("/r/R1/")
    assert resp.status_code == 302
    assert resp["Location"] == "https://example.com/r"

    obj.refresh_from_db()
    assert obj.clicks == 1

    ev = ClickEvent.objects.filter(short_link=obj).first()
    assert ev is not None
    assert ev.short_link_id == obj.id
