from __future__ import annotations

from django.contrib import admin

from .models import LearnServeOpportunity
from .models import VolunteerOpportunity

# Register your models here.
# admin.site.register(Opportunity)
admin.site.register(VolunteerOpportunity)
admin.site.register(LearnServeOpportunity)
