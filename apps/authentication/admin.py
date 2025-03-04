# from django.contrib import admin
# from .models import CustomUser, Interest, OTPVerification, TokenVerification, UserTypeApproval
# @admin.register(CustomUser)
# class CustomUserAdmin(admin.ModelAdmin):
#     list_display = ('email', 'username', 'user_type', 'is_active', 'is_staff')
#     search_fields = ('email', 'username')
#     list_filter = ('user_type', 'is_active', 'is_staff')
# @admin.register(Interest)
# class InterestAdmin(admin.ModelAdmin):
#     list_display = ('name',)
#     search_fields = ('name',)
# @admin.register(OTPVerification)
# class OTPVerificationAdmin(admin.ModelAdmin):
#     list_display = ('user', 'otp', 'created_at', 'is_verified')
#     search_fields = ('user__email', 'otp')
#     list_filter = ('is_verified', 'created_at')
# @admin.register(TokenVerification)
# class TokenVerificationAdmin(admin.ModelAdmin):
#     list_display = ('user', 'token', 'created_at', 'is_verified')
#     search_fields = ('user__email', 'token')
#     list_filter = ('is_verified', 'created_at')
# @admin.register(UserTypeApproval)
# class UserTypeApprovalAdmin(admin.ModelAdmin):
#     list_display = ('user_type', 'requires_approval')
#     search_fields = ('user_type',)
#     list_filter = ('requires_approval',)
from __future__ import annotations
