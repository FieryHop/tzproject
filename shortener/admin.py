from django.contrib import admin

from .models import ClickEvent, CodeSequence, CodeTemplate, ImportJob, ShortLink


@admin.register(ShortLink)
class ShortLinkAdmin(admin.ModelAdmin):
    list_display = ("code", "original_url", "clicks", "created_at")
    search_fields = ("code", "original_url")
    readonly_fields = ("id", "created_at", "clicks")


@admin.register(ClickEvent)
class ClickEventAdmin(admin.ModelAdmin):
    list_display = ("short_link", "clicked_at", "ip_address")
    search_fields = ("short_link__code", "ip_address", "user_agent", "referer")
    list_filter = ("clicked_at",)
    readonly_fields = ("id", "clicked_at", "short_link", "ip_address", "user_agent", "referer")


@admin.register(ImportJob)
class ImportJobAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "status",
        "progress_percent",
        "processed_rows",
        "total_rows",
        "success_rows",
        "error_rows",
        "created_at",
        "finished_at",
    )
    readonly_fields = (
        "id",
        "status",
        "celery_task_id",
        "total_rows",
        "processed_rows",
        "success_rows",
        "error_rows",
        "progress_percent",
        "error_message",
        "created_at",
        "finished_at",
    )


@admin.register(CodeTemplate)
class CodeTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "template_text", "active", "rand_len", "seq_start", "created_at")
    search_fields = ("name", "template_text")
    list_filter = ("active",)
    readonly_fields = ("id", "created_at")


@admin.register(CodeSequence)
class CodeSequenceAdmin(admin.ModelAdmin):
    list_display = ("template", "current")
    search_fields = ("template__name",)
    readonly_fields = ("id",)
