from decimal import Decimal

from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination

from .authentication import ApiKeyAuthentication

from .models import (
    Manufacturer,
    BearingType,
    PrecisionClass,
    SealType,
    CageType,
    Arrangement,
    PreloadClass,
    RollingElementMaterial,
    ApiKey,
    JournalEntry,
    normalized_expression,
)

from .parser import (
    normalize,
    parse_article,
    register_missing,
    bearing_queryset,
    bearing_values,
)

from .matcher import find_analogs

from .serializers import (
    ParseRequestSerializer,
    MatchRequestSerializer,
    BearingFilterSerializer,
)


def json_values(value):
    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, dict):
        return {
            key: json_values(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [
            json_values(item)
            for item in value
        ]

    return value


def bearing_card(bearing):

    return {
        "id": bearing.pk,
        "article": bearing.designation,
        "designation": bearing.designation,

        "manufacturer_id": bearing.manufacturer_id,
        "manufacturer": bearing.manufacturer.code,

        "dimension_id": bearing.dimension_id,

        "characteristics": bearing_values(bearing),

        "reference_codes": {
            "type_id": bearing.dimension.type.code,

            "precision_class_id": (
                bearing.precision_class.code
                if bearing.precision_class else None
            ),

            "seal_id": (
                bearing.seal.code
                if bearing.seal else None
            ),

            "cage_id": (
                bearing.cage.code
                if bearing.cage else None
            ),

            "arrangement_id": (
                bearing.arrangement.code
                if bearing.arrangement else None
            ),

            "preload_id": (
                bearing.preload.code
                if bearing.preload else None
            ),

            "rolling_element_material_id": (
                bearing.rolling_element_material.name_en
                if bearing.rolling_element_material
                else None
            ),
        },

        "updated_at": bearing.updated_at,
    }


def merge_characteristics(original, manual):

    result = dict(original)

    for field, value in manual.items():

        if value is None:
            continue

        previous = result.get(field)

        if previous is not None and previous != value:

            raise ValidationError({
                field: "Значение противоречит "
                       "распознанным характеристикам"
            })

        result[field] = value

    if result.get("type_id"):

        bearing_type = BearingType.objects.get(
            pk=result["type_id"]
        )

        result["type"] = bearing_type.name_ru
        result["is_thrust"] = bearing_type.is_thrust

    return result


def missing_geometry(values):

    required = ["type_id", "d", "D"]

    if values.get("type_id") is not None:

        required.append(
            "H" if values.get("is_thrust") else "B"
        )

    return [
        name for name in required
        if values.get(name) is None
    ]

class KnowledgeAPIView(APIView):

    authentication_classes = [ApiKeyAuthentication]
    permission_classes = [IsAuthenticated]

    def finalize_response(
        self, request, response, *args, **kwargs
    ):

        response = super().finalize_response(
            request, response, *args, **kwargs
        )

        if isinstance(request.auth, ApiKey):

            JournalEntry.objects.create(
                api_key=request.auth,
                action=f"api_{request.method.lower()}",
                object_type=self.__class__.__name__,
                object_id=self.kwargs.get("pk"),
                changes={
                    "status": response.status_code,
                },
                ip_address=request.META.get(
                    "REMOTE_ADDR"
                ),
            )

        return response


class ParseView(KnowledgeAPIView):

    def post(self, request):

        serializer = ParseRequestSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:

            result = parse_article(
                **serializer.validated_data
            )

        except ValueError as exc:
            raise ValidationError(str(exc))

        return Response(json_values(result))


class MatchView(KnowledgeAPIView):

    def post(self, request):

        serializer = MatchRequestSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        data = dict(serializer.validated_data)

        manual = data.pop("characteristics", {})

        if data["article"]:

            try:
                parsed = parse_article(**data)

            except ValueError as exc:
                raise ValidationError(str(exc))

            if parsed["status"] == "ambiguous":

                register_missing(parsed)

                return Response(
                    json_values({
                        "status": "ambiguous",
                        "parsed": parsed,
                        "analogs": [],
                    })
                )

            values = merge_characteristics(
                parsed["characteristics"],
                manual,
            )

            register_missing(parsed)

        else:

            parsed = {
                "article": "",
                "manufacturer_id": None,
                "bearing_id": None,
                "dimension_id": None,
                "catalog_found": False,
                "status": "manual",
                "options": [],
                "warnings": [],
                "parsed_rules": [],
            }

            values = merge_characteristics({}, manual)

        parsed["characteristics"] = values

        missing = missing_geometry(values)

        if missing:

            return Response(
                json_values({
                    "status": "insufficient_data",
                    "parsed": parsed,
                    "missing": missing,
                    "analogs": [],
                })
            )

        analogs = find_analogs(
            original=values,
            exclude_id=parsed["bearing_id"],
        )

        return Response(
            json_values({
                "status": (
                    parsed["status"]
                    if analogs
                    else "no_analogs"
                ),
                "parsed": parsed,
                "missing": [],
                "count": len(analogs),
                "analogs": analogs,
            })
        )


class BearingPagination(PageNumberPagination):

    page_size = 100
    page_size_query_param = "page_size"
    max_page_size = 200


class BearingListView(KnowledgeAPIView):

    def get(self, request):

        serializer = BearingFilterSerializer(
            data=request.query_params
        )

        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        qs = bearing_queryset().order_by("pk")

        if "manufacturer_id" in data:

            qs = qs.filter(
                manufacturer_id=data["manufacturer_id"]
            )

        if "manufacturer" in data:

            qs = qs.filter(
                manufacturer__code__iexact=(
                    data["manufacturer"]
                )
            )

        if "article" in data:

            qs = qs.alias(
                normalized=normalized_expression(
                    "designation"
                )
            ).filter(
                normalized=normalize(data["article"])
            )

        paginator = BearingPagination()

        page = paginator.paginate_queryset(
            qs,
            request,
            view=self,
        )

        cards = [
            bearing_card(bearing)
            for bearing in page
        ]

        return paginator.get_paginated_response(
            json_values(cards)
        )


class BearingDetailView(KnowledgeAPIView):

    def get(self, request, pk):

        bearing = get_object_or_404(
            bearing_queryset(),
            pk=pk,
        )

        return Response(
            json_values(bearing_card(bearing))
        )



class BearingAnalogsView(KnowledgeAPIView):

    def get(self, request, pk):

        bearing = get_object_or_404(
            bearing_queryset(),
            pk=pk,
        )

        analogs = find_analogs(
            original=bearing_values(bearing),
            exclude_id=bearing.pk,
        )

        return Response(
            json_values({
                "bearing": bearing_card(bearing),
                "count": len(analogs),
                "analogs": analogs,
            })
        )


class ReferencesView(KnowledgeAPIView):

    def get(self, request):

        manufacturers = Manufacturer.objects.exclude(
            code__iexact="GOST"
        ).exclude(
            code="ГОСТ"
        ).order_by("code")

        return Response({

            "manufacturers": list(
                manufacturers.values(
                    "id", "code", "name"
                )
            ),

            "bearing_types": list(
                BearingType.objects.order_by("code")
                .values(
                    "id", "code", "name_ru", "is_thrust"
                )
            ),

            "precision_classes": list(
                PrecisionClass.objects.order_by("rank")
                .values(
                    "id", "code", "name_ru", "rank"
                )
            ),

            "seal_types": list(
                SealType.objects.order_by("code")
                .values("id", "code", "name_ru")
            ),

            "cage_types": list(
                CageType.objects.order_by("code")
                .values("id", "code", "name_ru")
            ),

            "arrangements": list(
                Arrangement.objects.order_by("code")
                .values(
                    "id", "code", "name_ru", "set_size"
                )
            ),

            "preload_classes": list(
                PreloadClass.objects.order_by("code")
                .values("id", "code", "name_ru")
            ),

            "rolling_element_materials": list(
                RollingElementMaterial.objects
                .order_by("name_en")
                .values("id", "name_en", "name_ru")
            ),
        })