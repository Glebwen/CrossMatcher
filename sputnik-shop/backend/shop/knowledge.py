import logging
import requests

from django.conf import settings


logger = logging.getLogger("sputnik.integration")


class KnowledgeAPIError(Exception):

    def __init__(self, message, status_code=502, data=None):
        super().__init__(message)

        self.status_code = status_code

        self.data = data if data is not None else {
            "error": message
        }


class KnowledgeClient:

    def __init__(self):
        self.base_url = settings.KNOWLEDGE_API_URL.rstrip("/")
        self.api_key = settings.KNOWLEDGE_API_KEY
        self.timeout = settings.KNOWLEDGE_API_TIMEOUT


    def request(
        self,
        method,
        path,
        params=None,
        data=None,
    ):
        url = f"{self.base_url}/{path.strip('/')}/"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }

        try:

            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=data,
                timeout=self.timeout,
                allow_redirects=False,
            )

        except requests.exceptions.Timeout:

            logger.error(
                "Knowledge API timeout: %s %s",
                method,
                path,
            )

            raise KnowledgeAPIError(
                "Веб-сервис не ответил вовремя",
                status_code=504,
            )

        except requests.exceptions.RequestException:

            logger.error(
                "Knowledge API connection failed: %s %s",
                method,
                path,
            )

            raise KnowledgeAPIError(
                "Веб-сервис кросс-подбора недоступен",
                status_code=503,
            )


        if response.status_code in (401, 403):

            logger.error(
                "Knowledge API authorization failed: %s %s HTTP %s",
                method,
                path,
                response.status_code,
            )

            raise KnowledgeAPIError(
                "Ошибка авторизации Веб-сервиса",
                status_code=502,
            )


        if (
            300 <= response.status_code < 400
            or response.status_code >= 500
        ):

            logger.error(
                "Knowledge API server error: %s %s HTTP %s",
                method,
                path,
                response.status_code,
            )

            raise KnowledgeAPIError(
                "Ошибка Веб-сервиса кросс-подбора",
                status_code=502,
            )


        try:

            result = response.json()

        except ValueError:

            logger.error(
                "Knowledge API returned invalid JSON: %s %s",
                method,
                path,
            )

            raise KnowledgeAPIError(
                "Веб-сервис вернул некорректный ответ",
                status_code=502,
            )


        if not isinstance(result, (dict, list)):

            logger.error(
                "Knowledge API returned invalid response format: %s %s",
                method,
                path,
            )

            raise KnowledgeAPIError(
                "Некорректный формат ответа Веб-сервиса",
                status_code=502,
            )


        if response.status_code >= 400:

            logger.warning(
                "Knowledge API request rejected: %s %s HTTP %s",
                method,
                path,
                response.status_code,
            )

            raise KnowledgeAPIError(
                "Ошибка обработки запроса",
                status_code=response.status_code,
                data=result,
            )


        return result


    def parse(self, data):
        return self.request("POST", "parse", data=data)


    def match(self, data):
        return self.request("POST", "match", data=data)


    def bearings(self, params=None):
        return self.request("GET", "bearings", params=params)


    def bearing(self, bearing_id):
        return self.request("GET", f"bearings/{bearing_id}")


    def analogs(self, bearing_id):
        return self.request("GET", f"bearings/{bearing_id}/analogs")


    def references(self):
        return self.request("GET", "references")