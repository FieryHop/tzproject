from __future__ import annotations
from rest_framework.views import APIView

from decimal import Decimal

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from .models import Product, ProductType, Registration, RegistrationItem
from .rules import evaluate_addons
from .serializers import (
    AddonPresentationSerializer,
    ProductSerializer,
    RegistrationCreateSerializer,
    RegistrationItemSerializer,
    RegistrationSelectSerializer,
    RegistrationSerializer,
    RegistrationCreateWithProductSerializer,
)


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Product.objects.filter(active=True)
    serializer_class = ProductSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        ptype = self.request.query_params.get("type")
        if ptype in (ProductType.PRIMARY, ProductType.ADDON):
            qs = qs.filter(product_type=ptype)
        return qs


class RegistrationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Registration.objects.all()
    serializer_class = RegistrationSerializer

    @action(detail=False, methods=["post"], url_path="create")
    def create_registration(self, request: Request) -> Response:
        ser = RegistrationCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = Registration.objects.create(**ser.validated_data)
        return Response(RegistrationSerializer(obj).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="options")
    def options(self, request: Request, pk: str | None = None) -> Response:

        reg = self.get_object()
        ser = RegistrationSelectSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        primary_ids = [str(x) for x in ser.validated_data["primary_product_ids"]]
        primary = list(Product.objects.filter(id__in=primary_ids, product_type=ProductType.PRIMARY, active=True))

        addons = list(Product.objects.filter(product_type=ProductType.ADDON, active=True))
        states = evaluate_addons(selected_primary=primary, addon_products=addons)

        payload = []
        for a in addons:
            payload.append(AddonPresentationSerializer.from_state(a, states[str(a.id)]))

        return Response(
            {
                "registration_id": str(reg.id),
                "selected_primary_product_ids": primary_ids,
                "addons": payload,
            }
        )

    @action(detail=True, methods=["post"], url_path="select")
    def select(self, request: Request, pk: str | None = None) -> Response:
        reg = self.get_object()
        ser = RegistrationSelectSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        primary_ids = [str(x) for x in ser.validated_data["primary_product_ids"]]
        addon_ids = [str(x) for x in ser.validated_data.get("addon_product_ids", [])]

        primary = list(Product.objects.filter(id__in=primary_ids, product_type=ProductType.PRIMARY, active=True))
        addons = list(Product.objects.filter(product_type=ProductType.ADDON, active=True))
        states = evaluate_addons(selected_primary=primary, addon_products=addons)

        addon_by_id = {str(a.id): a for a in addons}

        with transaction.atomic():
            RegistrationItem.objects.filter(registration=reg).delete()

            for p in primary:
                RegistrationItem.objects.create(
                    registration=reg,
                    product=p,
                    final_price=Decimal(p.base_price),
                    is_locked=False,
                )

            # save addons
            for addon_id in addon_ids:
                addon = addon_by_id.get(addon_id)
                if not addon:
                    continue
                st = states.get(addon_id)
                if not st:
                    continue
                if not st.visible:
                    continue
                if st.disabled:
                    continue

                RegistrationItem.objects.create(
                    registration=reg,
                    product=addon,
                    final_price=st.final_price,
                    is_locked=False,
                )

        items = RegistrationItem.objects.filter(registration=reg).select_related("product")
        return Response(
            {
                "registration": RegistrationSerializer(reg).data,
                "items": RegistrationItemSerializer(items, many=True).data,
            }
        )

class CurrentProductView(APIView):
    def get(self, request):
        product = (
            Product.objects
            .filter(active=True, product_type=ProductType.PRIMARY)
            .order_by("sort_order", "created_at")
            .first()
        )
        if not product:
            return Response({"detail": "No active product"}, status=status.HTTP_404_NOT_FOUND)
        return Response(ProductSerializer(product).data)

class RegistrationCreateWithProductView(APIView):
    @transaction.atomic
    def post(self, request: Request):
        ser = RegistrationCreateWithProductSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        product = Product.objects.filter(
            id=ser.validated_data["product_id"],
            active=True,
            product_type=ProductType.PRIMARY,
        ).first()
        if not product:
            return Response({"detail": "Invalid product_id"}, status=status.HTTP_400_BAD_REQUEST)

        reg = Registration.objects.create(
            email=ser.validated_data["email"],
            full_name=ser.validated_data["full_name"],
            phone=ser.validated_data.get("phone", ""),
        )

        item = RegistrationItem.objects.create(
            registration=reg,
            product=product,
            final_price=product.base_price,
            is_locked=False,
        )

        return Response(
            {
                "registration": RegistrationSerializer(reg).data,
                "items": [RegistrationItemSerializer(item).data],
            },
            status=status.HTTP_201_CREATED,
        )