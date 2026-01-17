from __future__ import annotations

import io
from unittest.mock import Mock, patch

import pytest
from openpyxl import Workbook
from rest_framework.test import APIClient

from shortener.models import ImportJob, ImportJobStatus


def _make_xlsx_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "sheet1"
    ws.append(["original_url", "custom_code"])
    ws.append(["https://example.com/1", "CODE1"])
    ws.append(["https://example.com/2", ""])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.mark.django_db
def test_create_import_job_queues_celery(api_client: APIClient, media_settings):
    xlsx_bytes = _make_xlsx_bytes()
    f = io.BytesIO(xlsx_bytes)
    f.name = "links.xlsx"

    mock_async = Mock()
    mock_async.id = "celery-task-id-1"

    with patch("shortener.views.process_import_job.delay", return_value=mock_async) as p:
        resp = api_client.post("/api/v1/import-jobs/create/", data={"file": f}, format="multipart")

    assert resp.status_code == 201
    assert resp.data["status"] == ImportJobStatus.QUEUED
    assert resp.data["celery_task_id"] == "celery-task-id-1"
    p.assert_called_once()

    job = ImportJob.objects.get(id=resp.data["id"])
    assert job.status == ImportJobStatus.QUEUED
    assert job.celery_task_id == "celery-task-id-1"
    assert bool(job.input_file.name)
