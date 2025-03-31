from __future__ import annotations

from django.contrib import admin

from .models import ChoiceType
from .models import MasterChoice

# Register your models here.

admin.site.register(ChoiceType)
admin.site.register(MasterChoice)
