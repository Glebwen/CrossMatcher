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
)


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