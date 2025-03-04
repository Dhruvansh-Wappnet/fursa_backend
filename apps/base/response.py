from __future__ import annotations

from rest_framework.response import Response


class CustomResponse(Response):
    def __init__(
        self, data=None, message="", status_code=200, meta=None, errors=None, *args, **kwargs
    ):
        response_payload = {
            "status": "success" if status_code < 400 else "error",
            "code": status_code,
            "message": message,
            "data": data,
            "meta": meta or {},
        }
        if errors:
            response_payload["errors"] = errors
        super().__init__(data=response_payload, status=status_code, *args, **kwargs)
