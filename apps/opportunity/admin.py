from __future__ import annotations

from django.contrib import admin

from .models import LearnServeOpportunity
from .models import VolunteerOpportunity

# from .models import CertificateType
# from .models import Format
# from .models import OpportunityType

# Register your models here.
admin.site.register(VolunteerOpportunity)
admin.site.register(LearnServeOpportunity)
# admin.site.register(Format)
# admin.site.register(CertificateType)
# admin.site.register(OpportunityType)
