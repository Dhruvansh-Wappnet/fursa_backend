from __future__ import annotations

from django.http import HttpRequest
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe
from django.views.decorators.csrf import csrf_exempt


@csrf_exempt
def email_template_live_preview(request: HttpRequest):
    content = request.POST.get("content", "")

    html = render_to_string("authentication/base.html", {"email_body": mark_safe(content)})

    return JsonResponse({"html": html})
