from __future__ import annotations

from datetime import datetime

from django.db.models import Count, F
from django.db.models.functions import TruncDate
from django.http import FileResponse, Http404
from django.shortcuts import redirect
from django.utils.dateparse import parse_date
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from .models import ClickEvent, CodeTemplate, ImportJob, ImportJobStatus, ShortLink
from .serializers import (
    CodeTemplateSerializer,
    ImportJobCreateSerializer,
    ImportJobSerializer,
    ShortLinkCreateSerializer,
    ShortLinkDailyStatSerializer,
    ShortLinkSerializer,
)
from .services import generate_code_from_template
from .tasks import process_import_job


class ShortLinkViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ShortLink.objects.all()
    serializer_class = ShortLinkSerializer

    @action(detail=True, methods=["get"], url_path="stats")
    def stats(self, request: Request, pk: str | None = None) -> Response:
        obj = self.get_object()

        date_from = parse_date(request.query_params.get("from") or "")
        date_to = parse_date(request.query_params.get("to") or "")

        qs = ClickEvent.objects.filter(short_link=obj)

        if date_from:
            qs = qs.filter(clicked_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(clicked_at__date__lte=date_to)

        daily = (
            qs.annotate(day=TruncDate("clicked_at"))
            .values("day")
            .annotate(clicks=Count("id"))
            .order_by("day")
        )

        data = [{"date": row["day"], "clicks": row["clicks"]} for row in daily]
        out = ShortLinkDailyStatSerializer(data, many=True)
        return Response(
            {
                "short_link_id": str(obj.id),
                "code": obj.code,
                "total_clicks_counter": obj.clicks,
                "daily": out.data,
            }
        )


class CodeTemplateViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CodeTemplate.objects.filter(active=True)
    serializer_class = CodeTemplateSerializer


@api_view(["POST"])
def create_short_link(request: Request) -> Response:
    ser = ShortLinkCreateSerializer(data=request.data)
    ser.is_valid(raise_exception=True)

    original_url: str = ser.validated_data["original_url"]
    custom_code: str | None = ser.validated_data.get("custom_code")
    template_id = ser.validated_data.get("template_id")
    template_data = ser.validated_data.get("template_data")

    if custom_code:
        obj = ShortLink(original_url=original_url, code=custom_code)
        obj.save()
    elif template_id:
        template = CodeTemplate.objects.get(id=template_id, active=True)
        code = generate_code_from_template(template, template_data)
        obj = ShortLink(original_url=original_url, code=code)
        obj.save()
    else:
        obj = ShortLink.create_with_generated_code(original_url=original_url)

    out = ShortLinkSerializer(obj, context={"request": request})
    return Response(out.data, status=status.HTTP_201_CREATED)


def _get_client_ip(request) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def redirect_by_code(request, code: str):
    try:
        obj = ShortLink.objects.get(code=code)
    except ShortLink.DoesNotExist as exc:
        raise Http404 from exc

    ShortLink.objects.filter(pk=obj.pk).update(clicks=F("clicks") + 1)

    ClickEvent.objects.create(
        short_link=obj,
        ip_address=_get_client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:2000],
        referer=(request.META.get("HTTP_REFERER") or "")[:2000],
    )

    return redirect(obj.original_url)


class ImportJobViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ImportJob.objects.all()
    serializer_class = ImportJobSerializer
    parser_classes = [MultiPartParser]

    @action(detail=False, methods=["post"], url_path="create")
    def create_job(self, request: Request) -> Response:
        ser = ImportJobCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        f = ser.validated_data["file"]
        job = ImportJob.objects.create(input_file=f, status=ImportJobStatus.QUEUED)

        async_result = process_import_job.delay(str(job.id))
        job.celery_task_id = async_result.id
        job.save(update_fields=["celery_task_id"])

        out = ImportJobSerializer(job, context={"request": request})
        return Response(out.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="result")
    def download_result(self, request: Request, pk: str | None = None) -> Response:
        job = self.get_object()
        if not job.result_file:
            return Response({"detail": "Result file not ready"}, status=status.HTTP_409_CONFLICT)

        return FileResponse(
            job.result_file.open("rb"),
            as_attachment=True,
            filename=job.result_file.name.split("/")[-1],
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    @action(detail=True, methods=["get"], url_path="bundle")
    def download_bundle(self, request: Request, pk: str | None = None) -> Response:
        job = self.get_object()
        if not job.zip_file:
            return Response({"detail": "ZIP bundle not ready"}, status=status.HTTP_409_CONFLICT)

        return FileResponse(
            job.zip_file.open("rb"),
            as_attachment=True,
            filename=job.zip_file.name.split("/")[-1],
            content_type="application/zip",
        )
