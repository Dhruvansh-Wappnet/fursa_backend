from __future__ import annotations

from rest_framework import viewsets

from .models import Sponsor
from .models import Tag
from .serializers import SponsorSerializer
from .serializers import TagSerializer


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer


class SponsorViewSet(viewsets.ModelViewSet):
    queryset = Sponsor.objects.all()
    serializer_class = SponsorSerializer
