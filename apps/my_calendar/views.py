from __future__ import annotations

from datetime import datetime
from datetime import timedelta
from urllib.parse import urlparse

from django.core.files.storage import default_storage
from django.db import models
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.organizationprofile.models import OrganizationProfile

from .models import MyCalendar
from .serializers import CalendarItemBaseSerializer
from .serializers import SimpleItemSerializer
from apps.base.response import CustomResponse
from apps.event.models import Event
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import VolunteerOpportunity


# --- UploadICSView ---
class UploadICSView(APIView):
    """
    API endpoint to upload an ICS file, save it to default storage, and return the file URL + webcal URL.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, *args, **kwargs):
        ics_file = request.FILES.get("ics_file")
        if not ics_file:
            return CustomResponse(
                data=None,
                message_en="No ICS file provided.",
                message_ar="لم يتم توفير ملف ICS.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Save the file to default storage (e.g., S3)
        file_path = default_storage.save(f"calendar_ics/{ics_file.name}", ics_file)
        file_url = default_storage.url(file_path)

        # Convert to webcal URL (by replacing https with webcal)
        webcal_url = None
        if file_url.startswith("https://"):
            parsed = urlparse(file_url)
            webcal_url = f"webcal://{parsed.netloc}{parsed.path}"
        else:
            # Fallback for other schemes
            webcal_url = file_url.replace("http://", "webcal://").replace(
                "https://", "webcal://"
            )

        return CustomResponse(
            data={"file_url": file_url, "webcal_url": webcal_url},
            message_en="ICS file uploaded successfully.",
            message_ar="تم رفع ملف ICS بنجاح.",
            status_code=status.HTTP_201_CREATED,
        )


class UserCalendarItemsView(APIView):
    """
    API view to get all items saved in a user's calendar and all items the user has registered for or created
    """

    permission_classes = [IsAuthenticated]

    def get_date_filter_by_range(self, time_range, specified_date=None):
        """
        Returns date range filters based on the specified time_range parameter

        Args:
            time_range: day, week, month, year
            specified_date: If provided, base calculations on this date; otherwise use today

        Returns:
            start_date, end_date tuple
        """
        today = specified_date if specified_date else timezone.now().date()

        if time_range == "day":
            # Filter for a specific day (today or specified)
            return today, today

        elif time_range == "week":
            # Start from Monday of current week
            start_of_week = today - timedelta(days=today.weekday())
            end_of_week = start_of_week + timedelta(days=6)  # Sunday
            return start_of_week, end_of_week

        elif time_range == "month":
            # Start from 1st day of current month
            start_of_month = today.replace(day=1)
            # Calculate end of month
            if today.month == 12:
                end_of_month = today.replace(day=31)
            else:
                next_month = today.replace(month=today.month + 1, day=1)
                end_of_month = next_month - timedelta(days=1)
            return start_of_month, end_of_month

        elif time_range == "year":
            # Start from 1st day of current year
            start_of_year = today.replace(month=1, day=1)
            end_of_year = today.replace(month=12, day=31)
            return start_of_year, end_of_year

        # Default: return None to indicate no time-based filter
        return None, None

    def validate_date(self, date_str):
        """
        Validate date string format
        """
        if not date_str:
            return None
        try:
            return datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return None

    def get(self, request):
        """
        Get all items related to a user:
        - Items saved in the user's calendar
        - Items the user has registered for
        - Items the user has created

        Query parameters:
        - item_type: Optional filter by 'volunteer_opportunity', 'learn_serve_opportunity', or 'event'
        - is_saved: Boolean (default True) - only applicable for saved items
        - title: Search by title (will search both title_en and title_ar)
        - time_range: 'day', 'week', 'month', 'year'
        - date: YYYY-MM-DD (used with time_range)
        - start_date: YYYY-MM-DD
        - end_date: YYYY-MM-DD
        """
        user = request.user
        item_type = request.query_params.get("item_type")  # Filter by item type
        is_saved = request.query_params.get("is_saved", "true").lower() == "true"
        title = request.query_params.get("search")  # Search in both title_en and title_ar
        time_range = request.query_params.get("time_range")  # 'day', 'week', 'month', 'year'
        date = request.query_params.get("date")
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")

        # Validate date parameters
        if date and not self.validate_date(date):
            return CustomResponse(
                message_en="Invalid date format. Use YYYY-MM-DD",
                message_ar="تنسيق التاريخ غير صالح. استخدم YYYY-MM-DD",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if start_date:
            start_date = self.validate_date(start_date)
            if not start_date:
                return CustomResponse(
                    message_en="Invalid start_date format. Use YYYY-MM-DD",
                    message_ar="تنسيق تاريخ البدء غير صالح. استخدم YYYY-MM-DD",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        if end_date:
            end_date = self.validate_date(end_date)
            if not end_date:
                return CustomResponse(
                    message_en="Invalid end_date format. Use YYYY-MM-DD",
                    message_ar="تنسيق تاريخ الانتهاء غير صالح. استخدم YYYY-MM-DD",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Process date-based filtering
        if time_range and not (start_date and end_date):
            # Use time_range to calculate start and end dates if explicit dates not provided
            specified_date = None
            if date:
                specified_date = self.validate_date(date)

            start_date, end_date = self.get_date_filter_by_range(time_range, specified_date)

        # Initialize empty result sets
        items_list = []

        # 1. Fetch saved items
        calendar_items = self._get_saved_items(
            user, item_type, is_saved, title, start_date, end_date
        )
        items_list.extend(calendar_items)

        # 2. Fetch registered items
        registered_items = self._get_registered_items(
            user, item_type, title, start_date, end_date
        )
        items_list.extend(registered_items)

        # 3. Fetch created items
        created_items = self._get_created_items(user, item_type, title, start_date, end_date)
        items_list.extend(created_items)

        # Serialize all items
        serializer = SimpleItemSerializer(items_list, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en="User items retrieved successfully",
            message_ar="تم استرجاع عناصر المستخدم بنجاح",
            status_code=status.HTTP_200_OK,
        )

    def _get_saved_items(
        self, user, item_type, is_saved, title=None, start_date=None, end_date=None
    ):
        """Get items saved to the user's calendar"""
        # Build the query for saved items
        calendar_items = MyCalendar.objects.filter(user=user, is_saved=is_saved)

        # Apply item_type filter if specified
        if item_type:
            if item_type == "volunteer_opportunity":
                calendar_items = calendar_items.filter(volunteer_opportunity__isnull=False)
            elif item_type == "learn_serve_opportunity":
                calendar_items = calendar_items.filter(learn_serve_opportunity__isnull=False)
            elif item_type == "event":
                calendar_items = calendar_items.filter(event__isnull=False)

        # Process items
        result = []
        for item in calendar_items:
            # Apply title filter
            title_match = True
            if title:
                if item.volunteer_opportunity:
                    opp = item.volunteer_opportunity
                    title_match = (
                        title.lower() in opp.title_en.lower()
                        or title.lower() in opp.title_ar.lower()
                    )
                elif item.learn_serve_opportunity:
                    opp = item.learn_serve_opportunity
                    title_match = (
                        title.lower() in opp.title_en.lower()
                        or title.lower() in opp.title_ar.lower()
                    )
                elif item.event:
                    ev = item.event
                    title_match = (
                        title.lower() in ev.title_en.lower()
                        or title.lower() in ev.title_ar.lower()
                    )

            # Apply date filters - Google Calendar style (any overlap)
            date_match = True
            if start_date or end_date:
                if item.volunteer_opportunity:
                    opp = item.volunteer_opportunity
                    if start_date and opp.end_date and opp.end_date < start_date:
                        date_match = False
                    if end_date and opp.start_date and opp.start_date > end_date:
                        date_match = False
                elif item.learn_serve_opportunity:
                    opp = item.learn_serve_opportunity
                    if start_date and opp.end_date and opp.end_date < start_date:
                        date_match = False
                    if end_date and opp.start_date and opp.start_date > end_date:
                        date_match = False
                elif item.event:
                    ev = item.event
                    if start_date and ev.end_date and ev.end_date < start_date:
                        date_match = False
                    if end_date and ev.start_date and ev.start_date > end_date:
                        date_match = False

            # Add item if it matches all filters
            if title_match and date_match:
                if item.volunteer_opportunity:
                    opp = item.volunteer_opportunity
                    opportunity_status = opp.status if hasattr(opp, "status") else None
                    serializer = CalendarItemBaseSerializer(
                        opp,
                        context={
                            "type": "Volunteer",
                            "status": "Saved",
                            "opportunity_status": opportunity_status,
                        },
                    )
                    serializer.calendar_id = item.id
                    result.append(serializer.data)
                elif item.learn_serve_opportunity:
                    opp = item.learn_serve_opportunity
                    opportunity_status = opp.status if hasattr(opp, "status") else None
                    serializer = CalendarItemBaseSerializer(
                        opp,
                        context={
                            "type": "Learn",
                            "status": "Saved",
                            "opportunity_status": opportunity_status,
                        },
                    )
                    serializer.calendar_id = item.id
                    result.append(serializer.data)
                elif item.event:
                    ev = item.event
                    event_status = ev.status if hasattr(ev, "status") else None
                    serializer = CalendarItemBaseSerializer(
                        ev,
                        context={
                            "type": "Event",
                            "status": "Saved",
                            "opportunity_status": event_status,
                        },
                    )
                    serializer.calendar_id = item.id
                    result.append(serializer.data)

        return result

    def _get_registered_items(
        self, user, item_type, title=None, start_date=None, end_date=None
    ):
        """Get items the user has registered for"""
        result = []

        # Get volunteer opportunities the user has registered for
        if item_type is None or item_type == "volunteer_opportunity":
            # Build base query
            opportunities = VolunteerOpportunity.objects.filter(
                registrations__user=user
            ).distinct()

            # Apply title filter
            if title:
                opportunities = opportunities.filter(
                    models.Q(title_en__icontains=title) | models.Q(title_ar__icontains=title)
                )

            # Apply date filters
            if start_date:
                opportunities = opportunities.filter(end_date__gte=start_date)
            if end_date:
                opportunities = opportunities.filter(start_date__lte=end_date)

            # Process each opportunity individually to get its status
            for opp in opportunities:
                opportunity_status = opp.status if hasattr(opp, "status") else None
                serializer = CalendarItemBaseSerializer(
                    opp,
                    context={
                        "type": "Volunteer",
                        "status": "Registered",
                        "opportunity_status": opportunity_status,
                    },
                )
                result.append(serializer.data)

        # Get learn & serve opportunities the user has registered for
        if item_type is None or item_type == "learn_serve_opportunity":
            # Build base query
            opportunities = LearnServeOpportunity.objects.filter(
                learn_serve_registrations__user=user
            ).distinct()

            # Apply title filter
            if title:
                opportunities = opportunities.filter(
                    models.Q(title_en__icontains=title) | models.Q(title_ar__icontains=title)
                )

            # Apply date filters
            if start_date:
                opportunities = opportunities.filter(end_date__gte=start_date)
            if end_date:
                opportunities = opportunities.filter(start_date__lte=end_date)

            # Process each opportunity individually to get its status
            for opp in opportunities:
                opportunity_status = opp.status if hasattr(opp, "status") else None
                serializer = CalendarItemBaseSerializer(
                    opp,
                    context={
                        "type": "Learn",
                        "status": "Registered",
                        "opportunity_status": opportunity_status,
                    },
                )
                result.append(serializer.data)

        # Get events the user has registered for
        if item_type is None or item_type == "event":
            # Build base query
            events = Event.objects.filter(event_registrations__user=user).distinct()

            # Apply title filter
            if title:
                events = events.filter(
                    models.Q(title_en__icontains=title) | models.Q(title_ar__icontains=title)
                )

            # Apply date filters
            if start_date:
                events = events.filter(end_date__gte=start_date)
            if end_date:
                events = events.filter(start_date__lte=end_date)

            # Process each event individually to get its status
            for event in events:
                event_status = event.status if hasattr(event, "status") else None
                serializer = CalendarItemBaseSerializer(
                    event,
                    context={
                        "type": "Event",
                        "status": "Registered",
                        "opportunity_status": event_status,
                    },
                )
                result.append(serializer.data)

        return result

    def _get_created_items(self, user, item_type, title=None, start_date=None, end_date=None):
        """Get items the user has created"""
        result = []

        # Get volunteer opportunities created by the user
        if item_type is None or item_type == "volunteer_opportunity":
            # Build base query
            opportunities = VolunteerOpportunity.objects.filter(created_by=user).distinct()

            # Apply title filter
            if title:
                opportunities = opportunities.filter(
                    models.Q(title_en__icontains=title) | models.Q(title_ar__icontains=title)
                )

            # Apply date filters (Google Calendar style)
            if start_date:
                opportunities = opportunities.filter(end_date__gte=start_date)
            if end_date:
                opportunities = opportunities.filter(start_date__lte=end_date)

            # Process each opportunity individually to get its status
            for opp in opportunities:
                opportunity_status = opp.status if hasattr(opp, "status") else None
                serializer = CalendarItemBaseSerializer(
                    opp,
                    context={
                        "type": "Volunteer",
                        "status": "Organized",
                        "opportunity_status": opportunity_status,
                    },
                )
                result.append(serializer.data)

        # Get learn & serve opportunities created by the user
        if item_type is None or item_type == "learn_serve_opportunity":
            # Build base query
            opportunities = LearnServeOpportunity.objects.filter(created_by=user).distinct()

            # Apply title filter
            if title:
                opportunities = opportunities.filter(
                    models.Q(title_en__icontains=title) | models.Q(title_ar__icontains=title)
                )

            # Apply date filters (Google Calendar style)
            if start_date:
                opportunities = opportunities.filter(end_date__gte=start_date)
            if end_date:
                opportunities = opportunities.filter(start_date__lte=end_date)

            # Process each opportunity individually to get its status
            for opp in opportunities:
                opportunity_status = opp.status if hasattr(opp, "status") else None
                serializer = CalendarItemBaseSerializer(
                    opp,
                    context={
                        "type": "Learn",
                        "status": "Organized",
                        "opportunity_status": opportunity_status,
                    },
                )
                result.append(serializer.data)

        # Get events created by the user's organization
        if item_type is None or item_type == "event":
            try:
                organization = OrganizationProfile.objects.get(user=user)

                # Build base query
                events = Event.objects.filter(created_by=organization).distinct()

                # Apply title filter
                if title:
                    events = events.filter(
                        models.Q(title_en__icontains=title)
                        | models.Q(title_ar__icontains=title)
                    )

                # Apply date filters (Google Calendar style)
                if start_date:
                    events = events.filter(end_date__gte=start_date)
                if end_date:
                    events = events.filter(start_date__lte=end_date)

                # Process each event individually to get its status
                for event in events:
                    event_status = event.status if hasattr(event, "status") else None
                    serializer = CalendarItemBaseSerializer(
                        event,
                        context={
                            "type": "Event",
                            "status": "Organized",
                            "opportunity_status": event_status,
                        },
                    )
                    result.append(serializer.data)
            except OrganizationProfile.DoesNotExist:
                pass

        return result
