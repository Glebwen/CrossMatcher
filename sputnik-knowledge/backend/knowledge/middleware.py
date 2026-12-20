import logging
from time import perf_counter


logger = logging.getLogger("sputnik.api")


class ApiLoggingMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        if not request.path.startswith("/api/"):
            return self.get_response(request)

        started = perf_counter()

        response = self.get_response(request)

        duration = (perf_counter() - started) * 1000

        route = (
            request.resolver_match.route
            if request.resolver_match
            else "unresolved"
        )

        level = logging.INFO

        if response.status_code >= 500:
            level = logging.ERROR

        elif response.status_code >= 400:
            level = logging.WARNING

        logger.log(
            level,
            "%s /%s %s %.0fms",
            request.method,
            route,
            response.status_code,
            duration,
        )

        return response