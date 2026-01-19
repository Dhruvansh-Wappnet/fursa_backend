from __future__ import annotations

from datetime import date
from datetime import datetime

import requests
from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from .constants import PaymentStatusChoices
from .models import Event
from .models import EventFeedback
from .models import EventFeedbackLike
from .models import EventImage
from .models import EventOpportunityAttendance
from .models import EventRegistration
from .models import EventSponsorImage
from .models import EventTimeSlot
from apps.authentication.models import Interest
from apps.authentication.models import UserTypeApproval
from apps.authentication.serializers import InterestSerializer
from apps.authentication.utils import send_admin_notification_email
from apps.base.models import Config
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer
from apps.my_calendar.models import MyCalendar
from apps.opportunity.constants import LanguageChoices
from apps.opportunity.models import ScanPermission
from apps.opportunity.serializers import CustomUserSerializer
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationProfile
from apps.organizationprofile.models import OrganizationStatistics

# from apps.opportunity.serializers import calculate_age


def translate_event_data(data, source_lang="en"):
    if source_lang == LanguageChoices.ENGLISH:
        source, target = "en", "ar"
        title_source = data.get("title_en")
        desc_source = data.get("description_en")
    else:
        source, target = "ar", "en"
        title_source = data.get("title_ar")
        desc_source = data.get("description_ar")

    translated_data = data.copy()

    def translate_text(text, source, target):
        if not text:
            return None
        try:
            response = requests.post(
                f"https://translation.googleapis.com/language/translate/v2?key={settings.GOOGLE_TRANSLATE_API_KEY}",
                headers={"Content-Type": "application/json"},
                json={"q": text, "source": source, "target": target, "format": "text"},
            )
            response.raise_for_status()
            return response.json()["data"]["translations"][0]["translatedText"]
        except Exception as e:  # noqa
            # Log error and return original text as fallback
            return text

    if source == LanguageChoices.ENGLISH:
        translated_data["title_ar"] = translate_text(title_source, source, target)
        translated_data["description_ar"] = translate_text(desc_source, source, target)
    else:
        translated_data["title_en"] = translate_text(title_source, source, target)
        translated_data["description_en"] = translate_text(desc_source, source, target)

    return translated_data


def translate_interest_name(name, source_lang="en", target_lang="ar"):
    def translate_text(text, source, target):
        if not text:
            return None
        try:
            response = requests.post(
                f"https://translation.googleapis.com/language/translate/v2?key={settings.GOOGLE_TRANSLATE_API_KEY}",
                headers={"Content-Type": "application/json"},
                json={"q": text, "source": source, "target": target, "format": "text"},
            )
            response.raise_for_status()
            return response.json()["data"]["translations"][0]["translatedText"]
        except Exception as e:  # noqa
            # Log error and return original text as fallback
            return text

    return translate_text(name, source_lang, target_lang)


class EventImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventImage
        fields = ["id", "image"]


class EventSponsorImageSerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=OrganizationProfile.objects.all(), allow_null=True
    )
    image = serializers.SerializerMethodField()

    class Meta:
        model = EventSponsorImage
        fields = ["id", "image", "organization", "position"]

    def get_image(self, obj):
        # i want the profile_pic of the organization if present and if not then i want social_profile_pic_url and both not then null
        if obj.organization:
            if obj.organization.user.profile_pic:
                return self.context["request"].build_absolute_uri(
                    obj.organization.user.profile_pic.url
                )
            elif obj.organization.user.social_profile_pic_url:
                return obj.organization.user.social_profile_pic_url


class EventTimeSlotSerializer(serializers.ModelSerializer):
    event_start_date = serializers.DateField(source="event.start_date", read_only=True)
    event_end_date = serializers.DateField(source="event.end_date", read_only=True)
    event_start_time = serializers.TimeField(source="event.start_time", read_only=True)
    event_end_time = serializers.TimeField(source="event.end_time", read_only=True)

    class Meta:
        model = EventTimeSlot
        fields = [
            "id",
            "event",
            "date",
            "start_time",
            "end_time",
            "participants_needed",
            "created_at",
            "updated_at",
            "event_start_date",
            "event_end_date",
            "event_start_time",
            "event_end_time",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        validators = []

    def validate(self, data):
        try:
            # Get the event instance
            event = data.get("event")

            # Check if event exists
            if not event:
                raise serializers.ValidationError(
                    {
                        "event": {
                            "en": "Event is required.",
                            "ar": "الحدث مطلوب.",
                        }
                    }
                )

            # Check if event attendance type is "Fixed Date Entry"
            if event.attendance_type and event.attendance_type.value_en != "Fixed Date Entry":
                raise serializers.ValidationError(
                    {
                        "event": {
                            "en": "Time slots can only be created for events with 'Fixed Date Entry' attendance type.",
                            "ar": "يمكن إنشاء الفترات الزمنية فقط للأحداث التي لها نوع حضور 'دخول بتاريخ ثابت'.",
                        }
                    }
                )

            # Validate date
            if not data.get("date"):
                raise serializers.ValidationError(
                    {
                        "date": {
                            "en": f"Date is required. Please provide a date between {event.start_date} and {event.end_date}.",
                            "ar": f"التاريخ مطلوب. يرجى تقديم تاريخ بين {event.start_date} و{event.end_date}.",
                        }
                    }
                )

            # Validate date is within event's start_date and end_date
            if data.get("date"):
                if not (event.start_date <= data["date"] <= event.end_date):
                    raise serializers.ValidationError(
                        {
                            "date": {
                                "en": f"Date must be between {event.start_date} and {event.end_date}.",
                                "ar": f"يجب أن يكون التاريخ بين {event.start_date} و{event.end_date}.",
                            }
                        }
                    )

            # Validate start_time and end_time
            start_time = data.get("start_time")
            end_time = data.get("end_time")

            # Check if both start_time and end_time are provided
            if not start_time:
                raise serializers.ValidationError(
                    {
                        "start_time": {
                            "en": f"Start time is required. Please provide a time between {event.start_time} and {event.end_time}.",
                            "ar": f"وقت البدء مطلوب. يرجى تقديم وقت بين {event.start_time} و{event.end_time}.",
                        }
                    }
                )

            if not end_time:
                raise serializers.ValidationError(
                    {
                        "end_time": {
                            "en": f"End time is required. Please provide a time between {event.start_time} and {event.end_time}.",
                            "ar": f"وقت الانتهاء مطلوب. يرجى تقديم وقت بين {event.start_time} و{event.end_time}.",
                        }
                    }
                )

            # Validate time is within event's start_time and end_time
            if start_time and end_time and event.start_time and event.end_time:
                if not (event.start_time <= start_time <= end_time <= event.end_time):
                    raise serializers.ValidationError(
                        {
                            "time": {
                                "en": f"Time slot must be within {event.start_time} and {event.end_time}.",
                                "ar": f"يجب أن تكون الفترة الزمنية بين {event.start_time} و{event.end_time}.",
                            }
                        }
                    )
                if start_time > end_time:
                    raise serializers.ValidationError(
                        {
                            "time": {
                                "en": "Start time must be before end time.",
                                "ar": "يجب أن يكون وقت البدء قبل وقت الانتهاء.",
                            }
                        }
                    )

            # Check for duplicate time slots
            date = data.get("date")
            instance = self.instance

            # Set up duplicate query
            duplicate_query = EventTimeSlot.objects.filter(
                event=event,
                date=date,
                start_time=start_time,
                end_time=end_time,
                is_deleted=False,
            )

            if instance:
                duplicate_query = duplicate_query.exclude(id=instance.id)

            # Check if time slot with the same date, start_time, and end_time exists
            if duplicate_query.exists():
                raise ValidationError(
                    {
                        "time_slot": {
                            "en": f"A time slot with date '{date}' and time '{start_time} - {end_time}' already exists for this event.",
                            "ar": f"يوجد بالفعل فترة زمنية بتاريخ '{date}' ووقت '{start_time} - {end_time}' لهذا الحدث.",
                        }
                    }
                )

            # Validate participants_needed
            participants = data.get("participants_needed")
            if participants:
                # Calculate total participants already allocated for this event
                existing_time_slots = EventTimeSlot.objects.filter(
                    event=event, is_deleted=False
                ).exclude(id=self.instance.id if self.instance else None)
                total_existing_participants = sum(
                    slot.participants_needed for slot in existing_time_slots
                )

                # Total participants including the new/updated one
                total_proposed = total_existing_participants + participants

                # Check if it exceeds the event's limit
                if total_proposed > event.participants_needed:
                    remaining = event.participants_needed - total_existing_participants
                    raise serializers.ValidationError(
                        {
                            "participants_needed": {
                                "en": f"Participants needed cannot exceed the event's total participants_needed. Only {remaining} participants remaining for this event.",
                                "ar": f"لا يمكن أن يتجاوز عدد المشاركين المطلوبين إجمالي المشاركين المطلوبين للحدث. فقط {remaining} مشاركين متبقين لهذا الحدث.",
                            }
                        }
                    )

            return data
        except serializers.ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def create(self, validated_data):
        try:
            # 1. Check if user is the event creator (will be handled in view)
            return EventTimeSlot.objects.create(**validated_data)
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def update(self, instance, validated_data):
        try:
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()
            return instance
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )


class EventSerializer(serializers.ModelSerializer):
    has_scan_permission = serializers.SerializerMethodField(read_only=True)
    event_images = EventImageSerializer(many=True, read_only=True)
    event_sponsor_images = EventSponsorImageSerializer(many=True, read_only=True)
    interests = InterestSerializer(many=True, read_only=True)

    # Approval fields
    approval_status = serializers.CharField(read_only=True)
    rejected_reason = serializers.CharField(read_only=True)

    # Deletion fields
    deletion_status = serializers.CharField(read_only=True)
    deletion_rejected_reason = serializers.CharField(read_only=True)

    # User type and demographics
    user_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="user_type"),
        required=False,
        allow_null=True,
    )
    from_age = serializers.IntegerField(required=False, allow_null=True)
    to_age = serializers.IntegerField(required=False, allow_null=True)
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="opportunity_gender"),
        required=False,
        allow_null=True,
    )
    gender_display = serializers.SerializerMethodField()

    _interests = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="event_interest"),
        many=True,
        write_only=True,
        required=False,
    )

    interest_display = serializers.SerializerMethodField()

    attendance_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="event_attendance_type"),
        required=False,
        allow_null=True,
    )
    attendance_type_display = serializers.SerializerMethodField()

    created_by = serializers.PrimaryKeyRelatedField(
        queryset=OrganizationProfile.objects.all(), required=False  # Set by view
    )
    created_by = CustomUserSerializer(source="created_by.user", read_only=True, required=False)
    event_type_display = serializers.SerializerMethodField(read_only=True)
    license_image = serializers.ImageField(allow_null=True, required=False)
    interest_names = serializers.ListField(
        child=serializers.DictField(), write_only=True, required=False
    )

    participation_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="event_participation_type"),
        required=False,
        allow_null=True,
    )

    participation_type_display = serializers.SerializerMethodField()

    registration_link = serializers.URLField(required=False, allow_null=True)

    location_en = serializers.CharField(read_only=True)
    location_ar = serializers.CharField(read_only=True)
    is_registered = serializers.SerializerMethodField(read_only=True)
    is_saved_to_calendar = serializers.SerializerMethodField(read_only=True)
    is_creator = serializers.SerializerMethodField(read_only=True)

    # Read field for timeslots
    timeslots_display = EventTimeSlotSerializer(
        many=True, read_only=True, source="event_time_slots"
    )
    # Write field for timeslots
    timeslots = serializers.ListField(
        child=serializers.DictField(),
        write_only=True,
        required=False,
        default=[],
    )
    registered_volunteers_count = serializers.SerializerMethodField(read_only=True)

    event_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    manual_tracking = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Event
        fields = [
            "id",
            "title_en",
            "title_ar",
            "event_type",
            "due_date",
            "start_date",
            "end_date",
            "start_time",
            "end_time",
            "registration_required",
            "participants_needed",
            "paid_registration",
            "registration_fee",
            "latitude",
            "longitude",
            "location_en",
            "location_ar",
            "description_en",
            "description_ar",
            "interests",
            "interest_names",
            "created_by",
            "license_image",
            "event_images",
            "event_sponsor_images",
            "is_registered",
            "is_saved_to_calendar",
            "interest_display",
            "_interests",
            "is_creator",
            "event_type_display",
            "approval_status",
            "rejected_reason",
            "deletion_status",
            "deletion_rejected_reason",
            "user_type",
            "from_age",
            "to_age",
            "gender",
            "event_status",
            "view_count",
            "attendance_type",
            "attendance_type_display",
            "timeslots",
            "timeslots_display",
            "participation_type",
            "participation_type_display",
            "registration_link",
            "gender_display",
            "registered_volunteers_count",
            "event_id",
            "has_scan_permission",
            "manual_tracking",
            "primary_language",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
            "approval_status",
            "rejected_reason",
            "deletion_status",
            "deletion_rejected_reason",
            "event_id",
        ]

    def validate(self, data):
        try:
            # Validate title
            if not data.get("title_en") and not data.get("title_ar"):
                instance = self.instance
                if instance and not (instance.title_en or instance.title_ar):
                    raise serializers.ValidationError(
                        {
                            "title": {
                                "en": "At least one title (English or Arabic) is required.",
                                "ar": "مطلوب عنوان واحد على الأقل (بالإنجليزية أو بالعربية).",
                            }
                        }
                    )
                if not instance:
                    raise serializers.ValidationError(
                        {
                            "title": {
                                "en": "At least one title (English or Arabic) is required.",
                                "ar": "مطلوب عنوان واحد على الأقل (بالإنجليزية أو بالعربية).",
                            }
                        }
                    )

            # Validate date range
            start_date = data.get("start_date")
            end_date = data.get("end_date")
            if start_date and end_date and start_date > end_date:
                raise serializers.ValidationError(
                    {
                        "end_date": {
                            "en": "End date must be after start date.",
                            "ar": "يجب أن يكون تاريخ الانتهاء بعد تاريخ البدء.",
                        }
                    }
                )

            # Validate age range
            from_age = data.get("from_age")
            to_age = data.get("to_age")
            if from_age and to_age and from_age > to_age:
                raise serializers.ValidationError(
                    {
                        "age_range": {
                            "en": "From age must be less than or equal to to age.",
                            "ar": "يجب أن يكون العمر من أقل من أو يساوي العمر إلى.",
                        }
                    }
                )

            # Auto-fill location
            latitude = data.get("latitude")
            longitude = data.get("longitude")
            if latitude and longitude:
                data.update(self.get_location_data(latitude, longitude))

            # Validate sponsor images
            request = self.context["request"]
            for key in request.FILES:
                if key.startswith("event_sponsor_images_"):
                    idx = key.split("_")[-1]
                    organization_id = request.POST.get(f"sponsor_images_organization_{idx}")
                    if organization_id:
                        try:
                            OrganizationProfile.objects.get(id=organization_id)
                        except ObjectDoesNotExist:
                            raise serializers.ValidationError(
                                {
                                    "event_sponsor_images": {
                                        "en": f"Invalid organization ID: {organization_id}",
                                        "ar": f"معرف المنظمة غير صالح: {organization_id}",
                                    }
                                }
                            )

            # Participation Type → Registration Link check
            participation_type = data.get("participation_type")

            registration_link = data.get("registration_link")

            if participation_type:
                required_names_en = [
                    "Free Event (Registration Required)",
                    "Paid Event",
                ]

                pt_name_en = getattr(participation_type, "value_en", "").strip()

                if pt_name_en in required_names_en and not registration_link:
                    raise serializers.ValidationError(
                        {
                            "registration_link": {
                                "en": "Registration link is required for this participation type.",
                                "ar": "رابط التسجيل مطلوب لنوع المشاركة هذا.",
                            }
                        }
                    )

                # CASE 2 → Does NOT require link but link is provided
                if pt_name_en not in required_names_en and registration_link:
                    raise serializers.ValidationError(
                        {
                            "registration_link": {
                                "en": "Registration link must NOT be provided for this participation type.",
                                "ar": "يجب عدم تقديم رابط التسجيل لنوع المشاركة هذا.",
                            }
                        }
                    )

            return data
        except ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def get_manual_tracking(self, obj):
        config = Config.objects.first()
        threshold = getattr(config, "manual_attendance_threshold", None)

        if threshold is not None and obj.participants_needed is not None:
            return obj.participants_needed >= threshold
        return False

    def get_has_scan_permission(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False
        scan_perm = ScanPermission.objects.filter(
            event=obj, user=request.user, is_deleted=False
        ).first()
        return bool(scan_perm and scan_perm.is_allowed)

    def get_registered_volunteers_count(self, obj):
        """Count the number of registered volunteers for this opportunity."""
        return obj.event_registrations.all().count()

    def get_gender_display(self, obj):
        return MasterChoiceSerializer(obj.gender).data if obj.gender else None

    def get_is_registered(self, obj):
        # Check if the user is registered for the event
        return obj.event_registrations.filter(user=obj.user.id).exists()

    def get_interest_display(self, obj):
        """Return the serialized interest details in response."""
        if obj._interests.exists():
            return MasterChoiceSerializer(obj._interests.all(), many=True).data
        return None

    def get_attendance_type_display(self, obj):
        """Return the serialized attendance type details in response."""
        if obj.attendance_type:
            return MasterChoiceSerializer(obj.attendance_type).data
        return None

    def get_location_data(self, latitude, longitude):
        try:
            # Fetch location details in English
            geocode_url_en = f"https://maps.googleapis.com/maps/api/geocode/json?latlng={latitude},{longitude}&language=en&key={settings.GOOGLE_TRANSLATE_API_KEY}"
            response_en = requests.get(geocode_url_en)
            response_en.raise_for_status()
            geocode_data_en = response_en.json()

            # Fetch location details in Arabic
            geocode_url_ar = f"https://maps.googleapis.com/maps/api/geocode/json?latlng={latitude},{longitude}&language=ar&key={settings.GOOGLE_TRANSLATE_API_KEY}"
            response_ar = requests.get(geocode_url_ar)
            response_ar.raise_for_status()
            geocode_data_ar = response_ar.json()

            # Extract formatted addresses
            location_en = (
                geocode_data_en["results"][0]["formatted_address"]
                if geocode_data_en["status"] == "OK" and geocode_data_en["results"]
                else None
            )
            location_ar = (
                geocode_data_ar["results"][0]["formatted_address"]
                if geocode_data_ar["status"] == "OK" and geocode_data_ar["results"]
                else None
            )

            return {"location_en": location_en, "location_ar": location_ar}
        except Exception as e:  # noqa
            # Log the error and return empty location data
            return {"location_en": None, "location_ar": None}

    def get_participation_type_display(self, obj):
        if obj.participation_type:
            return MasterChoiceSerializer(obj.participation_type).data
        return None

    def create(self, validated_data):
        try:
            # Pop interest_names from validated_data
            _interests = validated_data.pop("_interests", None)
            interest_names = validated_data.pop("interest_names", [])
            timeslots = validated_data.pop("timeslots", [])

            attendance_type = validated_data.get("attendance_type", None)

            if attendance_type and attendance_type.value_en == "Fixed Date Entry":
                # Fetch timeslots from request.POST manually
                request = self.context["request"]
                manual_timeslots = []
                i = 0
                while True:
                    date_key = f"timeslots[{i}][date]"
                    start_time_key = f"timeslots[{i}][start_time]"
                    end_time_key = f"timeslots[{i}][end_time]"
                    participants_needed_key = f"timeslots[{i}][participants_needed]"

                    if date_key not in request.POST:
                        break  # No more timeslot entries

                    timeslot_data = {
                        "date": request.POST.get(date_key, "").strip(),
                        "start_time": request.POST.get(start_time_key, "").strip(),
                        "end_time": request.POST.get(end_time_key, "").strip(),
                        "participants_needed": request.POST.get(
                            participants_needed_key, ""
                        ).strip(),
                    }
                    manual_timeslots.append(timeslot_data)
                    i += 1

                # Use manual_timeslots if available, otherwise fall back to validated_data
                timeslots = manual_timeslots or timeslots

            # Fetch interest_names from request.POST manually
            request = self.context["request"]
            manual_interest_names = []
            i = 0
            while True:
                name_en_key = f"interest_names[{i}][name_en]"
                name_ar_key = f"interest_names[{i}][name_ar]"
                interest_type_key = f"interest_names[{i}][interest_type]"

                if name_en_key not in request.POST and name_ar_key not in request.POST:
                    break  # No more interest_names entries

                interest_data = {
                    "name_en": request.POST.get(name_en_key, "").strip(),
                    "name_ar": request.POST.get(name_ar_key, "").strip(),
                    "interest_type": request.POST.get(interest_type_key, "").strip().lower(),
                }
                manual_interest_names.append(interest_data)
                i += 1

            # Use manual_interest_names if available, otherwise fall back to validated_data
            interest_names = manual_interest_names or interest_names

            source_lang = validated_data.get("primary_language", "en")
            print("source_lang: ", source_lang)
            print("validated_data: ", validated_data)
            validated_data = translate_event_data(validated_data, source_lang)

            event_id = validated_data.pop("event_id", None)

            if event_id:
                event_license = Event.objects.get(id=event_id).license_image
                if event_license:
                    validated_data.pop("license_image", None)
                    validated_data["license_image"] = event_license

            # Create the event with all validated data, including created_by
            event = Event.objects.create(**validated_data)

            # Create timeslots
            if (
                timeslots
                and attendance_type
                and attendance_type.value_en == "Fixed Date Entry"
            ):
                for slot_data in timeslots:
                    # Convert participants_needed to integer (if provided)
                    participants_needed = slot_data.get("participants_needed", 0)

                    # Use get_or_create to avoid duplicates
                    timeslot, created = EventTimeSlot.objects.get_or_create(
                        event=event,
                        date=slot_data.get("date"),
                        start_time=slot_data.get("start_time"),
                        end_time=slot_data.get("end_time"),
                        defaults={
                            "participants_needed": participants_needed,
                        },
                    )
                    if not created:
                        # Update participants_needed if the timeslot already exists
                        timeslot.participants_needed = participants_needed
                        timeslot.save()

            if _interests is not None:
                event._interests.set(_interests)

            # Handle interests from interest_names
            if interest_names:
                interests = []
                for interest_data in interest_names:
                    name_en = interest_data.get("name_en", "").strip()
                    name_ar = interest_data.get("name_ar", "").strip()
                    interest_type = interest_data.get("interest_type", "").strip().lower()
                    if name_en and name_ar:
                        interest, _ = Interest.objects.get_or_create(
                            name_en=name_en,
                            name_ar=name_ar,
                            defaults={"interest_type": interest_type},
                        )
                        if interest.interest_type != interest_type:
                            interest.interest_type = interest_type
                            interest.save()
                        interests.append(interest)
                event.interests.set(interests)

            # Handle event images and sponsor images
            for key in request.FILES:
                if key.startswith("new_event_images_"):
                    # New style - used in the update method
                    EventImage.objects.create(event=event, image=request.FILES[key])
                elif key.startswith("opportunity_images_"):
                    # Old style - keep for backward compatibility
                    idx = key.split("_")[-1]
                    EventImage.objects.create(
                        event=event,
                        image=request.FILES[key],
                    )

            existing_image_ids = request.POST.getlist("existing_image_ids", [])

            if existing_image_ids:
                new_images = EventImage.objects.filter(
                    id__in=existing_image_ids,
                )
                for image in new_images:
                    EventImage.objects.create(
                        event=event,
                        image=image.image,
                    )

            # After handling request.FILES for sponsor images
            sponsor_keys = [
                key
                for key in request.POST
                if key.startswith("event_sponsor_images_organization_")
            ]
            for key in sponsor_keys:
                idx = key.split("_")[-1]
                organization_id = request.POST.get(f"event_sponsor_images_organization_{idx}")
                position = request.POST.get(f"event_sponsor_images_position_{idx}")

                if organization_id:
                    organization = OrganizationProfile.objects.get(id=organization_id)
                    EventSponsorImage.objects.create(
                        event=event,
                        image=None,
                        organization=organization,
                        position=int(position) if position else None,
                    )

                    # Update sponsor statistics for the organization
                    org_user = organization.user
                    # Use event.start_date when available to scope the stat row (month-aware)
                    event_date = getattr(event, "start_date", None) or timezone.now().date()
                    stats, created = OrganizationStatistics.objects.get_or_create(
                        user=org_user,
                        year=event_date.year,
                        month=event_date.month,
                        defaults={"sponsored": 0},
                    )

                    if not created:
                        stats.sponsored += 0
                        stats.save()

            # Refresh the event to include related fields in the response
            event.refresh_from_db()

            # Check user type approval settings
            user_approval = UserTypeApproval.objects.filter(
                user_type=event.created_by.user.user_type
            ).first()
            if not user_approval.requires_approval:
                event.approval_status = OrganizationStatusChoices.APPROVED
                event.save()
            else:
                try:
                    deep_link = f"{settings.BACKEND_HOST}/admin/event/event/"
                    send_admin_notification_email(
                        template_name="admin_notification_new_event",
                        context_data={"event_name": event.title_en or event.title_ar},
                        deep_link=deep_link,
                    )
                except Exception as e:
                    print(f"Error sending notification: {e}")

            return event
        except ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def update(self, instance, validated_data):
        try:
            request = self.context["request"]
            participation_type = validated_data.get("participation_type")
            if participation_type:
                pt_name_en = getattr(participation_type, "value_en", "").strip()
                if pt_name_en == "Free Event":
                    if "registration_link" in validated_data and validated_data.get(
                        "registration_link"
                    ):
                        raise serializers.ValidationError(
                            {
                                "registration_link": {
                                    "en": "Registration link must not be provided for Free Event.",
                                    "ar": "يجب عدم تقديم رابط التسجيل للحدث المجاني.",
                                }
                            }
                        )
                    if instance.registration_link:
                        validated_data["registration_link"] = None
                elif pt_name_en in ["Free Event (Registration Required)", "Paid Event"]:
                    if not validated_data.get("registration_link"):
                        raise serializers.ValidationError(
                            {
                                "registration_link": {
                                    "en": "Registration link is required for this participation type.",
                                    "ar": "رابط التسجيل مطلوب لنوع المشاركة هذا.",
                                }
                            }
                        )

            _interests = validated_data.pop("_interests", None)
            # Pop interest_names from validated_data
            interest_names = validated_data.pop("interest_names", None)
            new_attendance_type = validated_data.get("attendance_type", None)

            if (
                instance.attendance_type
                and instance.attendance_type.value_en == "Fixed Date Entry"
                and new_attendance_type
                and new_attendance_type.value_en != "Fixed Date Entry"
            ):
                # If changing to Fixed Date Entry, delete all existing timeslots
                instance.event_time_slots.all().delete()

            if new_attendance_type and new_attendance_type.value_en == "Fixed Date Entry":
                # Fetch timeslots from validated_data (new or existing timeslots)
                timeslots = validated_data.pop(
                    "timeslots", []
                )  # Expecting timeslots[{i}][id], etc.

                # Fetch timeslots from request.POST manually as a fallback
                request = self.context["request"]
                manual_timeslots = []
                i = 0
                while True:
                    id_key = f"timeslots[{i}][id]"
                    date_key = f"timeslots[{i}][date]"
                    start_time_key = f"timeslots[{i}][start_time]"
                    end_time_key = f"timeslots[{i}][end_time]"
                    participants_needed_key = f"timeslots[{i}][participants_needed]"

                    if date_key not in request.POST:
                        break  # No more timeslot entries

                    timeslot_data = {
                        "id": request.POST.get(id_key, "").strip() or None,
                        "date": request.POST.get(date_key, "").strip(),
                        "start_time": request.POST.get(start_time_key, "").strip(),
                        "end_time": request.POST.get(end_time_key, "").strip(),
                        "participants_needed": request.POST.get(
                            participants_needed_key, ""
                        ).strip(),
                    }
                    manual_timeslots.append(timeslot_data)
                    i += 1

                # Use manual_timeslots if available, otherwise fall back to validated_data
                timeslots = manual_timeslots or timeslots

                # Track existing timeslot IDs to detect deletions
                existing_timeslot_ids = set(
                    instance.event_time_slots.values_list("id", flat=True)
                )
                submitted_timeslot_ids = {
                    int(slot["id"])
                    for slot in timeslots
                    if slot.get("id") and slot["id"].isdigit()
                }

                # Delete timeslots that are no longer included
                timeslots_to_delete = existing_timeslot_ids - submitted_timeslot_ids
                if timeslots_to_delete:
                    instance.event_time_slots.filter(id__in=timeslots_to_delete).delete()

                # Process timeslots (create or update)
                if timeslots:
                    for slot_data in timeslots:
                        participants_needed = (
                            int(slot_data.get("participants_needed", 0))
                            if slot_data.get("participants_needed", "").strip().isdigit()
                            else 0
                        )

                        if slot_data.get("id") and slot_data["id"].strip().isdigit():
                            # Update existing timeslot
                            try:
                                timeslot = instance.event_time_slots.get(
                                    id=int(slot_data["id"])
                                )
                                timeslot.date = slot_data.get("date")
                                timeslot.start_time = slot_data.get("start_time")
                                timeslot.end_time = slot_data.get("end_time")
                                timeslot.participants_needed = participants_needed
                                timeslot.save()
                            except EventTimeSlot.DoesNotExist:
                                # If the ID doesn't exist, treat it as a new timeslot
                                EventTimeSlot.objects.create(
                                    event=instance,
                                    date=slot_data.get("date"),
                                    start_time=slot_data.get("start_time"),
                                    end_time=slot_data.get("end_time"),
                                    participants_needed=participants_needed,
                                )
                        else:
                            # Create new timeslot
                            EventTimeSlot.objects.get_or_create(
                                event=instance,
                                date=slot_data.get("date"),
                                start_time=slot_data.get("start_time"),
                                end_time=slot_data.get("end_time"),
                                defaults={
                                    "participants_needed": participants_needed,
                                },
                            )

            # Fetch interest_names from request.POST manually
            request = self.context["request"]
            manual_interest_names = []
            i = 0
            while True:
                name_en_key = f"interest_names[{i}][name_en]"
                name_ar_key = f"interest_names[{i}][name_ar]"
                interest_type_key = f"interest_names[{i}][interest_type]"

                if name_en_key not in request.POST and name_ar_key not in request.POST:
                    break  # No more interest_names entries

                interest_data = {
                    "name_en": request.POST.get(name_en_key, "").strip(),
                    "name_ar": request.POST.get(name_ar_key, "").strip(),
                    "interest_type": request.POST.get(interest_type_key, "").strip().lower(),
                }
                manual_interest_names.append(interest_data)
                i += 1

            # Use manual_interest_names if available, otherwise fall back to validated_data
            interest_names = manual_interest_names or interest_names

            source_lang = validated_data.get("primary_language", "en")
            translated_data = translate_event_data(validated_data, source_lang)

            # Handle license_image_removed flag
            license_image_removed = request.POST.get("license_image_removed") == "true"
            if license_image_removed:
                # Explicitly set license_image to None when the flag is true
                instance.license_image = None
                # Remove from validated_data if it exists to prevent overwriting with None
                if "license_image" in validated_data:
                    del validated_data["license_image"]

            for attr, value in translated_data.items():
                setattr(instance, attr, value)
            instance.save()

            if _interests is not None:
                instance._interests.set(_interests)

            # Update interests if provided, clear if not provided or empty
            if interest_names is None or not interest_names:
                instance.interests.clear()
            else:
                interests = []
                for interest_data in interest_names:
                    name_en = interest_data.get("name_en", "").strip()
                    name_ar = interest_data.get("name_ar", "").strip()
                    interest_type = interest_data.get("interest_type", "").strip().lower()
                    if name_en and name_ar:
                        interest, _ = Interest.objects.get_or_create(
                            name_en=name_en,
                            name_ar=name_ar,
                            defaults={"interest_type": interest_type},
                        )
                        if interest.interest_type != interest_type:
                            interest.interest_type = interest_type
                            interest.save()
                        interests.append(interest)
                instance.interests.set(interests)

            if any(key.startswith("event_images_") for key in request.FILES):
                instance.event_images.all().delete()
                for key in request.FILES:
                    if key.startswith("event_images_"):
                        idx = key.split("_")[-1]
                        EventImage.objects.create(event=instance, image=request.FILES[key])

            #
            # Get existing image IDs that should be kept
            existing_image_ids = request.POST.getlist("existing_image_ids", [])

            # Delete images that are not in the existing_image_ids list
            instance.event_images.exclude(id__in=existing_image_ids).delete()

            # Add new images
            for key in request.FILES:
                if key.startswith("new_event_images_"):
                    EventImage.objects.create(
                        event=instance,
                        image=request.FILES[key],
                    )

            # Extract sponsor-related keys from request.POST
            sponsor_keys = [
                key
                for key in request.POST
                if key.startswith("event_sponsor_images_organization_")
            ]

            # Collect new sponsor data from the form
            new_sponsor_data = []
            for key in sponsor_keys:
                idx = key.split("_")[-1]
                organization_id = request.POST.get(f"event_sponsor_images_organization_{idx}")
                position = request.POST.get(f"event_sponsor_images_position_{idx}")
                image = request.FILES.get(f"event_sponsor_images_{idx}")  # Can be None

                if organization_id:  # Ensure organization_id is provided
                    new_sponsor_data.append(
                        {
                            "organization_id": int(organization_id),
                            "position": int(position) if position else None,
                            "image": image,
                        }
                    )

            # Get existing organization IDs from the event's sponsor images
            existing_organization_ids = set(
                instance.event_sponsor_images.values_list("organization_id", flat=True)
            )

            # Get new organization IDs from form data
            new_organization_ids = {data["organization_id"] for data in new_sponsor_data}

            # Identify added and removed organization IDs
            added_organization_ids = new_organization_ids - existing_organization_ids
            removed_organization_ids = existing_organization_ids - new_organization_ids

            # Update OrganizationStatistics for removed organizations (month-aware)
            event_date = getattr(instance, "start_date", None) or timezone.now().date()
            for org_id in removed_organization_ids:
                try:
                    org_user = OrganizationProfile.objects.get(id=org_id).user
                    stats, created = OrganizationStatistics.objects.get_or_create(
                        user=org_user,
                        year=event_date.year,
                        month=event_date.month,
                        defaults={"sponsored": 0},
                    )
                    if (
                        not created and stats.sponsored > 0
                    ):  # Ensure sponsored doesn't go negative
                        stats.sponsored -= 1
                        stats.save()
                except OrganizationProfile.DoesNotExist:
                    continue  # Skip if organization doesn't exist

            # Update OrganizationStatistics for added organizations (month-aware)
            for org_id in added_organization_ids:
                try:
                    org_user = OrganizationProfile.objects.get(id=org_id).user
                    stats, created = OrganizationStatistics.objects.get_or_create(
                        user=org_user,
                        year=event_date.year,
                        month=event_date.month,
                        defaults={"sponsored": 0},
                    )
                    if not created:
                        stats.sponsored += 0
                        stats.save()
                except OrganizationProfile.DoesNotExist:
                    continue  # Skip if organization doesn't exist

            # Update EventSponsorImage records
            # Instead of deleting all, update existing and create new ones
            existing_sponsor_images = {
                img.organization_id: img for img in instance.event_sponsor_images.all()
            }

            for data in new_sponsor_data:
                org_id = data["organization_id"]
                if org_id in existing_sponsor_images:
                    # Update existing sponsor image
                    sponsor_image = existing_sponsor_images[org_id]
                    sponsor_image.position = data["position"]
                    if data["image"]:  # Update image only if a new one is provided
                        sponsor_image.image = None
                    sponsor_image.save()
                else:
                    # Create new sponsor image
                    EventSponsorImage.objects.create(
                        event=instance,
                        organization=OrganizationProfile.objects.get(id=org_id),
                        position=data["position"],
                        image=None,
                    )

            # Delete sponsor images for removed organizations
            instance.event_sponsor_images.filter(
                organization_id__in=removed_organization_ids
            ).delete()

            instance.refresh_from_db()
            return instance
        except ValidationError as e:  # noqa
            raise  # Re-raise to be caught by viewset
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def get_event_type_display(self, obj):
        return MasterChoiceSerializer(obj.event_type).data if obj.event_type else None

    def get_is_creator(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False

        # Check if the current user is the creator of the event
        return obj.created_by.user == request.user

    def get_is_registered(self, obj):  # noqa
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False

        # Check if the user is registered for this event
        return EventRegistration.objects.filter(
            event=obj, user=request.user, is_deleted=False
        ).exists()

    def get_is_saved_to_calendar(self, obj):
        request = self.context.get("request")
        if not request or not hasattr(request, "user") or request.user.is_anonymous:
            return False

        # Check if the current user has saved this event to their calendar
        return MyCalendar.objects.filter(user=request.user, event=obj, is_saved=True).exists()


class EventRegistrationSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_name = serializers.SerializerMethodField(read_only=True)
    user_phone = serializers.CharField(source="user.phone_number", read_only=True)
    user_country_code = serializers.CharField(source="user.country_code", read_only=True)
    event_title = serializers.SerializerMethodField(read_only=True)
    payment_required = serializers.SerializerMethodField(read_only=True)
    payment_status_details = serializers.SerializerMethodField(read_only=True)
    full_name = serializers.SerializerMethodField()
    user_contact_number = serializers.SerializerMethodField()
    user = CustomUserSerializer(read_only=True)
    time_slot_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    is_user_attended = serializers.SerializerMethodField(read_only=True)
    volunteer_uuid = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = EventRegistration
        fields = [
            "id",
            "event",
            "event_title",
            "user",
            "user_email",
            "user_name",
            "user_phone",
            "user_country_code",
            "registration_date",
            "registration_status",
            "is_attended",
            "payment_status",
            "payment_status_details",
            "payment_required",
            "full_name",
            "user_contact_number",
            "time_slot_id",
            "time_slot",
            "is_user_attended",
            "volunteer_uuid",
        ]
        read_only_fields = [
            "id",
            "user",
            "registration_date",
            "registration_status",
            "is_attended",
            "payment_status",
            "time_slot",
        ]

    def get_volunteer_uuid(self, obj):
        try:
            if hasattr(obj.user, "volunteer_profile"):
                return str(obj.user.volunteer_profile.uuid)
            return None
        except Exception:
            return None

    def get_is_user_attended(self, obj):
        # Check if the user has attended today for this opportunity
        return EventOpportunityAttendance.objects.filter(
            registration=obj, attended_date=date.today(), is_attended=True
        ).exists()

    def get_user_contact_number(self, obj):
        if not obj.user.country_code:
            return obj.user.phone_number
        return f"{obj.user.country_code}{obj.user.phone_number}"

    def get_full_name(self, obj):
        return obj.user.get_full_name() if obj.user else None

    def get_user_name(self, obj):
        return f"{obj.user.first_name} {obj.user.last_name}".strip() or obj.user.email

    def get_event_title(self, obj):
        return obj.event.title_en or obj.event.title_ar

    def get_payment_required(self, obj):
        return obj.event.paid_registration

    def get_payment_status_details(self, obj):
        if obj.payment_status:
            # Get the display name from the choices
            status_display = dict(PaymentStatusChoices.choices).get(obj.payment_status)
            return {"status": obj.payment_status, "display": status_display}
        return None

    def validate(self, data):
        try:
            request = self.context.get("request")
            user = request.user
            event = data.get("event")
            time_slot_id = data.get("time_slot_id")

            if not user.volunteer_profile.is_verified:
                raise serializers.ValidationError(
                    {
                        "user": {
                            "en": "You must verify your account before registering for events.",
                            "ar": "يجب عليك التحقق من حسابك قبل التسجيل في الأحداث.",
                        }
                    }
                )

            if request.method == "POST":
                # 1. Check if user is the event creator
                if (
                    hasattr(user, "organizer_profile")
                    and event.created_by == user.organizer_profile
                ):
                    raise serializers.ValidationError(
                        {
                            "event": {
                                "en": "Event creators cannot register for their own events.",
                                "ar": "لا يمكن لمنشئي الحدث التسجيل في أحداثهم الخاصة.",
                            }
                        }
                    )

                # 2. Check if event is deleted
                if event.is_deleted:
                    raise serializers.ValidationError(
                        {
                            "event": {
                                "en": "Cannot register for a deleted event.",
                                "ar": "لا يمكن التسجيل في حدث محذوف.",
                            }
                        }
                    )

                # 3. Check if event requires registration
                if not event.registration_required:
                    raise serializers.ValidationError(
                        {
                            "event": {
                                "en": "This event does not require registration.",
                                "ar": "هذا الحدث لا يتطلب التسجيل.",
                            }
                        }
                    )

                # 4. Check if due date has passed

                current_datetime = datetime.now()

                if event.due_date.date() < current_datetime.date():
                    raise serializers.ValidationError(
                        {
                            "event": {
                                "en": f"Registration is closed. The due date ({event.due_date.date()}) has passed.",
                                "ar": f"انتهى التسجيل. لقد تجاوز الموعد النهائي ({event.due_date.date()}).",
                            }
                        }
                    )

                # 5. Check if event is in the future - compare dates correctly
                current_date = current_datetime.date()
                if event.start_date < current_date:
                    raise serializers.ValidationError(
                        {
                            "event": {
                                "en": "Cannot register for past events.",
                                "ar": "لا يمكن التسجيل في أحداث سابقة.",
                            }
                        }
                    )

                # 6. Check total registrations against participants_needed
                if event.participants_needed > 0:  # Only check if there's a limit
                    total_registrations = EventRegistration.objects.filter(
                        event=event, is_deleted=False
                    ).count()
                    remaining_slots = max(0, event.participants_needed - total_registrations)

                    if total_registrations >= event.participants_needed:
                        # Add remaining slots to the error context for consistent response
                        self._remaining_slots = 0
                        raise serializers.ValidationError(
                            {
                                "event": {
                                    "en": f"No remaining slots available for this event. All {event.participants_needed} spots are filled.",
                                    "ar": f"لا توجد فتحات متبقية لهذا الحدث. تم ملء جميع {event.participants_needed} الأماكن.",
                                }
                            }
                        )
                    # Store remaining slots for view to use in response
                    self._remaining_slots = remaining_slots

                # 7. Check for duplicate registration
                if EventRegistration.objects.filter(
                    user=user, event=event, is_deleted=False
                ).exists():
                    raise serializers.ValidationError(
                        {
                            "registration": {
                                "en": "You are already registered for this event.",
                                "ar": "أنت مسجل بالفعل لهذا الحدث.",
                            }
                        }
                    )

                # 8. Check age restrictions
                # if event.from_age or event.to_age:
                #     volunteer = user.volunteer_profile
                #     if not volunteer:
                #         raise serializers.ValidationError(
                #             {
                #                 "age": {
                #                     "en": "You must have a volunteer profile to register for this event.",
                #                     "ar": "يجب أن يكون لديك ملف متطوع للتسجيل في هذا الحدث.",
                #                 }
                #             }
                #         )
                #     age = calculate_age(user.birth_year)
                #     if event.from_age and age < event.from_age:
                #         raise serializers.ValidationError(
                #             {
                #                 "age": {
                #                     "en": f"You must be at least {event.from_age} years old to register for this event.",
                #                     "ar": f"يجب أن يكون عمرك {event.from_age} سنة على الأقل للتسجيل في هذا الحدث.",
                #                 }
                #             }
                #         )

                #     if event.to_age and age > event.to_age:
                #         raise serializers.ValidationError(
                #             {
                #                 "age": {
                #                     "en": f"You must be at most {event.to_age} years old to register for this event.",
                #                     "ar": f"يجب أن يكون عمرك {event.to_age} سنة على الأكثر للتسجيل في هذا الحدث.",
                #                 }
                #             }
                #         )

                # 9. Check gender restrictions
                if event.gender:
                    volunteer = user.volunteer_profile
                    if not volunteer:
                        raise serializers.ValidationError(
                            {
                                "gender": {
                                    "en": "You must have a volunteer profile to register for this event.",
                                    "ar": "يجب أن يكون لديك ملف متطوع للتسجيل في هذا الحدث.",
                                }
                            }
                        )

                    volunteer_gender = (
                        volunteer._gender.value_en.lower() if volunteer._gender else None
                    )

                    if not volunteer_gender:
                        raise serializers.ValidationError(
                            {
                                "gender": {
                                    "en": "Your gender is not set in your profile. Please update your profile.",
                                    "ar": "لم يتم تحديد جنسك في ملفك الشخصي. يرجى تحديث ملفك الشخصي.",
                                }
                            }
                        )

                    event_gender = event.gender.value_en.lower()

                    # Match logic: allow "both" or exact match
                    if event_gender != "both" and volunteer_gender != event_gender:
                        raise serializers.ValidationError(
                            {
                                "gender": {
                                    "en": "Your gender does not match the required gender for this event.",
                                    "ar": "جنسك لا يتطابق مع الجنس المطلوب لهذا الحدث.",
                                }
                            }
                        )

                # 10. Validate time_slot_id for events with "Fixed Date Entry" attendance type
                if (
                    event.attendance_type
                    and event.attendance_type.value_en == "Fixed Date Entry"
                ):
                    if not time_slot_id:
                        raise serializers.ValidationError(
                            {
                                "time_slot_id": {
                                    "en": "Time slot is required for this event.",
                                    "ar": "الفترة الزمنية مطلوبة لهذا الحدث.",
                                }
                            }
                        )

                    try:
                        time_slot = EventTimeSlot.objects.get(
                            id=time_slot_id,
                            event=event,
                            is_deleted=False,
                        )
                        data["time_slot"] = time_slot  # Link the time slot to the registration
                    except EventTimeSlot.DoesNotExist:
                        raise serializers.ValidationError(
                            {
                                "time_slot_id": {
                                    "en": "Invalid time slot for this event.",
                                    "ar": "فترة زمنية غير صالحة لهذا الحدث.",
                                }
                            }
                        )

                    # Check if the time slot has available capacity
                    registrations_count = EventRegistration.objects.filter(
                        event=event,
                        time_slot=time_slot,
                        is_deleted=False,
                    ).count()

                    if registrations_count >= time_slot.participants_needed:
                        raise serializers.ValidationError(
                            {
                                "time_slot_id": {
                                    "en": "This time slot is full.",
                                    "ar": "هذه الفترة الزمنية ممتلئة.",
                                }
                            }
                        )

            return data
        except ValidationError as e:  # noqa
            raise
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )

    def create(self, validated_data):
        try:
            user = self.context["request"].user
            validated_data["user"] = user

            # Ensure we use the proper field name for payment statuses
            event = validated_data["event"]

            if event.paid_registration:
                validated_data["payment_status"] = PaymentStatusChoices.PENDING
            else:
                validated_data[
                    "payment_status"
                ] = PaymentStatusChoices.PAID  # No payment needed

            # Use registration_status field
            validated_data["registration_status"] = "pending"

            # Remove time_slot_id from validated_data as we've already set time_slot
            validated_data.pop("time_slot_id", None)

            registration = EventRegistration.objects.create(**validated_data)
            return registration
        except Exception as e:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": str(e),
                        "ar": str(e),
                    }
                }
            )


class EventFeedbackSerializer(serializers.ModelSerializer):
    user = CustomUserSerializer(read_only=True)
    total_likes = serializers.SerializerMethodField(read_only=True)  # Add total likes field
    user_liked = serializers.SerializerMethodField(
        read_only=True
    )  # Check if user liked the feedback
    user_feedback = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = EventFeedback
        fields = [
            "id",
            "user",
            "event",
            "rating",
            "comment_en",
            "comment_ar",
            "primary_language",
            "total_likes",  # Include total likes in the response
            "created_at",
            "updated_at",
            "user_liked",  # Check if user liked the feedback
            "user_feedback",  # Check if user has provided feedback for this event
        ]
        read_only_fields = ["id", "user", "created_at", "updated_at"]

    def get_user_feedback(self, obj):
        user = self.context["request"].user
        if not user.is_authenticated:
            return False
        return EventFeedback.objects.filter(user=user, event=obj.event).exists()

    def get_total_likes(self, obj):
        # Calculate total likes for the feedback
        return obj.event_likes.filter(is_liked=True).count()

    def get_user_liked(self, obj):
        user = self.context["request"].user
        if not user.is_authenticated:
            return False
        return obj.event_likes.filter(user=user, is_liked=True).exists()

    def validate(self, data):
        return data

    def create(self, validated_data):
        primary_language = validated_data.get("primary_language")
        comment_en = validated_data.get("comment_en", "")
        comment_ar = validated_data.get("comment_ar", "")

        # Translate the comment based on the primary language
        if primary_language == "en" and not comment_ar:
            validated_data["comment_ar"] = translate_event_data(
                {"description_en": comment_en}, source_lang="en"
            ).get("description_ar", "")
        elif primary_language == "ar" and not comment_en:
            validated_data["comment_en"] = translate_event_data(
                {"description_ar": comment_ar}, source_lang="ar"
            ).get("description_en", "")

        return super().create(validated_data)


class EventFeedbackLikeSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventFeedbackLike
        fields = ["id", "user", "feedback", "is_liked", "created_at", "updated_at"]
        read_only_fields = ["id", "user", "created_at", "updated_at"]
