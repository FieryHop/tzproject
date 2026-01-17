from django.contrib import admin

from .models import AddonRule, Product, Registration, RegistrationItem


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("title", "product_type", "base_price", "active", "sort_order")
    list_filter = ("product_type", "active")
    search_fields = ("title", "external_id", "url")
    readonly_fields = ("id", "created_at")


@admin.register(AddonRule)
class AddonRuleAdmin(admin.ModelAdmin):
    list_display = ("addon_product", "action", "priority", "require_all", "active", "created_at")
    list_filter = ("action", "active", "require_all")
    search_fields = ("addon_product__title",)
    filter_horizontal = ("required_primary_products",)
    readonly_fields = ("id", "created_at")


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ("email", "full_name", "phone", "created_at")
    search_fields = ("email", "full_name", "phone")
    readonly_fields = ("id", "created_at")


@admin.register(RegistrationItem)
class RegistrationItemAdmin(admin.ModelAdmin):
    list_display = ("registration", "product", "final_price", "is_locked", "created_at")
    search_fields = ("registration__email", "product__title")
    readonly_fields = ("id", "created_at")
