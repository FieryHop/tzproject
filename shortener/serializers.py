from __future__ import annotations

from rest_framework import serializers

from .models import CodeTemplate, ImportJob, ShortLink


class ShortLinkCreateSerializer(serializers.Serializer):
    original_url = serializers.URLField(max_length=2048)
    custom_code = serializers.CharField(max_length=32, required=False, allow_blank=False)
    template_id = serializers.UUIDField(required=False)
    template_data = serializers.DictField(required=False)

    def validate(self, attrs):
        custom_code = attrs.get("custom_code")
        template_id = attrs.get("template_id")

        if custom_code and template_id:
            raise serializers.ValidationError("Use either custom_code or template_id, not both")

        return attrs


class ShortLinkSerializer(serializers.ModelSerializer):
    short_url = serializers.SerializerMethodField()

    class Meta:
        model = ShortLink
        fields = ("id", "original_url", "code", "short_url", "clicks", "created_at")
        read_only_fields = ("id", "code", "short_url", "clicks", "created_at")

    def get_short_url(self, obj: ShortLink) -> str:
        from django.conf import settings

        base = settings.BASE_SHORT_URL.rstrip("/")
        return f"{base}/r/{obj.code}/"


class ImportJobCreateSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, value):
        name = (value.name or "").lower()
        if not name.endswith(".xlsx"):
            raise serializers.ValidationError("Only .xlsx files are supported")
        return value


class ImportJobSerializer(serializers.ModelSerializer):
    input_file_url = serializers.SerializerMethodField()
    result_file_url = serializers.SerializerMethodField()
    zip_file_url = serializers.SerializerMethodField()

    class Meta:
        model = ImportJob
        fields = (
            "id",
            "status",
            "celery_task_id",
            "total_rows",
            "processed_rows",
            "success_rows",
            "error_rows",
            "progress_percent",
            "error_message",
            "input_file_url",
            "result_file_url",
            "zip_file_url",
            "created_at",
            "finished_at",
        )
        read_only_fields = fields

    def _abs(self, request, url: str) -> str:
        if request:
            return request.build_absolute_uri(url)
        return url

    def get_input_file_url(self, obj: ImportJob) -> str | None:
        if not obj.input_file:
            return None
        return self._abs(self.context.get("request"), obj.input_file.url)

    def get_result_file_url(self, obj: ImportJob) -> str | None:
        if not obj.result_file:
            return None
        return self._abs(self.context.get("request"), obj.result_file.url)

    def get_zip_file_url(self, obj: ImportJob) -> str | None:
        if not obj.zip_file:
            return None
        return self._abs(self.context.get("request"), obj.zip_file.url)


class CodeTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CodeTemplate
        fields = ("id", "name", "template_text", "rand_len", "seq_start", "active", "created_at")
        read_only_fields = fields


class ShortLinkDailyStatSerializer(serializers.Serializer):
    date = serializers.DateField()
    clicks = serializers.IntegerField(min_value=0)
