import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from .models import (
    Bearing,
    StandardDimension,
    Manufacturer,
    DesignationCode,
    MissingArticle,
    JournalEntry,
    BearingType,
    PrecisionClass,
    SealType,
    CageType,
    Arrangement,
    PreloadClass,
    RollingElementMaterial,
)
from django.forms import modelform_factory
from django.db import transaction, IntegrityError
from django.db.models.deletion import ProtectedError
from django.views.decorators.http import require_http_methods

import re
from decimal import Decimal

from django.core.paginator import Paginator
from django.db.models import Q

from .models import normalized_expression

from decimal import InvalidOperation

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .views import ParseView, MatchView

def user_data(user):
    if not user.is_authenticated:
        return None

    return {
        "id": user.pk,
        "login": user.login,
        "full_name": user.full_name,
    }


@require_GET
@never_cache
def session_view(request):
    return JsonResponse({
        "user": user_data(request.user),
        "csrf_token": get_token(request),
    })


@require_POST
@csrf_protect
@never_cache
def login_view(request):
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({
            "error": "Некорректные данные"
        }, status=400)

    if not isinstance(data, dict):
        return JsonResponse({
            "error": "Некорректные данные"
        }, status=400)

    username = data.get("login", "")
    password = data.get("password", "")

    if not isinstance(username, str) or not isinstance(password, str):
        return JsonResponse({
            "error": "Некорректные данные"
        }, status=400)

    user = authenticate(
        request,
        username=username.strip(),
        password=password,
    )

    if user is None:
        return JsonResponse({
            "error": "Неверный логин или пароль"
        }, status=401)

    login(request, user)

    JournalEntry.objects.create(
        expert=user,
        action="login",
        object_type="expert",
        object_id=user.pk,
        changes={},
        ip_address=request.META.get("REMOTE_ADDR"),
    )

    return JsonResponse({
        "user": user_data(user),
        "csrf_token": get_token(request),
    })


@require_POST
@csrf_protect
@never_cache
def logout_view(request):
    if request.user.is_authenticated:
        JournalEntry.objects.create(
            expert=request.user,
            action="logout",
            object_type="expert",
            object_id=request.user.pk,
            changes={},
            ip_address=request.META.get("REMOTE_ADDR"),
        )

    logout(request)

    return JsonResponse({
        "user": None,
        "csrf_token": get_token(request),
    })


@require_GET
@never_cache
def dashboard_view(request):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)

    return JsonResponse({
        "bearings": Bearing.objects.count(),
        "dimensions": StandardDimension.objects.count(),
        "manufacturers": Manufacturer.objects.count(),
        "designation_codes": DesignationCode.objects.count(),
        "missing_articles": MissingArticle.objects.count(),
    })


REFERENCES = {
    "manufacturers": {
        "model": Manufacturer,
        "title": "Производители",
        "fields": {
            "code": "Код",
            "name": "Наименование",
            "country": "Страна",
        },
    },

    "bearing-types": {
        "model": BearingType,
        "title": "Типы подшипников",
        "fields": {
            "code": "Код",
            "name_ru": "Наименование",
            "is_thrust": "Упорный тип",
        },
    },

    "precision-classes": {
        "model": PrecisionClass,
        "title": "Классы точности",
        "fields": {
            "code": "Код",
            "name_ru": "Наименование",
            "rank": "Ранг",
        },
        "rule_target": "precision_class_id",
    },

    "seal-types": {
        "model": SealType,
        "title": "Типы уплотнений",
        "fields": {
            "code": "Код",
            "name_ru": "Наименование",
        },
        "rule_target": "seal_id",
    },

    "cage-types": {
        "model": CageType,
        "title": "Типы сепараторов",
        "fields": {
            "code": "Код",
            "name_ru": "Наименование",
        },
        "rule_target": "cage_id",
    },

    "arrangements": {
        "model": Arrangement,
        "title": "Схемы установки",
        "fields": {
            "code": "Код",
            "name_ru": "Наименование",
            "set_size": "Количество подшипников в комплекте",
        },
        "rule_target": "arrangement_id",
    },

    "preload-classes": {
        "model": PreloadClass,
        "title": "Классы преднатяга",
        "fields": {
            "code": "Код",
            "name_ru": "Наименование",
        },
        "rule_target": "preload_id",
    },

    "rolling-element-materials": {
        "model": RollingElementMaterial,
        "title": "Материалы тел качения",
        "fields": {
            "name_en": "Наименование на английском",
            "name_ru": "Наименование на русском",
        },
        "rule_target": "rolling_element_material_id",
        "rule_key": "name_en",
    },
}

def reference_data(instance, fields):
    return {
        "id": instance.pk,
        **{
            name: getattr(instance, name)
            for name in fields
        },
    }


def reference_fields(config):
    result = []

    model = config["model"]

    integer_types = (
        "IntegerField",
        "SmallIntegerField",
        "PositiveIntegerField",
        "PositiveSmallIntegerField",
        "BigIntegerField",
        "PositiveBigIntegerField",
    )

    for name, label in config["fields"].items():
        field = model._meta.get_field(name)

        field_type = field.get_internal_type()
        input_type = "text"

        if field_type == "BooleanField":
            input_type = "boolean"
        elif field_type in integer_types:
            input_type = "number"

        result.append({
            "name": name,
            "label": label,
            "type": input_type,
            "required": not field.blank and input_type != "boolean",
            "nullable": field.null,
            "max_length": getattr(field, "max_length", None),
        })

    return result


def reference_used_in_rules(config, instance):
    target = config.get("rule_target")

    if not target:
        return False

    key = config.get("rule_key", "code")
    value = getattr(instance, key)

    return DesignationCode.objects.filter(
        target_column=target,
        target_value=value,
    ).exists()


def write_journal(
    request,
    action,
    object_type,
    object_id,
    changes,
):
    JournalEntry.objects.create(
        expert=request.user,
        action=action,
        object_type=object_type,
        object_id=object_id,
        changes=changes,
        ip_address=request.META.get("REMOTE_ADDR"),
    )

@require_GET
@never_cache
def references_view(request):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)

    return JsonResponse([
        {
            "key": key,
            "title": config["title"],
        }
        for key, config in REFERENCES.items()
    ], safe=False)


@require_http_methods(["GET", "POST", "PUT", "PATCH", "DELETE"])
@csrf_protect
@never_cache
def reference_view(request, resource, pk=None):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)

    config = REFERENCES.get(resource)

    if config is None:
        return JsonResponse({
            "error": "Справочник не найден"
        }, status=404)

    model = config["model"]
    fields = list(config["fields"])


    if request.method == "GET":
        queryset = model.objects.order_by(fields[0], "pk")

        if pk is not None:
            instance = queryset.filter(pk=pk).first()

            if instance is None:
                return JsonResponse({
                    "error": "Запись не найдена"
                }, status=404)

            return JsonResponse(reference_data(instance, fields))

        return JsonResponse({
            "title": config["title"],
            "fields": reference_fields(config),
            "items": [
                reference_data(instance, fields)
                for instance in queryset
            ],
        })


    if request.method == "POST" and pk is not None:
        return JsonResponse({
            "error": "Некорректный адрес"
        }, status=405)

    if request.method in ("PUT", "PATCH", "DELETE") and pk is None:
        return JsonResponse({
            "error": "Не указан идентификатор записи"
        }, status=405)

    try:
        with transaction.atomic():
            instance = None

            if pk is not None:
                instance = model.objects.select_for_update().filter(
                    pk=pk
                ).first()

                if instance is None:
                    return JsonResponse({
                        "error": "Запись не найдена"
                    }, status=404)


            if request.method == "DELETE":
                if reference_used_in_rules(config, instance):
                    return JsonResponse({
                        "error": "Запись используется в правилах парсинга"
                    }, status=409)

                old_data = reference_data(instance, fields)

                instance.delete()

                write_journal(
                    request,
                    "delete",
                    resource,
                    pk,
                    {"before": old_data},
                )

                return JsonResponse({"success": True})


            try:
                data = json.loads(request.body)
            except (ValueError, UnicodeDecodeError):
                return JsonResponse({
                    "error": "Некорректные данные"
                }, status=400)

            if not isinstance(data, dict):
                return JsonResponse({
                    "error": "Некорректные данные"
                }, status=400)

            old_data = (
                reference_data(instance, fields)
                if instance is not None
                else None
            )

            Form = modelform_factory(
                model,
                fields=fields,
            )

            form = Form(
                data=data,
                instance=instance,
            )

            if not form.is_valid():
                return JsonResponse({
                    "error": "Проверьте введённые данные",
                    "fields": {
                        name: list(errors)
                        for name, errors in form.errors.items()
                    },
                }, status=400)


            if old_data is not None:
                key = config.get("rule_key", "code")

                if (
                    config.get("rule_target")
                    and old_data[key] != form.cleaned_data.get(key)
                    and DesignationCode.objects.filter(
                        target_column=config["rule_target"],
                        target_value=old_data[key],
                    ).exists()
                ):
                    return JsonResponse({
                        "error": (
                            "Нельзя изменить код: "
                            "он используется в правилах парсинга"
                        )
                    }, status=409)

            saved = form.save()

            new_data = reference_data(saved, fields)

            write_journal(
                request,
                "create" if old_data is None else "update",
                resource,
                saved.pk,
                {
                    "before": old_data,
                    "after": new_data,
                },
            )

            return JsonResponse(
                new_data,
                status=201 if old_data is None else 200,
            )

    except ProtectedError:
        return JsonResponse({
            "error": (
                "Невозможно удалить запись: "
                "она используется другими объектами"
            )
        }, status=409)

    except IntegrityError:
        return JsonResponse({
            "error": "Нарушено ограничение целостности данных"
        }, status=409)

DIMENSION_FIELDS = (
    "type",
    "base_number",
    "series",
    "inner_d",
    "outer_d",
    "width",
    "height",
)


def dimension_data(instance):
    def decimal_value(value):
        return str(value) if value is not None else None

    return {
        "id": instance.pk,

        "type": instance.type_id,
        "type_code": instance.type.code,
        "type_name": instance.type.name_ru,

        "base_number": instance.base_number,
        "series": instance.series,

        "inner_d": decimal_value(instance.inner_d),
        "outer_d": decimal_value(instance.outer_d),
        "width": decimal_value(instance.width),
        "height": decimal_value(instance.height),
    }


def dimension_search(queryset, search):
    search = re.sub(
        r"(?<=\d)\s*[xх×*]\s*(?=\d)",
        " ",
        search,
        flags=re.IGNORECASE,
    )

    for word in search.split():
        condition = (
            Q(base_number__icontains=word)
            | Q(series__icontains=word)
            | Q(type__code__icontains=word)
            | Q(type__name_ru__icontains=word)
        )

        number = word.replace(",", ".")

        if re.fullmatch(r"\d{1,8}(?:\.\d{1,4})?", number):
            value = Decimal(number)

            condition |= (
                Q(inner_d=value)
                | Q(outer_d=value)
                | Q(width=value)
                | Q(height=value)
            )

        queryset = queryset.filter(condition)

    return queryset


@require_http_methods(["GET", "POST", "PUT", "DELETE"])
@csrf_protect
@never_cache
def dimensions_view(request, pk=None):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)


    if request.method == "GET":
        queryset = StandardDimension.objects.select_related(
            "type"
        ).order_by(
            "base_number",
            "pk",
        )

        if pk is not None:
            instance = queryset.filter(pk=pk).first()

            if instance is None:
                return JsonResponse({
                    "error": "Типоразмер не найден"
                }, status=404)

            return JsonResponse(dimension_data(instance))

        search = request.GET.get("search", "").strip()[:150]
        type_id = request.GET.get("type", "")

        if type_id:
            if (
                not type_id.isascii()
                or not type_id.isdigit()
                or len(type_id) > 10
            ):
                return JsonResponse({
                    "error": "Некорректный тип подшипника"
                }, status=400)

            if int(type_id) > 2147483647:
                return JsonResponse({
                    "error": "Некорректный тип подшипника"
                }, status=400)

            queryset = queryset.filter(type_id=int(type_id))

        if search:
            queryset = dimension_search(queryset, search)

        paginator = Paginator(queryset, 50)

        page = paginator.get_page(
            request.GET.get("page", 1)
        )

        return JsonResponse({
            "items": [
                dimension_data(instance)
                for instance in page.object_list
            ],

            "total": paginator.count,
            "page": page.number,
            "pages": paginator.num_pages,

            "types": list(
                BearingType.objects.order_by("code").values(
                    "id",
                    "code",
                    "name_ru",
                )
            ),
        })


    if request.method == "POST" and pk is not None:
        return JsonResponse({
            "error": "Некорректный адрес"
        }, status=405)

    if request.method in ("PUT", "DELETE") and pk is None:
        return JsonResponse({
            "error": "Не указан идентификатор типоразмера"
        }, status=405)

    try:
        with transaction.atomic():
            instance = None

            if pk is not None:
                instance = StandardDimension.objects.select_for_update().filter(
                    pk=pk
                ).first()

                if instance is None:
                    return JsonResponse({
                        "error": "Типоразмер не найден"
                    }, status=404)


            if request.method == "DELETE":
                if Bearing.objects.filter(dimension=instance).exists():
                    return JsonResponse({
                        "error": (
                            "Нельзя удалить типоразмер: "
                            "к нему привязаны подшипники"
                        )
                    }, status=409)

                old_data = dimension_data(instance)

                instance.delete()

                write_journal(
                    request,
                    "delete",
                    "standard_dimension",
                    pk,
                    {"before": old_data},
                )

                return JsonResponse({"success": True})


            try:
                data = json.loads(request.body)
            except (ValueError, UnicodeDecodeError):
                return JsonResponse({
                    "error": "Некорректные данные"
                }, status=400)

            if not isinstance(data, dict):
                return JsonResponse({
                    "error": "Некорректные данные"
                }, status=400)

            old_data = (
                dimension_data(instance)
                if instance is not None
                else None
            )

            Form = modelform_factory(
                StandardDimension,
                fields=DIMENSION_FIELDS,
            )

            form = Form(
                data=data,
                instance=instance,
            )

            if form.is_valid():
                cleaned = form.cleaned_data

                for field in (
                    "inner_d",
                    "outer_d",
                    "width",
                    "height",
                ):
                    value = cleaned.get(field)

                    if value is not None and value <= 0:
                        form.add_error(
                            field,
                            "Размер должен быть больше нуля",
                        )

                inner_d = cleaned.get("inner_d")
                outer_d = cleaned.get("outer_d")

                if (
                    inner_d is not None
                    and outer_d is not None
                    and outer_d <= inner_d
                ):
                    form.add_error(
                        "outer_d",
                        "Наружный диаметр должен быть больше внутреннего",
                    )

            if form.errors:
                return JsonResponse({
                    "error": "Проверьте введённые данные",
                    "fields": {
                        name: list(errors)
                        for name, errors in form.errors.items()
                    },
                }, status=400)

            saved = form.save()

            new_data = dimension_data(saved)

            write_journal(
                request,
                "create" if old_data is None else "update",
                "standard_dimension",
                saved.pk,
                {
                    "before": old_data,
                    "after": new_data,
                },
            )

            return JsonResponse(
                new_data,
                status=201 if old_data is None else 200,
            )

    except ProtectedError:
        return JsonResponse({
            "error": "Типоразмер используется другими объектами"
        }, status=409)

    except IntegrityError:
        return JsonResponse({
            "error": "Нарушено ограничение целостности данных"
        }, status=409)

BEARING_REFERENCES = {
    "manufacturer": Manufacturer,
    "precision_class": PrecisionClass,
    "seal": SealType,
    "cage": CageType,
    "arrangement": Arrangement,
    "preload": PreloadClass,
    "rolling_element_material": RollingElementMaterial,
}


BEARING_NUMERIC_FIELDS = (
    "contact_angle_deg",

    "Cr_kN",
    "C0r_kN",
    "Ca_kN",
    "C0a_kN",

    "speed_grease_rpm",
    "speed_oil_rpm",
    "speed_oil_air_rpm",

    "mass_kg",
)


BEARING_FIELDS = (
    "designation",
    "dimension",
    *BEARING_REFERENCES,
    *BEARING_NUMERIC_FIELDS,
)

def expert_bearing_data(instance):
    data = {
        "id": instance.pk,
        "designation": instance.designation,

        "dimension": instance.dimension_id,
        "dimension_info": dimension_data(instance.dimension),

        "manufacturer_code": instance.manufacturer.code,

        "precision_code": (
            instance.precision_class.code
            if instance.precision_class_id
            else None
        ),
    }

    for field in BEARING_REFERENCES:
        data[field] = getattr(instance, f"{field}_id")

    for field in BEARING_NUMERIC_FIELDS:
        value = getattr(instance, field)

        data[field] = (
            str(value)
            if isinstance(value, Decimal)
            else value
        )

    return data


def bearing_select_options():
    result = {}

    for field, model in BEARING_REFERENCES.items():
        key = (
            "name_en"
            if model is RollingElementMaterial
            else "code"
        )

        result[field] = []

        for instance in model.objects.order_by(key):
            code = getattr(instance, key)

            name = (
                getattr(instance, "name_ru", None)
                or getattr(instance, "name", None)
            )

            label = (
                f"{code} — {name}"
                if name and name != code
                else code
            )

            result[field].append({
                "id": instance.pk,
                "label": label,
            })

    result["types"] = list(
        BearingType.objects.order_by("code").values(
            "id",
            "code",
            "name_ru",
        )
    )

    return result


@require_http_methods(["GET", "POST", "PUT", "DELETE"])
@csrf_protect
@never_cache
def bearings_view(request, pk=None):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)

    # Получение подшипников

    if request.method == "GET":

        queryset = Bearing.objects.select_related(
            "dimension__type",
            *BEARING_REFERENCES,
        ).order_by(
            "designation",
            "manufacturer__code",
            "pk",
        )

        if pk is not None:
            instance = queryset.filter(pk=pk).first()

            if instance is None:
                return JsonResponse({
                    "error": "Подшипник не найден"
                }, status=404)

            return JsonResponse(
                expert_bearing_data(instance)
            )

        search = request.GET.get("search", "").strip()[:150]

        filters = {
            "manufacturer": "manufacturer_id",
            "type": "dimension__type_id",
        }

        for parameter, field in filters.items():
            value = request.GET.get(parameter, "")

            if value:
                if (
                    not value.isascii()
                    or not value.isdigit()
                    or len(value) > 10
                    or int(value) > 2147483647
                ):
                    return JsonResponse({
                        "error": "Некорректный фильтр"
                    }, status=400)

                queryset = queryset.filter(
                    **{field: int(value)}
                )

        if search:
            queryset = queryset.annotate(
                search_designation=normalized_expression(
                    "designation"
                )
            )

            for word in search.split():
                normalized = "".join(word.upper().split())

                queryset = queryset.filter(
                    Q(search_designation__contains=normalized)
                    | Q(manufacturer__code__icontains=word)
                    | Q(dimension__base_number__icontains=word)
                    | Q(dimension__series__icontains=word)
                )

        paginator = Paginator(queryset, 50)

        page = paginator.get_page(
            request.GET.get("page", 1)
        )

        return JsonResponse({
            "items": [
                expert_bearing_data(instance)
                for instance in page.object_list
            ],

            "total": paginator.count,
            "page": page.number,
            "pages": paginator.num_pages,

            "options": bearing_select_options(),
        })

    # Проверка адреса запроса

    if request.method == "POST" and pk is not None:
        return JsonResponse({
            "error": "Некорректный адрес"
        }, status=405)

    if request.method in ("PUT", "DELETE") and pk is None:
        return JsonResponse({
            "error": "Не указан идентификатор подшипника"
        }, status=405)

    try:
        with transaction.atomic():
            instance = None

            if pk is not None:
                instance = Bearing.objects.select_for_update().filter(
                    pk=pk
                ).first()

                if instance is None:
                    return JsonResponse({
                        "error": "Подшипник не найден"
                    }, status=404)

            # Удаление

            if request.method == "DELETE":
                old_data = expert_bearing_data(instance)

                instance.delete()

                write_journal(
                    request,
                    "delete",
                    "bearing",
                    pk,
                    {"before": old_data},
                )

                return JsonResponse({"success": True})

            # Добавление и редактирование

            try:
                data = json.loads(request.body)
            except (ValueError, UnicodeDecodeError):
                return JsonResponse({
                    "error": "Некорректные данные"
                }, status=400)

            if not isinstance(data, dict):
                return JsonResponse({
                    "error": "Некорректные данные"
                }, status=400)

            old_data = (
                expert_bearing_data(instance)
                if instance is not None
                else None
            )

            Form = modelform_factory(
                Bearing,
                fields=BEARING_FIELDS,
            )

            form = Form(
                data=data,
                instance=instance,
            )

            if form.is_valid():
                cleaned = form.cleaned_data

                # Проверка уникальности артикула

                manufacturer = cleaned.get("manufacturer")
                designation = cleaned.get("designation", "")

                normalized = "".join(
                    designation.upper().split()
                )

                if manufacturer and normalized:
                    duplicates = Bearing.objects.filter(
                        manufacturer=manufacturer
                    ).annotate(
                        search_designation=normalized_expression(
                            "designation"
                        )
                    ).filter(
                        search_designation=normalized
                    )

                    if pk is not None:
                        duplicates = duplicates.exclude(pk=pk)

                    if duplicates.exists():
                        form.add_error(
                            "designation",
                            "Такой артикул этого производителя уже существует",
                        )

                # Проверка технических характеристик

                for field in BEARING_NUMERIC_FIELDS:
                    value = cleaned.get(field)

                    if value is not None and value < 0:
                        form.add_error(
                            field,
                            "Значение не может быть отрицательным",
                        )

                angle = cleaned.get("contact_angle_deg")

                if angle is not None and angle > 90:
                    form.add_error(
                        "contact_angle_deg",
                        "Угол контакта не может быть больше 90°",
                    )

            if form.errors:
                return JsonResponse({
                    "error": "Проверьте введённые данные",
                    "fields": {
                        name: list(errors)
                        for name, errors in form.errors.items()
                    },
                }, status=400)

            saved = form.save()

            new_data = expert_bearing_data(saved)

            write_journal(
                request,
                "create" if old_data is None else "update",
                "bearing",
                saved.pk,
                {
                    "before": old_data,
                    "after": new_data,
                },
            )

            return JsonResponse(
                new_data,
                status=201 if old_data is None else 200,
            )

    except ProtectedError:
        return JsonResponse({
            "error": "Подшипник используется другими объектами"
        }, status=409)

    except IntegrityError:
        return JsonResponse({
            "error": "Нарушено ограничение целостности данных"
        }, status=409)

RULE_TARGETS = {
    "precision_class_id": {
        "label": "Класс точности",
        "model": PrecisionClass,
        "key": "code",
    },

    "seal_id": {
        "label": "Тип уплотнения",
        "model": SealType,
        "key": "code",
    },

    "cage_id": {
        "label": "Тип сепаратора",
        "model": CageType,
        "key": "code",
    },

    "arrangement_id": {
        "label": "Схема установки",
        "model": Arrangement,
        "key": "code",
    },

    "preload_id": {
        "label": "Преднатяг",
        "model": PreloadClass,
        "key": "code",
    },

    "rolling_element_material_id": {
        "label": "Материал тел качения",
        "model": RollingElementMaterial,
        "key": "name_en",
    },

    "contact_angle_deg": {
        "label": "Угол контакта",
        "model": None,
    },
}


RULE_FIELDS = (
    "manufacturer",
    "code",
    "position",
    "target_column",
    "target_value",
    "meaning_ru",
    "is_active",
)


POSITION_LABELS = {
    "any": "Любая сторона обозначения",
    "prefix": "Префикс",
    "suffix": "Суффикс",
}


def normalize_angle(value):
    try:
        angle = Decimal(str(value))

        if not angle.is_finite():
            return None

        if angle < 0 or angle > 90:
            return None

        rounded = angle.quantize(Decimal("0.01"))

        if angle != rounded:
            return None

        if rounded == 0:
            return "0"

        return format(rounded.normalize(), "f")

    except (ValueError, InvalidOperation, TypeError):
        return None


def rule_angle_options():
    angles = set()

    bearing_values = Bearing.objects.exclude(
        contact_angle_deg__isnull=True
    ).values_list(
        "contact_angle_deg",
        flat=True,
    ).distinct()

    rule_values = DesignationCode.objects.filter(
        target_column="contact_angle_deg"
    ).values_list(
        "target_value",
        flat=True,
    ).distinct()

    for values in (bearing_values, rule_values):
        for value in values:
            normalized = normalize_angle(value)

            if normalized is not None:
                angles.add(normalized)

    return [
        {
            "value": value,
            "meaning_ru": f"{value}°",
        }
        for value in sorted(angles, key=Decimal)
    ]


def rule_options():
    targets = []

    for key, config in RULE_TARGETS.items():
        model = config["model"]

        if model is None:
            values = rule_angle_options()

        else:
            key_field = config["key"]

            values = []

            for instance in model.objects.order_by(key_field):
                value = getattr(instance, key_field)

                values.append({
                    "value": value,
                    "meaning_ru": instance.name_ru or value,
                })

        targets.append({
            "key": key,
            "label": config["label"],
            "values": values,
        })

    positions = [
        {
            "value": value,
            "label": POSITION_LABELS.get(value, str(label)),
        }
        for value, label in DesignationCode._meta.get_field(
            "position"
        ).flatchoices
    ]

    return {
        "targets": targets,

        "positions": positions,

        "manufacturers": list(
            Manufacturer.objects.order_by("code").values(
                "id",
                "code",
                "name",
            )
        ),
    }


def expert_rule_data(instance):
    target = RULE_TARGETS.get(
        instance.target_column,
        {},
    )

    return {
        "id": instance.pk,

        "manufacturer": instance.manufacturer_id,
        "manufacturer_code": instance.manufacturer.code,

        "code": instance.code,
        "position": instance.position,

        "target_column": instance.target_column,

        "target_label": target.get(
            "label",
            instance.target_column,
        ),

        "target_value": instance.target_value,
        "meaning_ru": instance.meaning_ru,
        "is_active": instance.is_active,
    }   

@require_http_methods(["GET", "POST", "PUT", "PATCH", "DELETE"])
@csrf_protect
@never_cache
def rules_view(request, pk=None):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)

    # Получение правил

    if request.method == "GET":
        queryset = DesignationCode.objects.select_related(
            "manufacturer"
        ).order_by(
            "manufacturer__code",
            "code",
            "target_column",
            "pk",
        )

        if pk is not None:
            instance = queryset.filter(pk=pk).first()

            if instance is None:
                return JsonResponse({
                    "error": "Правило не найдено"
                }, status=404)

            return JsonResponse(
                expert_rule_data(instance)
            )

        return JsonResponse({
            "items": [
                expert_rule_data(instance)
                for instance in queryset
            ],

            "options": rule_options(),
        })

    # Проверка адреса запроса

    if request.method == "POST" and pk is not None:
        return JsonResponse({
            "error": "Некорректный адрес"
        }, status=405)

    if request.method in ("PUT", "DELETE") and pk is None:
        return JsonResponse({
            "error": "Не указан идентификатор правила"
        }, status=405)

    try:
        with transaction.atomic():
            instance = None

            if pk is not None:
                instance = DesignationCode.objects.select_for_update().filter(
                    pk=pk
                ).first()

                if instance is None:
                    return JsonResponse({
                        "error": "Правило не найдено"
                    }, status=404)

            # Удаление

            if request.method == "DELETE":
                old_data = expert_rule_data(instance)

                instance.delete()

                write_journal(
                    request,
                    "delete",
                    "designation_code",
                    pk,
                    {"before": old_data},
                )

                return JsonResponse({"success": True})

            # Добавление и редактирование

            try:
                data = json.loads(request.body)
            except (ValueError, UnicodeDecodeError):
                return JsonResponse({
                    "error": "Некорректные данные"
                }, status=400)

            if not isinstance(data, dict):
                return JsonResponse({
                    "error": "Некорректные данные"
                }, status=400)

            data = dict(data)

            # Быстрое изменение активности правила

            if request.method == "PATCH":
                if not isinstance(data.get("is_active"), bool):
                    return JsonResponse({
                        "error": "Некорректное состояние правила"
                    }, status=400)

                old_data = expert_rule_data(instance)

                instance.is_active = data["is_active"]
                instance.save(update_fields=["is_active"])

                new_data = expert_rule_data(instance)

                write_journal(
                    request,
                    "update",
                    "designation_code",
                    instance.pk,
                    {
                        "before": old_data,
                        "after": new_data,
                    },
                )

                return JsonResponse(new_data)

            code = data.get("code", "")

            if not isinstance(code, str):
                return JsonResponse({
                    "error": "Некорректный код"
                }, status=400)

            data["code"] = "".join(
                code.upper().split()
            )

            target_column = data.get("target_column")
            target_value = data.get("target_value")

            if (
                not isinstance(target_column, str)
                or target_column not in RULE_TARGETS
            ):
                return JsonResponse({
                    "error": "Выберите допустимую характеристику"
                }, status=400)

            if not isinstance(target_value, str):
                return JsonResponse({
                    "error": "Выберите значение характеристики"
                }, status=400)

            config = RULE_TARGETS[target_column]

            if target_column == "contact_angle_deg":
                normalized = normalize_angle(target_value)

                if normalized is None:
                    return JsonResponse({
                        "error": "Угол контакта должен быть от 0 до 90°"
                    }, status=400)

                data["target_value"] = normalized

            else:
                model = config["model"]
                key = config["key"]

                if not model.objects.filter(
                    **{key: target_value}
                ).exists():
                    return JsonResponse({
                        "error": "Выбранное значение отсутствует в справочнике"
                    }, status=400)

            old_data = (
                expert_rule_data(instance)
                if instance is not None
                else None
            )

            Form = modelform_factory(
                DesignationCode,
                fields=RULE_FIELDS,
            )

            form = Form(
                data=data,
                instance=instance,
            )

            if form.is_valid():
                cleaned = form.cleaned_data

                duplicates = DesignationCode.objects.filter(
                    manufacturer=cleaned["manufacturer"],
                    position=cleaned["position"],
                    target_column=cleaned["target_column"],
                ).annotate(
                    normalized_code=normalized_expression("code")
                ).filter(
                    normalized_code=cleaned["code"]
                )

                if pk is not None:
                    duplicates = duplicates.exclude(pk=pk)

                if duplicates.exists():
                    form.add_error(
                        "code",
                        "Для этого кода уже существует правило данной характеристики",
                    )

            if form.errors:
                return JsonResponse({
                    "error": "Проверьте введённые данные",

                    "fields": {
                        name: list(errors)
                        for name, errors in form.errors.items()
                    },
                }, status=400)

            saved = form.save()

            new_data = expert_rule_data(saved)

            write_journal(
                request,
                "create" if old_data is None else "update",
                "designation_code",
                saved.pk,
                {
                    "before": old_data,
                    "after": new_data,
                },
            )

            return JsonResponse(
                new_data,
                status=201 if old_data is None else 200,
            )

    except ProtectedError:
        return JsonResponse({
            "error": "Правило используется другими объектами"
        }, status=409)

    except IntegrityError:
        return JsonResponse({
            "error": "Нарушено ограничение целостности данных"
        }, status=409)

RECOGNITION_LABELS = {
    "parsed": "Распознан",
    "partial": "Частично распознан",
    "unrecognized": "Не распознан",
}


def missing_article_data(instance):
    return {
        "id": instance.pk,
        "article": instance.article,

        "manufacturer": instance.manufacturer_id,

        "manufacturer_code": (
            instance.manufacturer.code
            if instance.manufacturer_id
            else None
        ),

        "recognition_status": instance.recognition_status,

        "recognition_label": RECOGNITION_LABELS.get(
            instance.recognition_status,
            instance.recognition_status,
        ),

        "hits": instance.hits,

        "first_seen": (
            instance.first_seen.isoformat()
            if instance.first_seen
            else None
        ),

        "last_seen": (
            instance.last_seen.isoformat()
            if instance.last_seen
            else None
        ),
    }


@require_http_methods(["GET", "DELETE"])
@csrf_protect
@never_cache
def missing_articles_view(request, pk=None):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)

    # Получение обращений

    if request.method == "GET":
        queryset = MissingArticle.objects.select_related(
            "manufacturer"
        ).order_by(
            "-hits",
            "-last_seen",
            "pk",
        )

        if pk is not None:
            instance = queryset.filter(pk=pk).first()

            if instance is None:
                return JsonResponse({
                    "error": "Обращение не найдено"
                }, status=404)

            return JsonResponse(
                missing_article_data(instance)
            )

        search = request.GET.get("search", "").strip()[:150]
        status = request.GET.get("status", "")

        if search:
            normalized = "".join(search.upper().split())

            queryset = queryset.filter(
                Q(article__icontains=normalized)
                | Q(manufacturer__code__icontains=search)
            )

        if status:
            if status not in RECOGNITION_LABELS:
                return JsonResponse({
                    "error": "Некорректный статус распознавания"
                }, status=400)

            queryset = queryset.filter(
                recognition_status=status
            )

        paginator = Paginator(queryset, 50)

        page = paginator.get_page(
            request.GET.get("page", 1)
        )

        return JsonResponse({
            "items": [
                missing_article_data(instance)
                for instance in page.object_list
            ],

            "total": paginator.count,
            "page": page.number,
            "pages": paginator.num_pages,
        })

    # Удаление обработанного обращения

    if pk is None:
        return JsonResponse({
            "error": "Не указан идентификатор обращения"
        }, status=405)

    with transaction.atomic():
        instance = MissingArticle.objects.select_for_update().filter(
            pk=pk
        ).first()

        if instance is None:
            return JsonResponse({
                "error": "Обращение не найдено"
            }, status=404)

        old_data = missing_article_data(instance)

        instance.delete()

        write_journal(
            request,
            "delete",
            "missing_article",
            pk,
            {"before": old_data},
        )

        return JsonResponse({"success": True})

class ExpertTestMixin:
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    journal_action = "test"

    def finalize_response(self, request, response, *args, **kwargs):
        response = APIView.finalize_response(
            self,
            request,
            response,
            *args,
            **kwargs,
        )

        if request.user.is_authenticated:
            changes = {
                "status_code": response.status_code,
            }

            if response.status_code < 400:
                article = request.data.get("article")

                if isinstance(article, str):
                    changes["article"] = article

            write_journal(
                request,
                self.journal_action,
                "cross_selection",
                None,
                changes,
            )

        return response


class ExpertParseView(ExpertTestMixin, ParseView):
    journal_action = "test_parse"


class ExpertMatchView(ExpertTestMixin, MatchView):
    journal_action = "test_match"


@require_GET
@never_cache
def test_options_view(request):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)

    return JsonResponse(
        bearing_select_options()
    )

ACTION_LABELS = {
    "login": "Вход",
    "logout": "Выход",
    "create": "Добавление",
    "update": "Редактирование",
    "delete": "Удаление",
    "test_parse": "Проверка распознавания",
    "test_match": "Проверка подбора",
    "api_request": "API-запрос",
    "api_call": "API-запрос",
}


OBJECT_LABELS = {
    "expert": "Учётная запись",
    "bearing": "Подшипник",
    "standard_dimension": "Типоразмер",
    "designation_code": "Правило парсинга",
    "missing_article": "Отсутствующий артикул",
    "cross_selection": "Кросс-подбор",

    "manufacturers": "Производитель",
    "bearing-types": "Тип подшипника",
    "precision-classes": "Класс точности",
    "seal-types": "Тип уплотнения",
    "cage-types": "Тип сепаратора",
    "arrangements": "Схема установки",
    "preload-classes": "Класс преднатяга",
    "rolling-element-materials": "Материал тел качения",

    "api": "API",
}


def journal_data(instance):
    if instance.expert_id:
        actor = (
            instance.expert.full_name
            or instance.expert.login
        )

        source = "expert"

    elif instance.api_key_id:
        actor = instance.api_key.owner
        source = "api"

    else:
        actor = "Система"
        source = "system"

    return {
        "id": instance.pk,
        "actor": actor,
        "source": source,

        "action": instance.action,

        "action_label": ACTION_LABELS.get(
            instance.action,
            instance.action,
        ),

        "object_type": instance.object_type,

        "object_label": OBJECT_LABELS.get(
            instance.object_type,
            instance.object_type,
        ),

        "object_id": instance.object_id,
        "changes": instance.changes,
        "ip_address": instance.ip_address,

        "created_at": instance.created_at.isoformat(),
    }


@require_GET
@never_cache
def journal_view(request):
    if not request.user.is_authenticated:
        return JsonResponse({
            "error": "Требуется авторизация"
        }, status=401)

    queryset = JournalEntry.objects.select_related(
        "expert",
        "api_key",
    ).order_by(
        "-created_at",
        "-pk",
    )

    search = request.GET.get("search", "").strip()[:150]
    action = request.GET.get("action", "")
    source = request.GET.get("source", "")

    if search:
        condition = (
            Q(expert__login__icontains=search)
            | Q(expert__full_name__icontains=search)
            | Q(api_key__owner__icontains=search)
            | Q(action__icontains=search)
            | Q(object_type__icontains=search)
        )

        if (
            search.isascii()
            and search.isdigit()
            and len(search) <= 9
        ):
            condition |= Q(object_id=int(search))

        queryset = queryset.filter(condition)

    if action:
        queryset = queryset.filter(action=action)

    if source == "expert":
        queryset = queryset.filter(
            expert__isnull=False
        )

    elif source == "api":
        queryset = queryset.filter(
            expert__isnull=True,
            api_key__isnull=False,
        )

    elif source == "system":
        queryset = queryset.filter(
            expert__isnull=True,
            api_key__isnull=True,
        )

    elif source:
        return JsonResponse({
            "error": "Некорректный источник действия"
        }, status=400)

    paginator = Paginator(queryset, 50)

    page = paginator.get_page(
        request.GET.get("page", 1)
    )

    actions = JournalEntry.objects.order_by(
        "action"
    ).values_list(
        "action",
        flat=True,
    ).distinct()

    return JsonResponse({
        "items": [
            journal_data(instance)
            for instance in page.object_list
        ],

        "total": paginator.count,
        "page": page.number,
        "pages": paginator.num_pages,

        "actions": [
            {
                "value": value,
                "label": ACTION_LABELS.get(value, value),
            }
            for value in actions
        ],
    })