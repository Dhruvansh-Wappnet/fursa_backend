from __future__ import annotations

from rest_framework.response import Response


class CustomResponse(Response):
    def __init__(
        self,
        data=None,
        message_en="",
        message_ar="",
        status_code=200,
        meta=None,
        errors=None,
        *args,
        **kwargs,
    ):
        response_payload = {
            "status": "success" if status_code < 400 else "error",
            "code": status_code,
            "message_en": message_en,
            "message_ar": message_ar,
            "data": data,
            "meta": meta or {},
        }
        if errors:
            print("errors: ", errors)
            # Support bilingual errors if provided as a dict with 'en' and 'ar' keys
            if isinstance(errors, dict) and all(
                isinstance(val, dict) and "en" in val and "ar" in val
                for val in errors.values()
            ):
                response_payload["errors"] = errors
            else:
                # Wrap single-language errors in bilingual structure for compatibility
                response_payload["errors"] = {
                    key: {"en": val, "ar": val} for key, val in (errors or {}).items()
                }
        super().__init__(data=response_payload, status=status_code, *args, **kwargs)
