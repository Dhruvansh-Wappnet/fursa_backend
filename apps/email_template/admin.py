from __future__ import annotations

from django.contrib import admin
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.urls import path
from django.utils.decorators import method_decorator
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.views.decorators.csrf import csrf_exempt

from .models import EmailTemplate


class EmailTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "subject", "language")
    list_filter = ("language",)
    search_fields = ("name", "subject", "content")
    readonly_fields = ("preview_link", "name", "language")

    fields = (
        "name",
        "language",
        "subject",
        "content",
        "preview_link",
    )

    def preview_link(self, obj):
        return format_html(
            '<button type="button" class="button" id="live-preview-button" style="margin-left:10px;">Preview</button>'
        )

    preview_link.short_description = "Live Preview"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "live-preview/",
                self.admin_site.admin_view(self.live_preview_view),
                name="admin_email_template_live_preview",
            ),
        ]
        return custom_urls + urls

    @method_decorator(csrf_exempt)
    def live_preview_view(self, request):
        content = request.POST.get("content", "")
        html = render_to_string("authentication/base.html", {"email_body": mark_safe(content)})
        return HttpResponse(html)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    class Media:
        js = ("admin/js/email_template_preview.js",)


admin.site.register(EmailTemplate, EmailTemplateAdmin)
