from __future__ import annotations

import secrets
import string
import uuid

from django.db import models


def _generate_code(length: int = 7) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


class ShortLink(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    original_url = models.URLField(max_length=2048)
    code = models.CharField(max_length=32, unique=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)

    # quick aggregate counter (kept)
    clicks = models.PositiveBigIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["code"]),
        ]

    def __str__(self) -> str:
        return f"{self.code} -> {self.original_url}"

    @classmethod
    def create_with_generated_code(cls, original_url: str, length: int = 7) -> "ShortLink":
        for _ in range(20):
            code = _generate_code(length=length)
            obj = cls(original_url=original_url, code=code)
            try:
                obj.save()
                return obj
            except Exception:
                continue
        raise RuntimeError("Failed to generate unique short code after many attempts")


class ClickEvent(models.Model):
    """
    Per-click event to build stats. IP/UA are optional (can be empty).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    short_link = models.ForeignKey(ShortLink, on_delete=models.CASCADE, related_name="click_events")

    clicked_at = models.DateTimeField(auto_now_add=True)

    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")
    referer = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-clicked_at"]
        indexes = [
            models.Index(fields=["short_link", "clicked_at"]),
        ]

    def __str__(self) -> str:
        return f"ClickEvent({self.short_link.code}) {self.clicked_at.isoformat()}"


def _import_upload_to(instance: "ImportJob", filename: str) -> str:
    return f"imports/{instance.id}/{filename}"


def _result_upload_to(instance: "ImportJob", filename: str) -> str:
    return f"imports/{instance.id}/result/{filename}"


def _zip_upload_to(instance: "ImportJob", filename: str) -> str:
    return f"imports/{instance.id}/bundle/{filename}"


class ImportJobStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    QUEUED = "queued", "Queued"
    PROCESSING = "processing", "Processing"
    DONE = "done", "Done"
    FAILED = "failed", "Failed"


class ImportJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    input_file = models.FileField(upload_to=_import_upload_to)

    result_file = models.FileField(upload_to=_result_upload_to, null=True, blank=True)
    zip_file = models.FileField(upload_to=_zip_upload_to, null=True, blank=True)

    status = models.CharField(
        max_length=16, choices=ImportJobStatus.choices, default=ImportJobStatus.PENDING
    )

    celery_task_id = models.CharField(max_length=255, blank=True, default="")

    total_rows = models.PositiveIntegerField(default=0)
    processed_rows = models.PositiveIntegerField(default=0)
    success_rows = models.PositiveIntegerField(default=0)
    error_rows = models.PositiveIntegerField(default=0)
    progress_percent = models.PositiveIntegerField(default=0)

    error_message = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"ImportJob({self.id}) status={self.status}"


class CodeTemplate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=128, unique=True)
    template_text = models.CharField(max_length=64)

    rand_len = models.PositiveSmallIntegerField(default=6)
    seq_start = models.PositiveIntegerField(default=1)

    active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class CodeSequence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    template = models.OneToOneField(CodeTemplate, on_delete=models.CASCADE, related_name="sequence")
    current = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["template__name"]

    def __str__(self) -> str:
        return f"{self.template.name}: {self.current}"
