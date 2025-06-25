from __future__ import annotations

from django import forms
from django.contrib import admin
from django.contrib.admin import SimpleListFilter
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.html import format_html
from django.utils.html import strip_tags

from .models import FursaFriend
from apps.authentication.models import CustomUser as User
from apps.authentication.tasks import send_email_task
from apps.email_template.models import EmailTemplate
from apps.email_template.utils import render_email_template_string
from apps.email_template.utils import render_email_template_with_base
from apps.notification.utils import create_notification_for_users


class VolunteerFilter(SimpleListFilter):
    title = "Volunteer Status"
    parameter_name = "volunteer_status"

    def lookups(self, request, model_admin):
        return (
            ("is_fursa_friend", "Is Fursa Friend"),
            ("not_fursa_friend", "Not Fursa Friend"),
        )

    def queryset(self, request, queryset):
        if self.value() == "is_fursa_friend":
            return queryset.filter(fursa_friend__isnull=False)
        if self.value() == "not_fursa_friend":
            return queryset.filter(fursa_friend__isnull=True)
        return queryset


class FursaFriendAdminForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show volunteers not already in FursaFriend
        already_added = FursaFriend.objects.values_list("user_id", flat=True)
        self.fields["user"].queryset = User.objects.filter(user_type="volunteer").exclude(
            id__in=already_added
        )

    class Meta:
        model = FursaFriend
        fields = ["user"]


@admin.register(FursaFriend)
class FursaFriendAdmin(admin.ModelAdmin):
    list_display = ("user", "added_by_display", "created_at", "actions_column")
    list_filter = ("created_at",)
    search_fields = ("user__email", "user__first_name", "user__last_name")
    readonly_fields = ("added_by_display", "created_at")
    actions = ["remove_from_fursa_friends"]
    form = FursaFriendAdminForm

    def actions_column(self, obj):
        return format_html(
            '<a class="button" href="{}">View Details</a>',
            reverse("admin:fursa_friend_fursafriend_change", args=[obj.id]),
        )

    actions_column.short_description = "Actions"

    def added_by_display(self, obj):
        if obj and obj.pk and obj.added_by:
            return obj.added_by.email
        # fallback for add form: get from request
        return format_html(
            '<span style="color: #888;"><b>{}</b></span>',
            getattr(self, "_current_admin_email", "-"),
        )

    added_by_display.short_description = "Added by"

    def get_readonly_fields(self, request, obj=None):
        self._current_admin_email = request.user.email
        return super().get_readonly_fields(request, obj)

    def get_fields(self, request, obj=None):
        # Only show 'user', 'added_by_display', 'created_at' and any other fields you want
        fields = ["user", "added_by_display", "created_at"]
        return fields

    def save_model(self, request, obj, form, change):
        is_new = not change
        if is_new:
            obj.added_by = request.user
        super().save_model(request, obj, form, change)

        # Only send notification/email when a new FursaFriend is created
        if is_new:
            # Notification
            title_en = "Welcome to Fursa Friends!"
            title_ar = "مرحبًا بك في أصدقاء فرصة!"
            message_en = f"You have been added to the Fursa Friends group by {request.user.get_full_name() or request.user.email}."
            message_ar = f"تمت إضافتك إلى مجموعة أصدقاء فرصة بواسطة {request.user.get_full_name() or request.user.email}."
            create_notification_for_users(
                title_en=title_en,
                title_ar=title_ar,
                message_en=message_en,
                message_ar=message_ar,
                user_ids=[obj.user.id],
            )

            # Email
            subject = title_en
            try:
                # Try to load dynamic template
                template = EmailTemplate.objects.get(name="fursa_friend_added", language="en")

                context = {
                    "user": obj.user,
                    "added_by": request.user,
                }

                subject = render_email_template_string(template.subject, context)
                html_message = render_email_template_with_base(template.content, context)
                plain_message = strip_tags(html_message)

            except EmailTemplate.DoesNotExist:
                # Fallback to static template
                subject = "You’ve been added as a friend on Fursa"
                html_message = render_to_string(
                    "emails/fursa_friend_added.html",
                    {"user": obj.user, "added_by": request.user},
                )
                plain_message = strip_tags(html_message)

            # Send the email using Celery
            send_email_task.delay(
                subject, plain_message, [obj.user.email], html_message=html_message
            )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user", "added_by")

    def remove_from_fursa_friends(self, request, queryset):
        queryset.delete()

    remove_from_fursa_friends.short_description = "Remove selected users from Fursa Friends"

    class Media:
        js = ("admin/js/fursa_friend_admin.js",)
