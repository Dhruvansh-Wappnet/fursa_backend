from __future__ import annotations

from collections import OrderedDict

from django.contrib import admin
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.urls import path
from django.utils.decorators import method_decorator
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.views.decorators.csrf import csrf_exempt

from .models import EmailTemplate


# Define category order as a constant to ensure consistency
CATEGORY_ORDER = [
    ("Contact Us", "fas fa-envelope", 1),
    ("Authentication", "fas fa-key", 2),
    ("Community", "fas fa-users", 3),
    ("Sponsor", "fas fa-hand-holding-usd", 4),
    ("Organization Profile", "fas fa-building", 5),
    ("Volunteer Opportunity", "fas fa-hands-helping", 6),
    ("Learn & Share Opportunity", "fas fa-graduation-cap", 7),
    ("Event", "fas fa-calendar-alt", 8),
    ("Ban/Unban", "fas fa-ban", 9),
    ("Scan Permission", "fas fa-qrcode", 10),
    ("Reminders & Notifications", "fas fa-bell", 11),
    ("Admin Notifications", "fas fa-cog", 12),
    ("Forsa Friend", "fas fa-user-friends", 13),
]


class EmailTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "subject", "language")
    list_filter = ("language",)
    search_fields = ("name", "subject", "content")
    readonly_fields = ("preview_link", "name", "language")
    list_per_page = 1000  # Show all templates on one page (disable pagination)

    fields = (
        "name",
        "language",
        "subject",
        "content",
        "preview_link",
    )

    def get_category(self, template_name):
        """Return the category of the email template based on its name."""
        name = template_name.lower()

        # Admin Notifications (Priority: Check this first to catch all admin-bound emails)
        if (
            "admin_notification" in name
            or "deletion_request_admin" in name
            or "new_sponsor_admin" in name
            or "forbidden_words_admin" in name
            or "forbidden_words_reply_admin" in name
            or "contact_us" in name
            or "admin_user_ban" in name
        ):
            return ("Admin Notifications", "fas fa-cog", 12)

        # Authentication
        if name in ["account_activation_email", "forgot_password"]:
            return ("Authentication", "fas fa-key", 2)

        # Community
        if any(word in name for word in ["forbidden_words", "contact_post_creator"]):
            return ("Community", "fas fa-users", 3)

        # Sponsor
        if "sponsor" in name:
            return ("Sponsor", "fas fa-hand-holding-usd", 4)

        # Organization Profile
        if "organization_profile" in name:
            return ("Organization Profile", "fas fa-building", 5)

        # Volunteer Opportunity
        if "volunteer" in name and "learn" not in name:
            return ("Volunteer Opportunity", "fas fa-hands-helping", 6)
        if "role_update" in name:
            return ("Volunteer Opportunity", "fas fa-hands-helping", 6)

        # Learn & Share
        if "learn_serve" in name or "learnserve" in name or "learn_share" in name:
            return ("Learn & Share Opportunity", "fas fa-graduation-cap", 7)

        # Event
        if "event" in name:
            return ("Event", "fas fa-calendar-alt", 8)

        # Ban/Unban
        if "ban" in name or "unban" in name:
            return ("Ban/Unban", "fas fa-ban", 9)

        # Scan Permission
        if "scan_permission" in name:
            return ("Scan Permission", "fas fa-qrcode", 10)

        # Reminders & Notifications
        if any(word in name for word in ["reminder", "day_of", "completion"]):
            return ("Reminders & Notifications", "fas fa-bell", 11)

        # Forsa Friend
        if "fursa_friend" in name or "forsa_friend" in name:
            return ("Forsa Friend", "fas fa-user-friends", 13)

        return ("Other", "fas fa-file", 99)

    def changelist_view(self, request, extra_context=None):
        """Override to add grouped templates to context."""
        # Get the response from the parent
        response = super().changelist_view(request, extra_context)

        # Only process if it's a TemplateResponse (not a redirect)
        if hasattr(response, "context_data"):
            cl = response.context_data["cl"]

            # Create ordered dict with all categories in predefined order
            grouped_templates = OrderedDict()
            for category, icon, order in CATEGORY_ORDER:
                grouped_templates[category] = {"order": order, "icon": icon, "templates": []}

            # Add templates to their respective categories
            for obj in cl.result_list:
                category, icon, order = self.get_category(obj.name)
                if category in grouped_templates:
                    grouped_templates[category]["templates"].append(obj)
                else:
                    # If category not found, add it to "Other"
                    if "Other" not in grouped_templates:
                        grouped_templates["Other"] = {
                            "order": 99,
                            "icon": "fas fa-file",
                            "templates": [],
                        }
                    grouped_templates["Other"]["templates"].append(obj)

            # Sort templates within each category: Name ASC, Language ASC (ar before en)
            for category_data in grouped_templates.values():
                category_data["templates"].sort(key=lambda x: (x.name, x.language))

            # Keep ALL categories (including empty ones) to maintain consistent order
            response.context_data["grouped_templates"] = grouped_templates
            # Always show grouped view
            response.context_data["show_grouped"] = True

        return response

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
        language = request.POST.get("language")
        html = render_to_string(
            "authentication/base.html",
            {
                "email_body": mark_safe(content),
                "language": language,
                "is_rtl": language == "ar",
            },
        )
        return HttpResponse(html)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    class Media:
        js = ("admin/js/email_template_preview.js", "admin/js/email_template_toggle.js")
        css = {"all": ("admin/css/email_template_grouped.css",)}


admin.site.register(EmailTemplate, EmailTemplateAdmin)
