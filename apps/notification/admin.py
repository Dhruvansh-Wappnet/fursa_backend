from __future__ import annotations

from django.contrib import admin

from .models import Notification
from .models import UserNotification

admin.site.register(Notification)
admin.site.register(UserNotification)
# Register your models here.
