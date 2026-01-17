from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from django.test import override_settings
from rest_framework.test import APIClient


@pytest.fixture()
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture()
def temp_media_root():
    with TemporaryDirectory() as tmp:
        yield Path(tmp)


@pytest.fixture()
def media_settings(temp_media_root):
    with override_settings(MEDIA_ROOT=temp_media_root):
        yield


@pytest.fixture()
def celery_eager_settings():

    with override_settings(
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
    ):
        yield
