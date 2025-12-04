from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from apps.opportunity.constants import OpportunityStatusChoices


class SimpleItemSerializer(serializers.Serializer):
    """
    Serializer for simplified calendar items, opportunities and events
    """

    id = serializers.CharField(read_only=True)
    title_en = serializers.CharField(read_only=True)
    title_ar = serializers.CharField(read_only=True)
    start_date = serializers.DateField(format="%Y-%m-%d", read_only=True)
    end_date = serializers.DateField(format="%Y-%m-%d", read_only=True)
    start_time = serializers.TimeField(format="%H:%M:%S", read_only=True)
    end_time = serializers.TimeField(format="%H:%M:%S", read_only=True)
    type_en = serializers.CharField(read_only=True)
    type_ar = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    item_id = serializers.IntegerField(read_only=True)
    opportunity_status = serializers.CharField(read_only=True)

    def get_opportunity_status(self, obj):
        """Calculate the status based on dates"""
        today = timezone.now().date()

        start_date = obj.get("start_date")
        end_date = obj.get("end_date")

        if not start_date or not end_date:
            return "unknown"

        if start_date > today:
            return OpportunityStatusChoices.UPCOMING
        elif end_date < today:
            return OpportunityStatusChoices.COMPLETED
        else:
            return OpportunityStatusChoices.INPROGRESS


class CalendarItemBaseSerializer(serializers.Serializer):
    """
    Base serializer for calendar items that converts objects to the simplified format
    """

    def to_representation(self, instance):
        """Convert the instance to our simplified calendar item format"""
        item_type = self.context.get("type", "")
        item_status = self.context.get("status", "")

        # Set the specific type values based on the item type
        type_en = item_type
        type_ar = item_type

        if item_type == "Volunteer":
            type_en = "Opportunity"
            type_ar = "فرصة"
        elif (
            item_type == "Learn"
            and hasattr(instance, "_learning_type")
            and instance._learning_type
        ):
            # For Learn & Serve opportunities, use the specific learning type
            type_en = getattr(instance._learning_type, "value_en", "Learn & Serve Opportunity")
            type_ar = getattr(instance._learning_type, "value_ar", "فرصة تعلم وخدمة")
        elif item_type == "Event" and hasattr(instance, "event_type") and instance.event_type:
            # For Events, use the specific event type
            type_en = getattr(instance.event_type, "value_en", "Event")
            type_ar = getattr(instance.event_type, "value_ar", "فعالية")

        # Basic calendar item data
        result = {
            "id": getattr(instance, "id", None),
            "title_en": getattr(instance, "title_en", ""),
            "title_ar": getattr(instance, "title_ar", ""),
            "start_date": getattr(instance, "start_date", None),
            "end_date": getattr(instance, "end_date", None),
            "start_time": getattr(instance, "start_time", None),
            "end_time": getattr(instance, "end_time", None),
            "type_en": type_en,
            "type_ar": type_ar,
            "status": item_status,
            "item_id": getattr(instance, "id", None),
        }

        # Add calendar_id if available
        if hasattr(self, "calendar_id"):
            result["id"] = self.calendar_id

        # Determine opportunity status
        opportunity_status = self.context.get("opportunity_status")
        if opportunity_status is not None:
            # Use existing status from context if provided
            result["opportunity_status"] = opportunity_status
        elif hasattr(instance, "status"):
            # Use instance's status if it exists
            result["opportunity_status"] = instance.status
        else:
            # Calculate status based on dates
            result["opportunity_status"] = self._get_item_status(instance)

        return result

    def _get_item_status(self, instance):
        """Determine if an item is upcoming, ongoing, or completed"""
        today = timezone.now().date()

        if (
            getattr(instance, "start_date", None)
            and getattr(instance, "start_date", None) > today
        ):
            return OpportunityStatusChoices.UPCOMING

        if getattr(instance, "end_date", None) and getattr(instance, "end_date", None) < today:
            return OpportunityStatusChoices.COMPLETED

        return OpportunityStatusChoices.INPROGRESS
