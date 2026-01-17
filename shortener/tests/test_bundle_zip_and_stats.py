from __future__ import annotations

import io
import zipfile

import pytest
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from shortener.models import ShortLink


def _make_xlsx_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "sheet1"
    ws.append(["original_url", "custom_code"])
    ws.append(["https://example.com/1", "ZIP1"])
    ws.append(["https://example.com/2", "ZIP2"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.mark.django_db
def test_import_job_creates_zip_bundle(api_client: APIClient, media_settings, celery_eager_settings):
    xlsx_bytes = _make_xlsx_bytes()
    f = io.BytesIO(xlsx_bytes)
    f.name = "links.xlsx"

    resp = api_client.post("/api/v1/import-jobs/create/", data={"file": f}, format="multipart")
    assert resp.status_code == 201

    job_id = resp.data["id"]

    resp2 = api_client.get(f"/api/v1/import-jobs/{job_id}/")
    assert resp2.status_code == 200
    assert resp2.data["status"] == "done"
    assert resp2.data["zip_file_url"] is not None

    bundle = api_client.get(f"/api/v1/import-jobs/{job_id}/bundle/")
    assert bundle.status_code == 200
    assert bundle["Content-Type"] == "application/zip"

    zip_bytes = b"".join(bundle.streaming_content)
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = zf.namelist()
        assert "result.xlsx" in names
        assert "qr/ZIP1.svg" in names
        assert "qr/ZIP1.pdf" in names
        assert "qr/ZIP2.svg" in names
        assert "qr/ZIP2.pdf" in names

        result_xlsx = zf.read("result.xlsx")
        wb = load_workbook(io.BytesIO(result_xlsx), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        assert rows[0][:4] == ("original_url", "custom_code", "short_code", "short_url")
        # at least 2 data rows should exist
        assert any(r[2] == "ZIP1" for r in rows[1:])
        assert any(r[2] == "ZIP2" for r in rows[1:])


@pytest.mark.django_db
def test_short_link_stats(api_client: APIClient, client):
    obj = ShortLink.objects.create(original_url="https://example.com/s", code="STAT1")

    # 3 clicks
    assert client.get("/r/STAT1/").status_code == 302
    assert client.get("/r/STAT1/").status_code == 302
    assert client.get("/r/STAT1/").status_code == 302

    resp = api_client.get(f"/api/v1/short-links/{obj.id}/stats/")
    assert resp.status_code == 200
    assert resp.data["code"] == "STAT1"
    assert resp.data["total_clicks_counter"] == 3

    daily = resp.data["daily"]
    assert isinstance(daily, list)
    assert len(daily) >= 1
    assert daily[-1]["clicks"] >= 3
