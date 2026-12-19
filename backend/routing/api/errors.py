from typing import Any

from rest_framework import status
from rest_framework.exceptions import ErrorDetail, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from routing.providers.errors import NoRouteError, ProviderError


def error_response(exc: Exception, context: dict) -> Response | None:
    if isinstance(exc, NoRouteError):
        body = _body("no_route", str(exc), None)
        return Response(body, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    if isinstance(exc, ProviderError):
        body = _body("upstream_failed", str(exc), None)
        return Response(body, status=status.HTTP_502_BAD_GATEWAY)
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, ValidationError):
        field, detail = _first_error(exc.detail)
        response.data = _body(detail.code, str(detail), field)
    else:
        response.data = _body(exc.detail.code, str(exc.detail), None)
    return response


def _body(code: str, message: str, field: str | None) -> dict:
    return {"error": {"code": code, "message": message, "field": field}}


def _first_error(detail: Any, path: tuple[str, ...] = ()) -> tuple[str | None, ErrorDetail]:
    if isinstance(detail, dict):
        name, nested = next(iter(detail.items()))
        return _first_error(nested, path if name == "non_field_errors" else (*path, name))
    if isinstance(detail, list):
        return _first_error(detail[0], path)
    return (".".join(path) or None, detail)
