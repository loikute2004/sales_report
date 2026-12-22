from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None and response.status_code == 409:
        detail = getattr(exc, "detail", "Xung đột trạng thái ticket.")
        response.data = {
            "detail": str(detail),
            "code": getattr(detail, "code", getattr(exc, "default_code", "conflict")),
        }
    return response
