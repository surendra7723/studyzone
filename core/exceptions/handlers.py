from rest_framework.views import exception_handler


def _get_error_message(data):
    if isinstance(data, dict):
        detail = data.get("detail")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, (list, tuple)):
            detail_messages = [message for message in detail if isinstance(message, str)]
            if detail_messages:
                return " ".join(detail_messages)

        messages = []
        for field, errors in data.items():
            if field == "detail":
                continue
            field_errors = errors if isinstance(errors, (list, tuple)) else [errors]
            messages.extend(
                f"{field}: {error}"
                for error in field_errors
                if isinstance(error, str)
            )
        if messages:
            return " ".join(messages)
    elif isinstance(data, (list, tuple)):
        messages = [str(error) for error in data if isinstance(error, str)]
        if messages:
            return " ".join(messages)
    elif isinstance(data, str):
        return data

    return "The request could not be processed."


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        errors = response.data
        payload = dict(errors) if isinstance(errors, dict) else {}
        payload.update({
            "success": False,
            "message": _get_error_message(errors),
            "errors": errors,
        })
        response.data = payload
    return response
