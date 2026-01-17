from __future__ import annotations

import io
import zipfile
from datetime import datetime

import qrcode
import qrcode.image.svg
from celery import shared_task
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from .models import ImportJob, ImportJobStatus, ShortLink


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={"max_retries": 3},
)
def process_import_job(self, job_id: str) -> None:
    import cairosvg
    job = ImportJob.objects.get(id=job_id)

    job.status = ImportJobStatus.PROCESSING
    job.error_message = ""
    job.total_rows = 0
    job.processed_rows = 0
    job.success_rows = 0
    job.error_rows = 0
    job.progress_percent = 0
    job.finished_at = None
    job.result_file = None
    job.zip_file = None
    job.save(
        update_fields=[
            "status",
            "error_message",
            "total_rows",
            "processed_rows",
            "success_rows",
            "error_rows",
            "progress_percent",
            "finished_at",
            "result_file",
            "zip_file",
        ]
    )

    wb = load_workbook(job.input_file.path, read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(min_row=1, values_only=True)

    try:
        header = next(rows_iter)
    except StopIteration:
        job.status = ImportJobStatus.FAILED
        job.error_message = "Empty file"
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "error_message", "finished_at"])
        return

    header_map = {str(v).strip(): idx for idx, v in enumerate(header or []) if v is not None}
    if "original_url" not in header_map or "custom_code" not in header_map:
        job.status = ImportJobStatus.FAILED
        job.error_message = "Header must contain columns: original_url, custom_code"
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "error_message", "finished_at"])
        return

    out_wb = Workbook()
    out_ws = out_wb.active
    out_ws.title = "result"
    out_ws.append(
        [
            "original_url",
            "custom_code",
            "short_code",
            "short_url",
            "status",
            "error",
            "qr_svg_path",
            "qr_pdf_path",
        ]
    )

    base_short_url = settings.BASE_SHORT_URL.rstrip("/")

    total_data_rows = max(int(ws.max_row or 1) - 1, 0)
    job.total_rows = total_data_rows
    job.save(update_fields=["total_rows"])

    zip_buffer = io.BytesIO()
    zipf = zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED)

    def _update_progress() -> None:
        if job.total_rows > 0:
            pct = int((job.processed_rows / job.total_rows) * 100)
        else:
            pct = 100
        job.progress_percent = max(0, min(100, pct))
        job.save(update_fields=["processed_rows", "success_rows", "error_rows", "progress_percent"])

    def _make_qr_svg_bytes(data: str) -> bytes:
        factory = qrcode.image.svg.SvgPathImage
        img = qrcode.make(data, image_factory=factory)
        svg_io = io.BytesIO()
        img.save(svg_io)
        return svg_io.getvalue()

    for row in rows_iter:
        original_url = row[header_map["original_url"]] if len(row) > header_map["original_url"] else None
        custom_code = row[header_map["custom_code"]] if len(row) > header_map["custom_code"] else None

        original_url = (str(original_url).strip() if original_url is not None else "")
        custom_code = (str(custom_code).strip() if custom_code is not None else "")

        job.processed_rows += 1

        if not original_url:
            job.error_rows += 1
            out_ws.append([original_url, custom_code, "", "", "error", "original_url is empty", "", ""])
            if job.processed_rows % 50 == 0:
                _update_progress()
            continue

        try:
            with transaction.atomic():
                if custom_code:
                    obj = ShortLink(original_url=original_url, code=custom_code)
                    obj.save()
                else:
                    obj = ShortLink.create_with_generated_code(original_url=original_url)

            job.success_rows += 1
            short_url = f"{base_short_url}/r/{obj.code}/"

            # QR
            svg_name = f"qr{obj.code}.svg"
            pdf_name = f"qr{obj.code}.pdf"

            svg_bytes = _make_qr_svg_bytes(short_url)
            pdf_bytes_io = io.BytesIO()
            cairosvg.svg2pdf(bytestring=svg_bytes, write_to=pdf_bytes_io)
            pdf_bytes = pdf_bytes_io.getvalue()

            zipf.writestr(svg_name, svg_bytes)
            zipf.writestr(pdf_name, pdf_bytes)

            out_ws.append([original_url, custom_code, obj.code, short_url, "ok", "", svg_name, pdf_name])

        except IntegrityError as exc:
            job.error_rows += 1
            out_ws.append(
                [original_url, custom_code, "", "", "error", f"integrity error: {exc.__class__.__name__}", "", ""]
            )
        except Exception as exc:
            job.error_rows += 1
            out_ws.append([original_url, custom_code, "", "", "error", str(exc), "", ""])

        if job.processed_rows % 50 == 0:
            _update_progress()

    # Save result.xlsx into zip + also store separately
    xlsx_buffer = io.BytesIO()
    out_wb.save(xlsx_buffer)
    xlsx_bytes = xlsx_buffer.getvalue()
    zipf.writestr("result.xlsx", xlsx_bytes)

    zipf.close()
    zip_buffer.seek(0)

    # Store files on job (Django storage)
    xlsx_buffer.seek(0)
    zip_filename = f"import_bundle_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.zip"
    xlsx_filename = f"import_result_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"

    job.result_file.save(xlsx_filename, io.BytesIO(xlsx_bytes), save=False)
    job.zip_file.save(zip_filename, zip_buffer, save=False)

    _update_progress()
    job.status = ImportJobStatus.DONE
    job.progress_percent = 100
    job.finished_at = timezone.now()
    job.save(update_fields=["result_file", "zip_file", "status", "progress_percent", "finished_at"])
