from __future__ import annotations

import uuid

from django.db import models


class ProductType(models.TextChoices):
    PRIMARY = "primary", "Primary"
    ADDON = "addon", "Addon"


class Product(models.Model):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    external_source = models.CharField(max_length=64, blank=True, default="praesens")
    external_id = models.CharField(max_length=128, blank=True, default="")  # if available
    url = models.URLField(max_length=2048, blank=True, default="")

    title = models.CharField(max_length=512)
    description = models.TextField(blank=True, default="")

    product_type = models.CharField(max_length=16, choices=ProductType.choices)

    base_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "title"]
        indexes = [
            models.Index(fields=["product_type", "active"]),
            models.Index(fields=["external_source", "external_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.product_type})"


class RuleAction(models.TextChoices):
    SHOW = "show", "Show"
    HIDE = "hide", "Hide"
    DISABLE = "disable", "Disable"
    SET_PRICE = "set_price", "Set price"
    APPLY_DISCOUNT_PERCENT = "discount_percent", "Discount %"


class AddonRule(models.Model):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    addon_product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="addon_rules",
        limit_choices_to={"product_type": ProductType.ADDON},
    )

    required_primary_products = models.ManyToManyField(
        Product,
        blank=True,
        related_name="rules_as_required_primary",
        limit_choices_to={"product_type": ProductType.PRIMARY},
    )

    require_all = models.BooleanField(default=False)

    action = models.CharField(max_length=32, choices=RuleAction.choices)

    price_value = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    discount_percent = models.PositiveSmallIntegerField(null=True, blank=True)

    priority = models.IntegerField(default=0)
    active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-priority", "created_at"]
        indexes = [
            models.Index(fields=["active", "priority"]),
            models.Index(fields=["addon_product"]),
        ]

    def __str__(self) -> str:
        return f"Rule({self.addon_product.title} {self.action} prio={self.priority})"


class Registration(models.Model):
    """
    User registration + selection snapshot.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    email = models.EmailField()
    full_name = models.CharField(max_length=256)
    phone = models.CharField(max_length=64, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["email"]),
        ]

    def __str__(self) -> str:
        return self.email


class RegistrationItem(models.Model):
    """
    Selected product for a registration (primary or addon).
    Stores calculated price at the moment of selection.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    registration = models.ForeignKey(
        Registration, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="registration_items")

    final_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_locked = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("registration", "product")]
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.registration.email}: {self.product.title}"
