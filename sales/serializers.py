from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from .models import AddonRule, Product, Registration, RegistrationItem
from .rules import AddonState


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = (
            "id",
            "title",
            "description",
            "product_type",
            "base_price",
            "active",
            "sort_order",
            "url",
        )
        read_only_fields = fields


class AddonPresentationSerializer(serializers.Serializer):
    product = ProductSerializer()
    visible = serializers.BooleanField()
    disabled = serializers.BooleanField()
    final_price = serializers.DecimalField(max_digits=12, decimal_places=2)
    applied_rule_id = serializers.CharField(allow_null=True)

    @staticmethod
    def from_state(product: Product, state: AddonState) -> dict:
        return {
            "product": ProductSerializer(product).data,
            "visible": state.visible,
            "disabled": state.disabled,
            "final_price": str(state.final_price),
            "applied_rule_id": state.applied_rule_id,
        }


class RegistrationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=256)
    phone = serializers.CharField(max_length=64, required=False, allow_blank=True)


class RegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Registration
        fields = ("id", "email", "full_name", "phone", "created_at")
        read_only_fields = fields


class RegistrationSelectSerializer(serializers.Serializer):
    primary_product_ids = serializers.ListField(
        child=serializers.UUIDField(), allow_empty=False
    )
    addon_product_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=True
    )


class RegistrationItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer()

    class Meta:
        model = RegistrationItem
        fields = ("id", "product", "final_price", "is_locked", "created_at")
        read_only_fields = fields

class RegistrationCreateWithProductSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=256)
    phone = serializers.CharField(max_length=64, required=False, allow_blank=True)
    product_id = serializers.UUIDField()