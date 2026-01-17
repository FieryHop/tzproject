from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

from .models import AddonRule, Product, ProductType, RuleAction


@dataclass(frozen=True)
class AddonState:
    visible: bool
    disabled: bool
    final_price: Decimal
    applied_rule_id: str | None


def _matches(rule: AddonRule, selected_primary_ids: set[str]) -> bool:
    required_ids = {str(pid) for pid in rule.required_primary_products.values_list("id", flat=True)}
    if not required_ids:
        return True
    if rule.require_all:
        return required_ids.issubset(selected_primary_ids)
    return bool(required_ids.intersection(selected_primary_ids))


def evaluate_addons(
    *,
    selected_primary: Iterable[Product],
    addon_products: Iterable[Product],
) -> dict[str, AddonState]:
    selected_primary_ids = {str(p.id) for p in selected_primary}
    addon_list = list(addon_products)

    states: dict[str, AddonState] = {}

    for addon in addon_list:
        visible = True
        disabled = False
        final_price = Decimal(addon.base_price)
        applied_rule_id: str | None = None

        rules = list(
            AddonRule.objects.filter(addon_product=addon, active=True)
            .prefetch_related("required_primary_products")
            .order_by("-priority", "created_at")
        )

        for rule in rules:
            if not _matches(rule, selected_primary_ids):
                continue

            applied_rule_id = str(rule.id)

            if rule.action == RuleAction.SHOW:
                visible = True
            elif rule.action == RuleAction.HIDE:
                visible = False
            elif rule.action == RuleAction.DISABLE:
                disabled = True
            elif rule.action == RuleAction.SET_PRICE:
                if rule.price_value is not None:
                    final_price = Decimal(rule.price_value)
            elif rule.action == RuleAction.APPLY_DISCOUNT_PERCENT:
                if rule.discount_percent is not None:
                    pct = Decimal(rule.discount_percent) / Decimal(100)
                    final_price = (final_price * (Decimal(1) - pct)).quantize(Decimal("0.01"))

            break

        states[str(addon.id)] = AddonState(
            visible=visible,
            disabled=disabled,
            final_price=final_price,
            applied_rule_id=applied_rule_id,
        )

    return states
