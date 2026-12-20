from decimal import Decimal, InvalidOperation
from collections import defaultdict
from urllib.parse import quote

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Q, F, Value, Func, CharField, Prefetch, Case, When, IntegerField
from django.db.models.functions import Upper

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .knowledge import KnowledgeClient, KnowledgeAPIError

from .models import (
    Manufacturer,
    BearingType,
    Product,
    ProductImage,
)


# Характеристики товара

PRODUCT_CHARACTERISTICS = (
    "inner_d",
    "outer_d",
    "width",
    "height",

    "precision_class",
    "seal",
    "cage",
    "arrangement",
    "preload",
    "contact_angle_deg",
    "rolling_element",

    "Cr_kN",
    "C0r_kN",
    "Ca_kN",
    "C0a_kN",

    "speed_grease_rpm",
    "speed_oil_rpm",
    "speed_oil_air_rpm",

    "mass_kg",
)


def json_value(value):
    if isinstance(value, Decimal):
        return str(value)

    return value


def product_queryset():
    return Product.objects.filter(
        is_active=True
    ).select_related(
        "manufacturer",
        "bearing_type",
    ).prefetch_related(
        Prefetch(
            "bearing_type__images",
            queryset=ProductImage.objects.order_by(
                "-is_main",
                "pk",
            ),
            to_attr="catalog_images",
        )
    )


def product_image(product):
    if not product.bearing_type_id:
        return None

    images = getattr(
        product.bearing_type,
        "catalog_images",
        [],
    )

    if not images:
        return None

    path = images[0].file_path.replace("\\", "/")

    if path.startswith("/media/"):
        path = path[7:]

    path = path.lstrip("/")

    if ".." in path.split("/") or ":" in path:
        return None

    return settings.MEDIA_URL + quote(path, safe="/")


def product_data(product):
    return {
        "id": product.pk,

        "article": product.article,
        "name": product.name,
        "description": product.description,

        "manufacturer": {
            "id": product.manufacturer_id,
            "code": product.manufacturer.code,
            "name": product.manufacturer.name,
        },

        "bearing_type": {
            "id": product.bearing_type_id,
            "code": product.bearing_type.code,
            "name": product.bearing_type.name_ru,
        } if product.bearing_type_id else None,

        "price": json_value(product.price),
        "stock": product.stock,

        "image_url": product_image(product),

        "characteristics": {
            field: json_value(getattr(product, field))
            for field in PRODUCT_CHARACTERISTICS
        },
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def products_view(request):
    params = request.query_params
    queryset = product_queryset()

    # Поиск

    search = params.get("search", "").strip()

    if search:
        search_norm = "".join(
            char for char in search.upper() if char.isalnum()
        )

        queryset = queryset.annotate(
            article_norm=Func(
                Upper(F("article")),
                Value("[^A-ZА-ЯЁ0-9]"),
                Value(""),
                Value("g"),
                function="REGEXP_REPLACE",
                output_field=CharField()
            )
        )

        condition = (
            Q(article__icontains=search)
            | Q(name__icontains=search)
            | Q(manufacturer__name__icontains=search)
            | Q(manufacturer__code__icontains=search)
        )

        if search_norm:
            condition |= Q(article_norm__contains=search_norm)

        queryset = queryset.filter(condition)

        # Производители и типы подшипников

    manufacturers_selected = params.getlist("manufacturer")
    types_selected = params.getlist("type")

    try:
        if manufacturers_selected:
            queryset = queryset.filter(
                manufacturer_id__in=[
                    int(value) for value in manufacturers_selected
                ]
            )

        if types_selected:
            queryset = queryset.filter(
                bearing_type_id__in=[
                    int(value) for value in types_selected
                ]
            )

    except ValueError:
        return Response(
            {"detail": "Некорректный производитель или тип подшипника"},
            status=400
        )

    # Характеристики с множественным выбором

    choice_filters = [
        "precision_class",
        "seal",
        "cage",
        "arrangement",
        "preload",
        "rolling_element",
        "contact_angle_deg"
    ]

    for field in choice_filters:
        values = params.getlist(field)

        if not values:
            continue

        if field == "contact_angle_deg":
            try:
                values = [Decimal(value) for value in values]

                if any(
                    not value.is_finite() or value < 0
                    for value in values
                ):
                    raise InvalidOperation

            except (InvalidOperation, ValueError):
                return Response(
                    {"detail": "Некорректный угол контакта"},
                    status=400
                )

        queryset = queryset.filter(
            **{f"{field}__in": values}
        )

    for field in ("d", "D", "B", "H"):
        minimum = request.GET.get(f"{field}_min")
        maximum = request.GET.get(f"{field}_max")

        if minimum and maximum:
            try:
                lower = Decimal(minimum)
                upper = Decimal(maximum)

                if not lower.is_finite() or not upper.is_finite():
                    raise ValueError

                if lower > upper:
                    return Response({
                        "error": "Минимальный габарит не может превышать максимальный"
                    }, status=400)

            except (InvalidOperation, ValueError):
                return Response({
                    "error": "Некорректное значение габарита"
                }, status=400)

    # Числовые характеристики

    numeric_filters = {
        "d": "inner_d",
        "D": "outer_d",
        "B": "width",
        "H": "height",

        "d_min": "inner_d__gte",
        "d_max": "inner_d__lte",

        "D_min": "outer_d__gte",
        "D_max": "outer_d__lte",

        "B_min": "width__gte",
        "B_max": "width__lte",

        "H_min": "height__gte",
        "H_max": "height__lte",

        "min_Cr_kN": "Cr_kN__gte",
        "min_C0r_kN": "C0r_kN__gte",
        "min_Ca_kN": "Ca_kN__gte",
        "min_C0a_kN": "C0a_kN__gte",

        "min_speed_grease_rpm": "speed_grease_rpm__gte",
        "min_speed_oil_rpm": "speed_oil_rpm__gte",
        "min_speed_oil_air_rpm": "speed_oil_air_rpm__gte",

        "max_mass_kg": "mass_kg__lte",

        "min_price": "price__gte",
        "max_price": "price__lte"
    }

    for parameter, lookup in numeric_filters.items():
        value = params.get(parameter)

        if value not in (None, ""):
            try:
                number = Decimal(value.replace(",", "."))

                if not number.is_finite() or number < 0:
                    raise InvalidOperation

                queryset = queryset.filter(
                    **{lookup: number}
                )

            except (InvalidOperation, ValueError):
                return Response(
                    {"detail": f"Некорректное значение: {parameter}"},
                    status=400
                )

    # Наличие

    if params.get("in_stock") == "1":
        queryset = queryset.filter(stock__gt=0)

    # Сортировка

    sort = params.get("sort", "availability")

    availability = Case(
        When(stock__gt=0, then=Value(0)),
        default=Value(1),
        output_field=IntegerField()
    )

    sorting = {
        "availability": [availability, "article", "pk"],
        "article": ["article", "pk"],
        "price_asc": [F("price").asc(nulls_last=True), "pk"],
        "price_desc": [F("price").desc(nulls_last=True), "pk"],
        "stock": ["-stock", "article", "pk"]
    }

    queryset = queryset.order_by(
        *sorting.get(sort, sorting["availability"])
    )
    
    # Пагинация

    paginator = Paginator(queryset, 21)
    page = paginator.get_page(params.get("page", 1))

    # Справочники для фильтров

    manufacturers = [
        {
            "id": item.id,
            "code": item.code,
            "name": item.name or item.code
        }
        for item in Manufacturer.objects.order_by("code")
    ]

    types = [
        {
            "id": item.id,
            "code": item.code,
            "name": item.name_ru
        }
        for item in BearingType.objects.order_by("name_ru")
    ]

    # Значения существующих характеристик товаров

    filter_options = {}

    for field in choice_filters:
        values = (
            Product.objects
            .filter(is_active=True)
            .exclude(**{f"{field}__isnull": True})
            .values_list(field, flat=True)
            .order_by(field)
            .distinct()
        )

        filter_options[field] = [
            json_value(value)
            for value in values
            if value != ""
        ]

    return Response({
        "items": [
            product_data(product)
            for product in page.object_list
        ],

        "total": paginator.count,
        "page": page.number,
        "pages": paginator.num_pages,
        "page_size": paginator.per_page,

        "manufacturers": manufacturers,
        "types": types,
        "filters": filter_options
    })


# Карточка товара

@api_view(["GET"])
@permission_classes([AllowAny])
def product_view(request, pk):
    product = product_queryset().filter(
        pk=pk
    ).first()

    if product is None:
        return Response({
            "error": "Товар не найден"
        }, status=404)

    return Response(product_data(product))


# Обработка запросов к базе знаний

def knowledge_response(method, *args, **kwargs):
    try:
        result = method(*args, **kwargs)

        return Response(result)

    except KnowledgeAPIError as exc:
        return Response(
            exc.data,
            status=exc.status_code,
        )


# Распознавание

@api_view(["POST"])
@permission_classes([AllowAny])
def parse_view(request):
    if not isinstance(request.data, dict):
        return Response({
            "error": "Некорректные данные запроса"
        }, status=400)

    client = KnowledgeClient()

    return knowledge_response(
        client.parse,
        request.data,
    )


# Получение справочников базы знаний

@api_view(["GET"])
@permission_classes([AllowAny])
def references_view(request):
    client = KnowledgeClient()

    return knowledge_response(
        client.references
    )


# Сопоставление аналогов с товарами магазина

def selection_result(result):
    if isinstance(result, list):
        candidates = result
        original = {}

    else:
        candidates = result.get("analogs")

        if candidates is None:
            candidates = result.get("results", [])

        original = (
            result.get("parsed")
            or result.get("original")
            or result
        )

    if isinstance(candidates, dict):
        candidates = candidates.get("items", [])

    if not isinstance(candidates, list):
        raise KnowledgeAPIError(
            "Некорректный формат результатов подбора"
        )

    candidate_ids = []
    candidate_pairs = []

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue

        bearing_id = (
            candidate.get("bearing_id")
            or candidate.get("id")
        )

        if (
            isinstance(bearing_id, int)
            and not isinstance(bearing_id, bool)
            and 0 < bearing_id <= 2147483647
        ):
            candidate_ids.append(bearing_id)
            candidate_pairs.append((bearing_id, candidate))

    products = product_queryset().filter(
        knowledge_bearing_id__in=candidate_ids
    )

    products_by_bearing = defaultdict(list)

    for product in products:
        products_by_bearing[
            product.knowledge_bearing_id
        ].append(product)

    items = []

    for bearing_id, candidate in candidate_pairs:
        for product in products_by_bearing[bearing_id]:
            items.append({
                "product": product_data(product),

                "status": candidate.get("status"),

                "differences": candidate.get(
                    "differences", []
                ),

                "improved": candidate.get(
                    "improved", []
                ),

                "unknown": candidate.get(
                    "unknown", []
                ),
            })

    return {
        "original": original,

        "items": items,

        "total": len(items),
        "knowledge_total": len(candidates),

        "options": original.get("options", {})
        if isinstance(original, dict) else [],
    }


# Подбор аналогов по запросу пользователя

@api_view(["POST"])
@permission_classes([AllowAny])
def match_view(request):
    if not isinstance(request.data, dict):
        return Response({
            "error": "Некорректные данные запроса"
        }, status=400)

    try:
        result = KnowledgeClient().match(
            request.data
        )

        return Response(
            selection_result(result)
        )

    except KnowledgeAPIError as exc:
        return Response(
            exc.data,
            status=exc.status_code,
        )


# Подбор аналогов конкретного товара

@api_view(["GET"])
@permission_classes([AllowAny])
def product_analogs_view(request, pk):
    product = product_queryset().filter(
        pk=pk
    ).first()

    if product is None:
        return Response({
            "error": "Товар не найден"
        }, status=404)

    if not product.knowledge_bearing_id:
        return Response({
            "error": "Для товара не установлена связь с базой знаний"
        }, status=409)

    try:
        result = KnowledgeClient().analogs(
            product.knowledge_bearing_id
        )

        data = selection_result(result)

        data["items"] = [
            item
            for item in data["items"]
            if item["product"]["id"] != product.pk
        ]

        data["total"] = len(data["items"])

        return Response(data)

    except KnowledgeAPIError as exc:
        return Response(
            exc.data,
            status=exc.status_code,
        )