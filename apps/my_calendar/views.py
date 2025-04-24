from __future__ import annotations

from datetime import datetime
from datetime import timedelta

from django.db import models
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .models import MyCalendar
from .serializers import CalendarSerializer
from .serializers import MyCalendarSerializer
from apps.authentication.constants import UserType
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.event.models import Event
from apps.opportunity.models import LearnServeOpportunity
from apps.opportunity.models import VolunteerOpportunity
from apps.organizationprofile.models import OrganizationProfile


class CalendarItemsView(APIView):
    """
    API view that returns calendar items (opportunities and events) based on the logged-in user's type.
    For volunteer users, returns items they've registered for or created.
    For organization users, returns items created by their organization.
    All items must have is_calendar=True to be included.

    Supports filtering by:
    - time_range: day, week, month, year
    - start_date: YYYY-MM-DD
    - end_date: YYYY-MM-DD
    - item_type: volunteer, learn, event
    - paginate: true/false
    """

    permission_classes = [IsAuthenticated]
    pagination_class = CustomPagination

    def get_paginator(self):
        """
        Return an instance of the pagination class.
        """
        return self.pagination_class()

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
        user = request.user

        # Get query parameters for filtering
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        item_type = request.query_params.get("item_type")  # 'volunteer', 'learn', 'event'
        time_range = request.query_params.get("time_range")  # 'day', 'week', 'month', 'year'
        date = request.query_params.get("date")
        title = request.query_params.get("title")  # Search in both title_en and title_ar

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

        # Initialize empty querysets
        volunteer_opportunities = VolunteerOpportunity.objects.none()
        learn_opportunities = LearnServeOpportunity.objects.none()
        events = Event.objects.none()

        # Base filters for opportunities with is_calendar=True
        volunteer_filter = models.Q(is_calendar=True)  # Include calendar items only
        learn_filter = models.Q(is_calendar=True)  # Include calendar items only
        event_filter = models.Q()  # Events are always included

        # Apply title search if provided
        if title:
            volunteer_filter &= models.Q(title_en__icontains=title) | models.Q(
                title_ar__icontains=title
            )
            learn_filter &= models.Q(title_en__icontains=title) | models.Q(
                title_ar__icontains=title
            )
            event_filter &= models.Q(title_en__icontains=title) | models.Q(
                title_ar__icontains=title
            )

        # Apply date filters if provided
        if start_date:
            volunteer_filter &= models.Q(start_date__gte=start_date)
            learn_filter &= models.Q(start_date__gte=start_date)
            event_filter &= models.Q(start_date__gte=start_date)

        if end_date:
            volunteer_filter &= models.Q(end_date__lte=end_date)
            learn_filter &= models.Q(end_date__lte=end_date)
            event_filter &= models.Q(end_date__lte=end_date)

        # Filter items based on user type
        if user.user_type == UserType.VOLUNTEERS:
            # For volunteers, get opportunities/events they've registered for or created
            if item_type is None or item_type == "volunteer":
                volunteer_opportunities = VolunteerOpportunity.objects.filter(
                    volunteer_filter,
                    models.Q(created_by=user) | models.Q(registrations__user=user),
                ).distinct()

            if item_type is None or item_type == "learn":
                learn_opportunities = LearnServeOpportunity.objects.filter(
                    learn_filter,
                    models.Q(created_by=user) | models.Q(learn_serve_registrations__user=user),
                ).distinct()

            if item_type is None or item_type == "event":
                events = Event.objects.filter(
                    event_filter, event_registrations__user=user
                ).distinct()

        elif user.user_type == UserType.ORGANIZATIONS:
            # For organizations, get opportunities/events created by this organization
            try:
                organization = OrganizationProfile.objects.get(user=user)

                if item_type is None or item_type == "volunteer":
                    # Get volunteer opportunities created by this organization
                    volunteer_opportunities = VolunteerOpportunity.objects.filter(
                        volunteer_filter, created_by=user
                    ).distinct()

                if item_type is None or item_type == "learn":
                    # Get learn & serve opportunities created by this organization
                    learn_opportunities = LearnServeOpportunity.objects.filter(
                        learn_filter, created_by=user
                    ).distinct()

                if item_type is None or item_type == "event":
                    # Get events created by this organization
                    events = Event.objects.filter(
                        event_filter, created_by=organization
                    ).distinct()
            except OrganizationProfile.DoesNotExist:
                return CustomResponse(
                    message_en="Organization profile not found",
                    message_ar="لم يتم العثور على ملف تعريف المنظمة",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

        # Combine all calendar items for pagination
        serialized_data = {
            "volunteer_opportunities": volunteer_opportunities,
            "learn_serve_opportunities": learn_opportunities,
            "events": events,
        }

        # Create context with request for the serializer
        context = {"request": request}

        # Apply pagination if items exist and pagination is requested
        paginator = self.get_paginator()

        # Apply pagination to calendar_items after serialization
        serializer = CalendarSerializer(serialized_data, context=context)

        # Check if we should paginate the combined calendar_items
        paginate = request.query_params.get("paginate", "true").lower() == "true"

        # Return simplified format
        simple_format = request.query_params.get("simple", "true").lower() == "true"

        if paginate:
            try:
                # Get serialized data first to have the right items
                serialized = serializer.data

                # Extract items to paginate based on requested format
                items_to_paginate = (
                    serialized.get("simple_items", [])
                    if simple_format
                    else serialized.get("calendar_items", [])
                )

                # Paginate the items
                page = paginator.paginate_queryset(items_to_paginate, request, view=self)

                if page is not None:
                    # Return paginated response
                    return paginator.get_paginated_response(page)
            except Exception as e:
                # If pagination fails, continue with unpaginated data
                items = (
                    serializer.data.get("simple_items") if simple_format else serializer.data
                )
                return CustomResponse(
                    data=items,
                    message_en=f"Calendar items retrieved successfully (pagination skipped due to: {str(e)})",
                    message_ar=f"تم استرجاع عناصر التقويم بنجاح (تم تخطي الترقيم بسبب: {str(e)})",
                    status_code=status.HTTP_200_OK,
                )

        # Return unpaginated response with simplified data if requested
        data_to_return = (
            serializer.data.get("simple_items") if simple_format else serializer.data
        )
        return CustomResponse(
            data=data_to_return,
            message_en="Calendar items retrieved successfully",
            message_ar="تم استرجاع عناصر التقويم بنجاح",
            status_code=status.HTTP_200_OK,
        )


class ManageCalendarItemView(APIView):
    """
    API view to save, update or remove items from a user's calendar.

    POST: Save an item to the calendar
    PUT: Update an item's save status
    DELETE: Remove an item from the calendar
    """

    def post(self, request):
        """
        Add an item to the user's calendar

        Request body should include:
        - item_type: 'volunteer_opportunity', 'learn_serve_opportunity', or 'event'
        - item_id: ID of the opportunity or event
        - is_saved: Boolean (default True)
        """
        user = request.user
        item_type = request.data.get("item_type")
        item_id = request.data.get("item_id")
        is_saved = request.data.get("is_saved", True)

        # Validate required fields
        if not item_type or not item_id:
            return CustomResponse(
                message_en="Missing required fields: item_type and item_id",
                message_ar="الحقول المطلوبة مفقودة: item_type و item_id",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Validate item_type
        valid_types = ["volunteer_opportunity", "learn_serve_opportunity", "event"]
        if item_type not in valid_types:
            return CustomResponse(
                message_en=f"Invalid item_type. Must be one of: {', '.join(valid_types)}",
                message_ar=f"نوع العنصر غير صالح. يجب أن يكون واحدًا من: {', '.join(valid_types)}",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Check if item exists
        try:
            if item_type == "volunteer_opportunity":
                item = VolunteerOpportunity.objects.get(id=item_id)

                # Create or update calendar entry
                calendar_item, created = MyCalendar.objects.update_or_create(
                    user=user, volunteer_opportunity=item, defaults={"is_saved": is_saved}
                )

            elif item_type == "learn_serve_opportunity":
                item = LearnServeOpportunity.objects.get(id=item_id)

                # Create or update calendar entry
                calendar_item, created = MyCalendar.objects.update_or_create(
                    user=user, learn_serve_opportunity=item, defaults={"is_saved": is_saved}
                )

            elif item_type == "event":
                item = Event.objects.get(id=item_id)

                # Create or update calendar entry
                calendar_item, created = MyCalendar.objects.update_or_create(
                    user=user, event=item, defaults={"is_saved": is_saved}
                )

            # Return the calendar item in the response
            serializer = MyCalendarSerializer(calendar_item, context={"request": request})
            action = "added to" if created else "updated in"

            return CustomResponse(
                data=serializer.data,
                message_en=f"Item successfully {action} your calendar",
                message_ar=f"تم {action} العنصر بنجاح في التقويم الخاص بك",
                status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            )

        except (
            VolunteerOpportunity.DoesNotExist,
            LearnServeOpportunity.DoesNotExist,
            Event.DoesNotExist,
        ):
            return CustomResponse(
                message_en=f"Item with id {item_id} not found",
                message_ar=f"لم يتم العثور على عنصر بالمعرف {item_id}",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)},
            )

    def put(self, request, calendar_id):
        """
        Update an item's saved status in the user's calendar

        URL parameter:
        - calendar_id: ID of the calendar entry

        Request body:
        - is_saved: Boolean
        """
        user = request.user
        is_saved = request.data.get("is_saved")

        # Validate required fields
        if is_saved is None:
            return CustomResponse(
                message_en="Missing required field: is_saved",
                message_ar="الحقل المطلوب مفقود: is_saved",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            # Get the calendar item
            calendar_item = MyCalendar.objects.get(id=calendar_id, user=user)

            # Update the is_saved status
            calendar_item.is_saved = is_saved
            calendar_item.save()

            # Return the updated calendar item
            serializer = MyCalendarSerializer(calendar_item, context={"request": request})
            save_status = "saved to" if is_saved else "removed from"

            return CustomResponse(
                data=serializer.data,
                message_en=f"Item successfully {save_status} your calendar",
                message_ar=f"تم {save_status} العنصر بنجاح من التقويم الخاص بك",
                status_code=status.HTTP_200_OK,
            )

        except MyCalendar.DoesNotExist:
            return CustomResponse(
                message_en=f"Calendar item with id {calendar_id} not found",
                message_ar=f"لم يتم العثور على عنصر التقويم بالمعرف {calendar_id}",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)},
            )

    def delete(self, request, calendar_id):
        """
        Remove an item from the user's calendar

        URL parameter:
        - calendar_id: ID of the calendar entry
        """
        user = request.user

        try:
            # Get the calendar item
            calendar_item = MyCalendar.objects.get(id=calendar_id, user=user)

            # Delete the calendar item
            calendar_item.delete()

            return CustomResponse(
                message_en="Item successfully removed from your calendar",
                message_ar="تمت إزالة العنصر بنجاح من التقويم الخاص بك",
                status_code=status.HTTP_200_OK,
            )

        except MyCalendar.DoesNotExist:
            return CustomResponse(
                message_en=f"Calendar item with id {calendar_id} not found",
                message_ar=f"لم يتم العثور على عنصر التقويم بالمعرف {calendar_id}",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return CustomResponse(
                message_en=f"An error occurred: {str(e)}",
                message_ar=f"حدث خطأ: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                errors={"detail": str(e)},
            )


class UserCalendarItemsView(APIView):
    """
    API view to get all items saved in a user's calendar
    """

    permission_classes = [IsAuthenticated]
    pagination_class = CustomPagination

    def get_paginator(self):
        """
        Return an instance of the pagination class.
        """
        return self.pagination_class()

    def get(self, request):
        """
        Get all items saved in the user's calendar

        Query parameters:
        - item_type: Optional filter by 'volunteer_opportunity', 'learn_serve_opportunity', or 'event'
        - paginate: Boolean (default True)
        - is_saved: Boolean (default True)
        """
        user = request.user
        item_type = request.query_params.get("item_type")
        is_saved = request.query_params.get("is_saved", "true").lower() == "true"

        # Build the query
        calendar_items = MyCalendar.objects.filter(user=user, is_saved=is_saved)

        # Apply item_type filter if specified
        if item_type:
            if item_type == "volunteer_opportunity":
                calendar_items = calendar_items.filter(volunteer_opportunity__isnull=False)
            elif item_type == "learn_serve_opportunity":
                calendar_items = calendar_items.filter(learn_serve_opportunity__isnull=False)
            elif item_type == "event":
                calendar_items = calendar_items.filter(event__isnull=False)

        # Check if we should paginate
        paginate = request.query_params.get("paginate", "true").lower() == "true"

        # Create serializer with request context
        serializer = MyCalendarSerializer(
            calendar_items, many=True, context={"request": request}
        )

        if paginate:
            paginator = self.get_paginator()
            paginated_items = paginator.paginate_queryset(calendar_items, request)
            serializer = MyCalendarSerializer(
                paginated_items, many=True, context={"request": request}
            )

            return CustomResponse(
                data=serializer.data,
                meta=paginator.get_meta(),
                message_en="Calendar items retrieved successfully",
                message_ar="تم استرجاع عناصر التقويم بنجاح",
                status_code=status.HTTP_200_OK,
            )

        return CustomResponse(
            data=serializer.data,
            message_en="Calendar items retrieved successfully",
            message_ar="تم استرجاع عناصر التقويم بنجاح",
            status_code=status.HTTP_200_OK,
        )
