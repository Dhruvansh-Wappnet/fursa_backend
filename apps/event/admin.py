# from __future__ import annotations
# from django.contrib import admin
# from .models import Application
# from .models import Event
# from .models import Image
# from .models import Opportunity
# from .models import VolunteerInstructions
# @admin.register(Event)
# class EventAdmin(admin.ModelAdmin):
#     list_display = (
#         "title",
#         "event_type",
#         "event_status",
#         "created_by",
#         "start_datetime",
#         "end_datetime",
#         "location",
#         "max_attendees",
#         "registration_deadline",
#     )
#     search_fields = ("title", "description", "event_type", "event_status")
#     list_filter = ("event_type", "event_status")
#     readonly_fields = ("created_by",)
#     filter_horizontal = ("tags", "sponsors")
#     def get_queryset(self, request):
#         # Limit the queryset to the events created by the logged-in user
#         queryset = super().get_queryset(request)
#         if request.user.is_authenticated:
#             return queryset.filter(created_by=request.user)
#         return queryset
# @admin.register(Opportunity)
# class OpportunityAdmin(admin.ModelAdmin):
#     list_display = (
#         "opportunity_title",
#         "organizer",
#         "event",
#         "volunteers_needed",
#         "volunteering_time",
#     )
#     list_filter = ("event", "organizer", "skills_required", "interests_required")
#     search_fields = ("opportunity_title", "organizer__name", "event__title")
#     filter_horizontal = ("skills_required", "interests_required", "opportunity_tags")
#     readonly_fields = ("id",)
#     fieldsets = (
#         (
#             None,
#             {
#                 "fields": (
#                     "event",
#                     "organizer",
#                     "opportunity_title",
#                     "opportunity_description",
#                 )
#             },
#         ),
#         (
#             "Requirements",
#             {
#                 "fields": (
#                     "skills_required",
#                     "interests_required",
#                     "volunteers_needed",
#                     "volunteering_time",
#                 )
#             },
#         ),
#         (
#             "Additional Info",
#             {"fields": ("instructions", "pre_plan", "causes", "opportunity_tags")},
#         ),
#     )
#     ordering = ("event", "organizer", "opportunity_title")
# @admin.register(Image)
# class ImageAdmin(admin.ModelAdmin):
#     list_display = ("id", "event", "opportunity", "image")
#     list_filter = ("event", "opportunity")
#     search_fields = ("event__title", "opportunity__opportunity_title")
#     readonly_fields = ("id",)
# @admin.register(Application)
# class ApplicationAdmin(admin.ModelAdmin):
#     list_display = (
#         "volunteer",
#         "event",
#         "application_status",
#         "applied_at",
#         "attendance_confirmed",
#     )
#     list_filter = (
#         "event",
#         "application_status",
#         "attendance_confirmed",
#         "is_announced",
#     )
#     search_fields = ("volunteer__user__email", "event__title")
#     readonly_fields = ("id", "applied_at")
#     fieldsets = (
#         (None, {"fields": ("volunteer", "event", "application_status")}),
#         (
#             "Additional Info",
#             {"fields": ("attendance_confirmed", "is_announced", "reminder_sent")},
#         ),
#     )
#     ordering = ("-applied_at", "event", "application_status")
# @admin.register(VolunteerInstructions)
# class VolunteerInstructionsAdmin(admin.ModelAdmin):
#     list_display = (
#         "opportunity",
#         "volunteer",
#         "role",
#         "whatsapp_group_link",
#         "whatsapp_number",
#     )
#     list_filter = ("opportunity", "role")
#     search_fields = ("volunteer__user__email", "role", "opportunity__opportunity_title")
#     readonly_fields = ("id",)
#     fieldsets = (
#         (None, {"fields": ("opportunity", "volunteer", "role")}),
#         (
#             "Details",
#             {
#                 "fields": (
#                     "volunteer_instructions",
#                     "whatsapp_group_link",
#                     "whatsapp_number",
#                 )
#             },
#         ),
#     )
#     ordering = ("opportunity", "role")
from __future__ import annotations
