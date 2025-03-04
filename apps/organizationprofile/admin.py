# from django.contrib import admin
# from .models import OrganizationProfile, OrganizationDocument
# @admin.register(OrganizationProfile)
# class OrganizationProfileAdmin(admin.ModelAdmin):
#     list_display = ('user', 'company_name', 'organizer_type', 'registration_type', 'organization_status')
#     search_fields = ('user__email', 'company_name')
#     list_filter = ('organizer_type', 'registration_type', 'organization_status')
# @admin.register(OrganizationDocument)
# class OrganizationDocumentAdmin(admin.ModelAdmin):
#     list_display = ('organizer_profile', 'document', 'uploaded_at')
#     search_fields = ('organizer_profile__company_name',)
#     list_filter = ('uploaded_at',)
# # Register your models here.
from __future__ import annotations
