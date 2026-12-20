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


@require_http_methods(["GET", "POST", "PUT", "DELETE"])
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

    if request.method in ("PUT", "DELETE") and pk is None:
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