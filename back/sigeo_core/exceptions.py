from rest_framework.exceptions import ErrorDetail, Throttled
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    if isinstance(exc, Throttled):
        exc.detail = ErrorDetail(
            "Limite de requisições excedido. Aguarde antes de tentar novamente.",
            code="throttled",
        )
    return exception_handler(exc, context)
