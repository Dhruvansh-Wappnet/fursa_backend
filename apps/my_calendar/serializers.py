from __future__ import annotations

from datetime import date
from datetime import datetime

from rest_framework import serializers

from apps.event.models import Event
from apps.event.serializers import EventSerializer
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import VolunteerOpportunity
from apps.opportunity.serializers import LearnServeOpportunitySerializer
from apps.opportunity.serializers import VolunteerOpportunitySerializer


class SimpleCalendarItemSerializer(serializers.Serializer):
    """
    A simplified serializer that only includes essential calendar fields
    """

    id = serializers.CharField(read_only=True)
    title_en = serializers.CharField(read_only=True)
    title_ar = serializers.CharField(read_only=True)
    start_date = serializers.DateField(read_only=True)
    end_date = serializers.DateField(read_only=True)
    start_time = serializers.TimeField(read_only=True)
    end_time = serializers.TimeField(read_only=True)
    type = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    item_id = serializers.SerializerMethodField()
    opportunity_status = serializers.SerializerMethodField()

    def get_type(self, obj):
        """
        Returns only the event type without the word 'opportunity'
        """
        item_type = obj.get("item_type")
        if item_type == "volunteer_opportunity":
            return "Volunteer"
        elif item_type == "learn_serve_opportunity":
            return "Learn"
        elif item_type == "event":
            return "Event"
        return item_type

    def get_item_id(self, obj):
        """
        Returns the actual ID of the item (volunteer opportunity, learn/serve opportunity, or event)
        """
        return obj.get("id")

    def get_opportunity_status(self, obj):
        """
        Returns the status of the opportunity or event
        """
        item_type = obj.get("item_type")

        # Only volunteer and learn opportunities have opportunity_status
        if item_type in ["volunteer_opportunity", "learn_serve_opportunity"]:
            return obj.get("opportunity_status")

        return None

    def get_status(self, obj):
        """
        Determine if the user is an organizer or participant
        Simplified to just "Registered" or "Organized"
        """
        user = self.context.get("request").user if self.context.get("request") else None
        if not user:
            return None

        item_type = obj.get("item_type")
        item_id = obj.get("id")
        created_by = obj.get("created_by")

        # If user created this item, they're an organizer
        if created_by and str(created_by) == str(user.id):
            return "Organized"

        # Check if user is registered (participant)
        is_registered = False
        if item_type == "volunteer_opportunity":
            is_registered = VolunteerOpportunity.objects.filter(
                id=item_id, registrations__user=user
            ).exists()
        elif item_type == "learn_serve_opportunity":
            is_registered = LearnServeOpportunity.objects.filter(
                id=item_id, learn_serve_registrations__user=user
            ).exists()
        elif item_type == "event":
            is_registered = Event.objects.filter(
                id=item_id, event_registrations__user=user
            ).exists()

        if is_registered:
            return "Registered"

        return None


class CalendarItemSerializer(serializers.Serializer):
    """
    A generic serializer for calendar items that includes common fields needed for calendar display
    """

    id = serializers.CharField(read_only=True)
    title = serializers.SerializerMethodField()
    start_date = serializers.DateField(read_only=True)
    end_date = serializers.DateField(read_only=True)
    start_time = serializers.TimeField(read_only=True)
    end_time = serializers.TimeField(read_only=True)
    item_type = serializers.CharField(read_only=True)
    description = serializers.SerializerMethodField(read_only=True)
    location = serializers.SerializerMethodField(read_only=True)
    coordinates = serializers.SerializerMethodField(read_only=True)
    status = serializers.SerializerMethodField(read_only=True)
    is_registered = serializers.SerializerMethodField(read_only=True)

    def get_title(self, obj):
        # Get title based on user's language preference (default to English)
        user = self.context.get("request").user if self.context.get("request") else None
        lang_preference = getattr(user, "primary_language", "en") if user else "en"

        if lang_preference == "ar":
            return obj.get("title_ar") or obj.get("title_en")
        return obj.get("title_en") or obj.get("title_ar")

    def get_description(self, obj):
        # Get description based on user's language preference
        user = self.context.get("request").user if self.context.get("request") else None
        lang_preference = getattr(user, "primary_language", "en") if user else "en"

        if lang_preference == "ar":
            return obj.get("description_ar") or obj.get("description_en")
        return obj.get("description_en") or obj.get("description_ar")

    def get_location(self, obj):
        # Return location info if available
        return (
            {"latitude": obj.get("latitude"), "longitude": obj.get("longitude")}
            if obj.get("latitude") and obj.get("longitude")
            else None
        )

    def get_coordinates(self, obj):
        # For map display, return a tuple of coordinates if available
        lat = obj.get("latitude")
        lng = obj.get("longitude")
        if lat and lng:
            return [float(lat), float(lng)]
        return None

    def get_status(self, obj):
        # Return the status of the item
        if (
            obj.get("item_type") == "volunteer_opportunity"
            or obj.get("item_type") == "learn_serve_opportunity"
        ):
            return obj.get("opportunity_status")
        return None

    def get_is_registered(self, obj):
        # Check if the current user is registered for this item
        user = self.context.get("request").user if self.context.get("request") else None
        if not user:
            return False

        item_type = obj.get("item_type")
        item_id = obj.get("id")

        if item_type == "volunteer_opportunity":
            return VolunteerOpportunity.objects.filter(
                id=item_id, registrations__user=user
            ).exists()
        elif item_type == "learn_serve_opportunity":
            return LearnServeOpportunity.objects.filter(
                id=item_id, learn_serve_registrations__user=user
            ).exists()
        elif item_type == "event":
            return Event.objects.filter(id=item_id, event_registrations__user=user).exists()

        return False


class CalendarSerializer(serializers.Serializer):
    """
    Serializer for fetching calendar items (opportunities and events)
    based on user type and filters
    """

    volunteer_opportunities = VolunteerOpportunitySerializer(many=True, read_only=True)
    learn_serve_opportunities = LearnServeOpportunitySerializer(many=True, read_only=True)
    events = EventSerializer(many=True, read_only=True)
    calendar_items = serializers.SerializerMethodField()
    grouped_by_date = serializers.SerializerMethodField()
    simple_items = serializers.SerializerMethodField()

    def get_calendar_items(self, obj):
        """
        Combines all opportunity types and events into a single list of calendar items
        with a consistent format for frontend calendar display
        """
        items = []
        request = self.context.get("request")

        # Add volunteer opportunities
        for opp in obj.get("volunteer_opportunities", []):
            item_data = {
                "id": opp.id,
                "title_en": opp.title_en,
                "title_ar": opp.title_ar,
                "description_en": opp.description_en,
                "description_ar": opp.description_ar,
                "start_date": opp.start_date,
                "end_date": opp.end_date,
                "start_time": opp.start_time,
                "end_time": opp.end_time,
                "item_type": "volunteer_opportunity",
                "opportunity_status": opp.opportunity_status,
                "latitude": opp.latitude,
                "longitude": opp.longitude,
                "created_by": opp.created_by.id if opp.created_by else None,
                "is_calendar": opp.is_calendar,
            }
            items.append(item_data)

        # Add learn & serve opportunities
        for opp in obj.get("learn_serve_opportunities", []):
            item_data = {
                "id": opp.id,
                "title_en": opp.title_en,
                "title_ar": opp.title_ar,
                "description_en": opp.description_en,
                "description_ar": opp.description_ar,
                "start_date": opp.start_date,
                "end_date": opp.end_date,
                "start_time": opp.start_time,
                "end_time": opp.end_time,
                "item_type": "learn_serve_opportunity",
                "opportunity_status": opp.opportunity_status,
                "latitude": opp.latitude,
                "longitude": opp.longitude,
                "created_by": opp.created_by.id if opp.created_by else None,
                "is_calendar": opp.is_calendar,
            }
            items.append(item_data)

        # Add events
        for event in obj.get("events", []):
            item_data = {
                "id": event.id,
                "title_en": event.title_en,
                "title_ar": event.title_ar,
                "description_en": event.description_en,
                "description_ar": event.description_ar,
                "start_date": event.start_date,
                "end_date": event.end_date,
                "start_time": event.start_time,
                "end_time": event.end_time,
                "item_type": "event",
                "latitude": event.latitude,
                "longitude": event.longitude,
                "created_by": event.created_by.id if event.created_by else None,
                # No is_calendar field in Event model yet, default to True
                "is_calendar": getattr(event, "is_calendar", True),
            }
            items.append(item_data)

        # Sort items by start date
        items.sort(key=lambda x: x["start_date"])

        return CalendarItemSerializer(items, many=True, context={"request": request}).data

    def get_simple_items(self, obj):
        """
        Returns a simplified list of calendar items with minimal information
        """
        items = []
        request = self.context.get("request")

        # Get the same items as calendar_items
        for opp in obj.get("volunteer_opportunities", []):
            item_data = {
                "id": opp.id,
                "title_en": opp.title_en,
                "title_ar": opp.title_ar,
                "start_date": opp.start_date,
                "end_date": opp.end_date,
                "start_time": opp.start_time,
                "end_time": opp.end_time,
                "item_type": "volunteer_opportunity",
                "created_by": opp.created_by.id if opp.created_by else None,
                "opportunity_status": opp.opportunity_status,
            }
            items.append(item_data)

        for opp in obj.get("learn_serve_opportunities", []):
            item_data = {
                "id": opp.id,
                "title_en": opp.title_en,
                "title_ar": opp.title_ar,
                "start_date": opp.start_date,
                "end_date": opp.end_date,
                "start_time": opp.start_time,
                "end_time": opp.end_time,
                "item_type": "learn_serve_opportunity",
                "created_by": opp.created_by.id if opp.created_by else None,
                "opportunity_status": opp.opportunity_status,
            }
            items.append(item_data)

        for event in obj.get("events", []):
            item_data = {
                "id": event.id,
                "title_en": event.title_en,
                "title_ar": event.title_ar,
                "start_date": event.start_date,
                "end_date": event.end_date,
                "start_time": event.start_time,
                "end_time": event.end_time,
                "item_type": "event",
                "created_by": event.created_by.id if event.created_by else None,
            }
            items.append(item_data)

        # Sort items by start date
        items.sort(key=lambda x: x["start_date"])

        return SimpleCalendarItemSerializer(
            items, many=True, context={"request": request}
        ).data

    def get_grouped_by_date(self, obj):
        """
        Group calendar items by date for easy display in day/week/month views
        """
        request = self.context.get("request")  # noqa
        calendar_items = self.get_calendar_items(obj)

        # Group by date
        grouped = {}

        for item in calendar_items:
            # Convert string dates to date objects if needed
            if isinstance(item["start_date"], str):
                start_date = datetime.strptime(item["start_date"], "%Y-%m-%d").date()
            elif isinstance(item["start_date"], date):
                start_date = item["start_date"]
            else:
                continue  # Skip if date format is invalid

            date_str = start_date.strftime("%Y-%m-%d")

            if date_str not in grouped:
                grouped[date_str] = []

            grouped[date_str].append(item)

        # Sort each day's items by start time
        for date_str, items in grouped.items():
            items.sort(key=lambda x: x["start_time"] if x["start_time"] else "23:59:59")

        return grouped
