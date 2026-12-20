import hashlib

from rest_framework.authentication import (
    BaseAuthentication,
    get_authorization_header,
)
from rest_framework.exceptions import AuthenticationFailed

from .models import ApiKey


def hash_api_key(key):
    return hashlib.sha256(
        key.encode("utf-8")
    ).hexdigest()


class ApiClient:
    is_authenticated = True
    is_anonymous = False

    def __init__(self, api_key):
        self.api_key = api_key
        self.owner = api_key.owner

    def __str__(self):
        return self.owner


class ApiKeyAuthentication(BaseAuthentication):

    def authenticate(self, request):

        header = get_authorization_header(request).split()

        if not header:
            return None

        if (
            len(header) != 2
            or header[0].lower() != b"bearer"
        ):
            raise AuthenticationFailed(
                "Некорректный заголовок авторизации"
            )

        try:
            key = header[1].decode("ascii")
        except UnicodeDecodeError:
            raise AuthenticationFailed(
                "Некорректный API-ключ"
            )

        if len(key) > 128:
            raise AuthenticationFailed(
                "Некорректный API-ключ"
            )

        api_key = ApiKey.objects.filter(
            key_hash=hash_api_key(key),
            is_active=True,
        ).first()

        if api_key is None:
            raise AuthenticationFailed(
                "Недействительный API-ключ"
            )

        return ApiClient(api_key), api_key

    def authenticate_header(self, request):
        return "Bearer"