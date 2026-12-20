from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .knowledge import (
    KnowledgeClient,
    KnowledgeAPIError,
)


def knowledge_response(method, *args, **kwargs):
    try:
        result = method(*args, **kwargs)

        return Response(result)

    except KnowledgeAPIError as exc:
        return Response(
            exc.data,
            status=exc.status_code,
        )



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



@api_view(["POST"])
@permission_classes([AllowAny])
def match_view(request):
    if not isinstance(request.data, dict):
        return Response({
            "error": "Некорректные данные запроса"
        }, status=400)

    client = KnowledgeClient()

    return knowledge_response(
        client.match,
        request.data,
    )



@api_view(["GET"])
@permission_classes([AllowAny])
def references_view(request):
    client = KnowledgeClient()

    return knowledge_response(
        client.references
    )