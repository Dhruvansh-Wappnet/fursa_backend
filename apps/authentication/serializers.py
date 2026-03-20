from __future__ import annotations

import random
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.db.models import Sum
from django.utils import timezone
from django.utils.timezone import now
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import ValidationError

from .constants import UserType
from apps.authentication.models import CustomUser as User
from apps.authentication.models import generate_manual_id
from apps.authentication.models import Interest
from apps.authentication.models import OTPVerification
from apps.authentication.models import TokenVerification
from apps.authentication.utils import send_account_activate_mail
from apps.authentication.utils import send_admin_notification_email
from apps.authentication.utils import send_forgot_password_mail
from apps.base.constants import VerificationType as vt
from apps.base.models import ExpiringToken
from apps.base.models import MasterChoice
from apps.base.serializers import MasterChoiceSerializer
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationDocument
from apps.organizationprofile.models import OrganizationProfile
from apps.volunteerprofile.models import VolunteerProfile


class UserSerializer(serializers.ModelSerializer):
    civil_id = serializers.CharField(
        max_length=12,
        required=False,
        allow_blank=True,
        error_messages={
            "max_length": "Civil ID must not exceed 12 characters",
        },
    )
    profile_pic = serializers.ImageField(required=False)
    is_social_login = serializers.BooleanField(read_only=True)
    volunteer_is_verified = serializers.BooleanField(required=False, write_only=True)
    is_verified = serializers.SerializerMethodField(read_only=True)
    user_type = serializers.ChoiceField(choices=UserType.choices, required=False)
    nickname = serializers.CharField(required=False, write_only=True)
    company_name = serializers.CharField(required=False, write_only=True)
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        write_only=True,
        required=False,
    )
    gender_display = serializers.SerializerMethodField()
    organization_id = serializers.IntegerField(write_only=True, required=False)
    organizer_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="org_type"),
        write_only=True,
        required=False,
    )
    organizer_type_display = serializers.SerializerMethodField()
    registration_number = serializers.CharField(required=False, write_only=True)
    license_number = serializers.CharField(required=False, write_only=True)
    documents = serializers.ListField(
        child=serializers.FileField(), required=False, write_only=True
    )
    latitude = serializers.FloatField(required=False)
    longitude = serializers.FloatField(required=False)
    country_code = serializers.CharField(max_length=5, required=False)
    birth_year = serializers.IntegerField(required=False)
    nationality = serializers.CharField(required=False)

    # Emergency contact fields (required for volunteers under 18)
    emergency_contact_name = serializers.CharField(
        max_length=100, required=False, allow_blank=True
    )
    emergency_contact_phone = serializers.CharField(
        max_length=20, required=False, allow_blank=True
    )
    emergency_contact_country_code = serializers.CharField(
        max_length=10, required=False, allow_blank=True
    )
    emergency_contact_civil_id = serializers.CharField(
        max_length=12, required=False, allow_blank=True
    )
    emergency_contact_relationship = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(
            choice_type__name="emergency_contact_relationship"
        ),
        required=False,
        allow_null=True,
    )
    emergency_contact_relationship_display = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "dob",
            "birth_year",
            "email",
            "password",
            "phone_number",
            "country_code",
            "profile_pic",
            "is_social_login",
            "is_verified",
            "volunteer_is_verified",
            "user_type",
            "nickname",
            "gender",
            "gender_display",
            "organization_id",
            "organizer_type",
            "organizer_type_display",
            "registration_number",
            "license_number",
            "documents",
            "latitude",
            "longitude",
            "nationality",
            "manual_id",
            "is_banned",
            "preferred_language",
            "company_name",
            "civil_id",
            "emergency_contact_name",
            "emergency_contact_phone",
            "emergency_contact_country_code",
            "emergency_contact_civil_id",
            "emergency_contact_relationship",
            "emergency_contact_relationship_display",
        ]
        extra_kwargs = {
            "password": {"write_only": True, "required": False},
            "first_name": {"required": False},
            "last_name": {"required": False},
            "birth_year": {"required": False},
            "email": {"required": False},
            "phone_number": {"required": False},
            "country_code": {"required": False},
            "profile_pic": {"required": False},
            "nationality": {"required": False},
            "manual_id": {"read_only": True, "required": False},
        }

    def get_gender_display(self, obj):
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile._gender:
            return MasterChoiceSerializer(obj.volunteer_profile._gender).data
        return None

    def get_organizer_type_display(self, obj):
        if hasattr(obj, "organizer_profile") and obj.organizer_profile._organizer_type:
            return MasterChoiceSerializer(obj.organizer_profile._organizer_type).data
        return None

    def get_emergency_contact_relationship_display(self, obj):
        if obj.emergency_contact_relationship:
            return MasterChoiceSerializer(obj.emergency_contact_relationship).data
        return None

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        request = self.context.get("request")
        if instance.is_social_login:
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            elif instance.social_profile_pic_url:
                ret["profile_pic"] = instance.social_profile_pic_url
        else:
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
        # if instance.user_type != UserType.VOLUNTEERS:
        #     ret.pop("is_verified", None)
        return ret

    def get_is_verified(self, obj):
        if obj.user_type == UserType.VOLUNTEERS and hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.is_verified
        elif obj.user_type == UserType.ORGANIZATIONS and hasattr(obj, "organizer_profile"):
            return (
                True
                if obj.organizer_profile.organization_status
                == OrganizationStatusChoices.APPROVED
                else False
            )
        return None

    def validate(self, attrs):
        # Civil ID validation: only required for volunteer user_type.
        user_type = attrs.get("user_type")
        civil_id_raw = attrs.get("civil_id")
        if user_type == UserType.VOLUNTEERS:
            civil_id = (civil_id_raw or "").strip()
            if not civil_id:
                raise ValidationError(
                    {"civil_id": {"en": "Civil ID is required", "ar": "الرقم المدني مطلوب"}}
                )
            if len(civil_id) > 12:
                raise ValidationError(
                    {
                        "civil_id": {
                            "en": "Civil ID must not exceed 12 characters",
                            "ar": "يجب ألا يتجاوز الرقم المدني 12 حرفًا",
                        }
                    }
                )
            if User.objects.filter(civil_id=civil_id).exists():
                raise ValidationError(
                    {
                        "civil_id": {
                            "en": "This Civil ID is already registered.",
                            "ar": "هذا الرقم المدني مسجل بالفعل.",
                        }
                    }
                )
            attrs["civil_id"] = civil_id
        else:
            # For non-volunteer (e.g., organization) users, accept civil_id if provided but do not require it
            if civil_id_raw is not None:
                civil_id = (civil_id_raw or "").strip()
                if civil_id == "":
                    attrs.pop("civil_id", None)
                else:
                    if len(civil_id) > 12:
                        raise ValidationError(
                            {
                                "civil_id": {
                                    "en": "Civil ID must not exceed 12 characters",
                                    "ar": "يجب ألا يتجاوز الرقم المدني 12 حرفًا",
                                }
                            }
                        )
                    if User.objects.filter(civil_id=civil_id).exists():
                        raise ValidationError(
                            {
                                "civil_id": {
                                    "en": "This Civil ID is already registered.",
                                    "ar": "هذا الرقم المدني مسجل بالفعل.",
                                }
                            }
                        )
                    attrs["civil_id"] = civil_id
        email = attrs.get("email")
        if not email:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "Email is required.",
                        "ar": "البريد الإلكتروني مطلوب.",
                    }
                }
            )

        # Normalize
        email = email.lower()
        attrs["email"] = email

        if email and User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": f"User already exists with the email '{email}'.",
                        "ar": f"يوجد مستخدم بالفعل بالبريد الإلكتروني '{email}'.",
                    }
                }
            )
        if email:
            username = email.split("@")[0]
            rand_digit = ""
            while True:
                potential_username = username + rand_digit
                if not User.objects.filter(username=potential_username).exists():
                    username = potential_username
                    break
                rand_digit = str(random.randint(100, 999))
            attrs["username"] = username
        password = attrs.get("password")
        if password:
            if len(password) < 8:
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Password must be at least 8 characters long.",
                            "ar": "يجب أن تكون كلمة المرور مكونة من 8 أحرف على الأقل.",
                        }
                    }
                )
            if not any(char.isupper() for char in password) or not any(
                char.isdigit() for char in password
            ):
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Password must contain at least one uppercase letter and one number.",
                            "ar": "يجب أن تحتوي كلمة المرور على حرف كبير واحد على الأقل ورقم واحد.",
                        }
                    }
                )

        # Validate emergency contact fields for volunteers under 18
        user_type = attrs.get("user_type")
        dob = attrs.get("dob")

        if user_type == UserType.VOLUNTEERS and dob:
            # Calculate age from DOB
            from datetime import date

            if isinstance(dob, str):
                from datetime import datetime

                dob = datetime.strptime(dob, "%Y-%m-%d").date()

            today = date.today()
            age = today.year - dob.year
            # Adjust age if birthday hasn't occurred yet this year
            if (today.month, today.day) < (dob.month, dob.day):
                age -= 1

            # If volunteer is under 18, emergency contact fields are required
            if age < 18:
                import re

                errors = {}

                # Validate emergency_contact_name
                emergency_contact_name = attrs.get("emergency_contact_name", "").strip()
                if not emergency_contact_name:
                    errors["emergency_contact_name"] = {
                        "en": "Emergency contact name is required for volunteers under 18.",
                        "ar": "اسم جهة الاتصال في حالات الطوارئ مطلوب للمتطوعين تحت سن 18.",
                    }
                elif len(emergency_contact_name) > 100:
                    errors["emergency_contact_name"] = {
                        "en": "Emergency contact name cannot exceed 100 characters.",
                        "ar": "لا يمكن أن يتجاوز اسم جهة الاتصال في حالات الطوارئ 100 حرف.",
                    }

                # Validate emergency_contact_phone
                emergency_contact_phone = attrs.get("emergency_contact_phone", "").strip()
                if not emergency_contact_phone:
                    errors["emergency_contact_phone"] = {
                        "en": "Emergency contact phone number is required for volunteers under 18.",
                        "ar": "رقم هاتف جهة الاتصال في حالات الطوارئ مطلوب للمتطوعين تحت سن 18.",
                    }

                # Validate emergency_contact_country_code
                emergency_contact_country_code = attrs.get(
                    "emergency_contact_country_code", ""
                ).strip()
                if not emergency_contact_country_code:
                    errors["emergency_contact_country_code"] = {
                        "en": "Emergency contact country code is required for volunteers under 18.",
                        "ar": "رمز البلد لجهة الاتصال في حالات الطوارئ مطلوب للمتطوعين تحت سن 18.",
                    }

                # Validate emergency_contact_civil_id
                emergency_contact_civil_id = attrs.get(
                    "emergency_contact_civil_id", ""
                ).strip()
                if not emergency_contact_civil_id:
                    errors["emergency_contact_civil_id"] = {
                        "en": "Emergency contact civil ID is required for volunteers under 18.",
                        "ar": "الرقم المدني لجهة الاتصال في حالات الطوارئ مطلوب للمتطوعين تحت سن 18.",
                    }
                elif not re.match(r"^[23]\d{11}$", emergency_contact_civil_id):
                    errors["emergency_contact_civil_id"] = {
                        "en": "Civil ID must be exactly 12 digits and start with 2 or 3.",
                        "ar": "يجب أن يكون الرقم المدني 12 رقمًا بالضبط ويبدأ بـ 2 أو 3.",
                    }

                # Validate emergency_contact_relationship
                emergency_contact_relationship = attrs.get("emergency_contact_relationship")
                if not emergency_contact_relationship:
                    errors["emergency_contact_relationship"] = {
                        "en": "Emergency contact relationship is required for volunteers under 18.",
                        "ar": "علاقة جهة الاتصال في حالات الطوارئ مطلوبة للمتطوعين تحت سن 18.",
                    }

                if errors:
                    raise ValidationError(errors)

        return super().validate(attrs)

    def is_valid_password(self, password):
        if len(password) < 8:
            return False
        if not any(char.isupper() for char in password):
            return False
        if not any(char.isdigit() for char in password):
            return False
        return True

    def create(self, validated_data):
        user_type = validated_data.pop("user_type", None)
        nickname = validated_data.pop("nickname", None)
        gender = validated_data.pop("gender", None)
        organization_id = validated_data.pop("organization_id", None)
        organizer_type = validated_data.pop("organizer_type", None)
        company_name = validated_data.pop("company_name", None)
        latitude = validated_data.pop("latitude", None)
        longitude = validated_data.pop("longitude", None)
        registration_number = validated_data.pop("registration_number", None)
        license_number = validated_data.pop("license_number", None)
        documents = validated_data.pop("documents", [])
        volunteer_is_verified = validated_data.pop("volunteer_is_verified", False)
        country_code = validated_data.pop("country_code", None)
        nationality = validated_data.pop("nationality", None)

        # Pop emergency contact fields
        emergency_contact_name = validated_data.pop("emergency_contact_name", None)
        emergency_contact_phone = validated_data.pop("emergency_contact_phone", None)
        emergency_contact_country_code = validated_data.pop(
            "emergency_contact_country_code", None
        )
        emergency_contact_civil_id = validated_data.pop("emergency_contact_civil_id", None)
        emergency_contact_relationship = validated_data.pop(
            "emergency_contact_relationship", None
        )

        validated_data["is_active"] = False

        if validated_data.get("dob"):
            dob = validated_data["dob"]
            if isinstance(dob, str):
                # Convert string to date object
                from datetime import datetime

                dob = datetime.strptime(dob, "%Y-%m-%d").date()
            validated_data["birth_year"] = dob.year if dob else None

        birth_year = validated_data.pop("birth_year", None)
        dob = validated_data.pop("dob", None)

        user = User.objects.create_user(**validated_data, user_type=user_type)
        user.manual_id = generate_manual_id()
        user.dob = dob
        user.birth_year = birth_year
        user.country_code = country_code
        user.nationality = nationality

        # Save emergency contact fields
        user.emergency_contact_name = emergency_contact_name
        user.emergency_contact_phone = emergency_contact_phone
        user.emergency_contact_country_code = emergency_contact_country_code
        user.emergency_contact_civil_id = emergency_contact_civil_id
        user.emergency_contact_relationship = emergency_contact_relationship

        # If this is an organization user and company_name provided, populate first_name and last_name
        if user_type == UserType.ORGANIZATIONS and company_name:
            name_parts = company_name.strip().split(None, 1)
            user.first_name = name_parts[0]
            user.last_name = name_parts[1] if len(name_parts) > 1 else ""

        user.save()

        if user_type == UserType.VOLUNTEERS:
            VolunteerProfile.objects.create(
                user=user,
                nickname=nickname,
                _gender=gender,
                is_verified=volunteer_is_verified,
                organization=organization_id,
                is_public=True,
            )
        elif user_type == UserType.ORGANIZATIONS:
            organizer_profile = OrganizationProfile.objects.create(
                user=user,
                nickname=nickname,
                _organizer_type=organizer_type,
                registration_number=registration_number,
                license_number=license_number,
                company_name=company_name,
                latitude=latitude,
                longitude=longitude,
            )
            for document in documents:
                OrganizationDocument.objects.create(
                    organizer_profile=organizer_profile, document=document
                )

            # Send admin notification
            try:
                deep_link = (
                    f"{settings.BACKEND_HOST}/admin/organizationprofile/organizationprofile/"
                )
                send_admin_notification_email(
                    template_name="admin_notification_new_entity",
                    context_data={
                        "entity_name": organizer_profile.company_name
                        or organizer_profile.nickname
                        or user.email
                    },
                    deep_link=deep_link,
                )
            except Exception as e:
                print(f"Error sending notification: {e}")

        send_account_activate_mail(user)
        return user


class BaseEmailSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)

    def validate(self, attrs):
        email = attrs.get("email")
        user = User.objects.filter(email__iexact=email).last()
        if not user:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": f"User with email '{email}' does not exist.",
                        "ar": f"لم يتم العثور على مستخدم بالبريد الإلكتروني '{email}'.",
                    }
                }
            )
        if not user.is_active:
            send_account_activate_mail(user)
            message = {
                "en": "OTP is sent to the email address."
                if settings.AUTHENTICATION_METHOD == "OTP"
                else "Account activation link is sent to the email address.",
                "ar": "تم إرسال OTP إلى عنوان البريد الإلكتروني."
                if settings.AUTHENTICATION_METHOD == "OTP"
                else "تم إرسال رابط تفعيل الحساب إلى عنوان البريد الإلكتروني.",
            }
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": f"User with email '{email}' is not active. {message['en']}",
                        "ar": f"المستخدم بالبريد الإلكتروني '{email}' غير نشط. {message['ar']}",
                    }
                }
            )
        attrs["user"] = user
        return attrs


class LoginSerializer(BaseEmailSerializer):
    password = serializers.CharField(required=True)
    is_opportunity = serializers.BooleanField(required=False)
    rememberMe = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        user: User = attrs.get("user")
        password = attrs.get("password")
        remember_me = attrs.get("rememberMe", False)
        is_opportunity = attrs.get("is_opportunity", False)
        if user.is_social_login:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "This account was created using a social login. "
                        "Please log in using your social account.",
                        "ar": "تم إنشاء هذا الحساب باستخدام تسجيل الدخول الاجتماعي. "
                        "يرجى تسجيل الدخول باستخدام حسابك الاجتماعي.",
                    }
                }
            )
        if is_opportunity:
            if user.user_type != UserType.VOLUNTEERS:
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Only volunteers are allowed to login.",
                            "ar": "يسمح فقط للمتطوعين بتسجيل الدخول.",
                        }
                    }
                )
        credentials = {"username": user.email, "password": password}
        user = authenticate(request=None, **credentials)
        if not user:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "Invalid password.",
                        "ar": "كلمة المرور غير صحيحة.",
                    }
                }
            )
        attrs["rememberMe"] = remember_me
        return attrs


class ForgotPasswordSerializer(BaseEmailSerializer):
    def validate(self, attrs):
        attrs = super().validate(attrs)
        user = attrs.pop("user")
        if user.is_social_login:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "Password reset is not allowed for social media accounts.",
                        "ar": "إعادة تعيين كلمة المرور غير مسموح بها لحسابات وسائل التواصل الاجتماعي.",
                    }
                }
            )
        send_forgot_password_mail(user)
        return attrs


class ChangePasswordSerializer(BaseEmailSerializer):
    token = serializers.CharField(required=False)
    password = serializers.CharField(required=True)
    old_password = serializers.CharField(required=False)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        token = attrs.get("token")
        password = attrs.get("password")
        old_password = attrs.get("old_password")
        if not old_password and not password:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": "Invalid params.",
                        "ar": "معلمات غير صالحة.",
                    }
                }
            )
        user: User = attrs.get("user")
        if user.is_social_login:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "Password reset is not allowed for social media accounts.",
                        "ar": "إعادة تعيين كلمة المرور غير مسموح بها لحسابات وسائل التواصل الاجتماعي.",
                    }
                }
            )
        if password:
            if len(password) < 8:
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Password must be at least 8 characters long.",
                            "ar": "يجب أن تكون كلمة المرور مكونة من 8 أحرف على الأقل.",
                        }
                    }
                )
            if not any(char.isupper() for char in password) or not any(
                char.isdigit() for char in password
            ):
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Password must contain at least one uppercase letter and one number.",
                            "ar": "يجب أن تحتوي كلمة المرور على حرف كبير واحد على الأقل ورقم واحد.",
                        }
                    }
                )
        if old_password:
            if user.check_password(old_password):
                user.set_password(password)
                user.save()
                return attrs
        instance = TokenVerification.objects.filter(
            user=user,
            token=token,
            verification_type=vt.FORGOT_PASSWORD,
            is_used=False,
        ).first()
        if token:
            if not instance or instance.is_expired():
                raise ValidationError(
                    {
                        "non_field_errors": {
                            "en": "Token is expired, please try again.",
                            "ar": "انتهت صلاحية الرمز، يرجى المحاولة مرة أخرى.",
                        }
                    }
                )
            instance.is_used = True
            instance.save()
        user.password_length = len(password)
        user.set_password(password)
        user.save()
        return attrs

    def is_valid_password(self, password):
        if len(password) < 8:
            return False
        if not any(char.isupper() for char in password):
            return False
        if not any(char.isdigit() for char in password):
            return False
        return True


class VerifyAccountOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    verify_type = serializers.CharField(required=True)
    otp = serializers.CharField(max_length=6, required=True)
    token: str = ""
    user_id: int

    def validate(self, attrs):
        attrs = super().validate(attrs)
        email = attrs.get("email")
        verify_type = attrs.get("verify_type")
        otp = attrs.get("otp")
        user = User.objects.filter(email__iexact=email).last()
        self.user_id = user.id
        if not user:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": f"User with email '{email}' does not exist.",
                        "ar": f"لم يتم العثور على مستخدم بالبريد الإلكتروني '{email}'.",
                    }
                }
            )
        otp_db = OTPVerification.objects.filter(
            otp=otp,
            user=user,
            verification_type=(
                vt.ACCOUNT_ACTIVATION if verify_type == "register" else vt.FORGOT_PASSWORD
            ),
        ).last()
        if not otp_db:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "Invalid OTP provided.",
                        "ar": "OTP غير صالح.",
                    }
                }
            )
        if otp_db.is_used:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "OTP is already used, please resend again.",
                        "ar": "تم استخدام OTP بالفعل، يرجى إعادة الإرسال مرة أخرى.",
                    }
                }
            )
        if otp_db.is_expired():
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": f"'{otp_db.otp}' OTP is expired, please try again.",
                        "ar": f"انتهت صلاحية OTP '{otp_db.otp}'، يرجى المحاولة مرة أخرى.",
                    }
                }
            )
        otp_db.is_used = True
        otp_db.save()
        if verify_type == "register":
            self.verify_registraion_otp(user)
        else:
            self.verify_change_password_otp(user)
        return attrs

    def verify_change_password_otp(self, user):
        token = TokenVerification.objects.create(
            user=user, verification_type=vt.FORGOT_PASSWORD
        )
        self.token = token.token

    def verify_registraion_otp(self, user):
        user.is_active = True
        user.save()

        # If user has a volunteer profile, also verify it
        if hasattr(user, "volunteer_profile"):
            volunteer_profile = user.volunteer_profile
            volunteer_profile.is_verified = True
            volunteer_profile.save()

        # Delete old tokens from both tables if any
        Token.objects.filter(user=user).delete()
        ExpiringToken.objects.filter(
            token_ptr_id__in=Token.objects.filter(user=user).values("key")
        ).delete()

        # Create new token with expiration logic
        expires_at = timezone.now() + timedelta(days=30)  # or 7, or config-driven
        auth_token = ExpiringToken.objects.create(user=user, expires_at=expires_at)

        self.token = auth_token.key


class ResendOtpSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    resend_type = serializers.CharField(required=True)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        email = attrs.get("email")
        resend_type = attrs.get("resend_type")
        user = User.objects.filter(email__iexact=email).first()
        if not user:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": f"User with email '{email}' does not exist.",
                        "ar": f"لم يتم العثور على مستخدم بالبريد الإلكتروني '{email}'.",
                    }
                }
            )
        if resend_type == "register":
            self.resend_otp_for_registration(user)
        else:
            self.resend_otp_for_password(user)
        return attrs

    def resend_otp_for_password(self, user):
        send_forgot_password_mail(user)

    def resend_otp_for_registration(self, user):
        if user.is_active:
            raise ValidationError(
                {
                    "non_field_errors": {
                        "en": "User is already active.",
                        "ar": "المستخدم نشط بالفعل.",
                    }
                }
            )
        send_account_activate_mail(user)


class AccountInfoSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField(read_only=True)
    profile_pic = serializers.ImageField(allow_empty_file=True, required=False)
    email = serializers.EmailField(required=False)
    country_code = serializers.CharField(required=False)
    birth_year = serializers.IntegerField(required=False)
    nationality = serializers.CharField(required=False)
    gender_display = serializers.SerializerMethodField()
    emergency_contact_relationship_display = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "profile_pic",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "phone_number",
            "country_code",
            "birth_year",
            "password",
            "manual_id",
            "user_type",
            "password_length",
            "nationality",
            "gender_display",
            "preferred_language",
            "civil_id",
            "emergency_contact_name",
            "emergency_contact_phone",
            "emergency_contact_country_code",
            "emergency_contact_civil_id",
            "emergency_contact_relationship",
            "emergency_contact_relationship_display",
        ]
        extra_kwargs = {
            "password": {"read_only": True},
            "manual_id": {"read_only": True},
            "user_type": {"read_only": True},
            "birth_year": {"required": False},
            "country_code": {"required": False},
            "nationality": {"required": False},
            "preferred_language": {"required": False},
        }

    def get_gender_display(self, obj):
        try:
            volunteer_profile = obj.volunteer_profile
            if volunteer_profile._gender:
                return {
                    "id": volunteer_profile._gender.id,
                    "choice_type": volunteer_profile._gender.choice_type.name,
                    "value_en": volunteer_profile._gender.value_en,
                    "value_ar": volunteer_profile._gender.value_ar,
                }
            return None
        except VolunteerProfile.DoesNotExist:
            return None

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_emergency_contact_relationship_display(self, obj):
        if obj.emergency_contact_relationship:
            return MasterChoiceSerializer(obj.emergency_contact_relationship).data
        return None

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        request = self.context.get("request")
        if instance.is_social_login:
            if instance.profile_pic:
                representation["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            elif instance.social_profile_pic_url:
                representation["profile_pic"] = instance.social_profile_pic_url
            else:
                representation["profile_pic"] = None
        else:
            if instance.profile_pic:
                representation["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            else:
                representation["profile_pic"] = None
        return representation


class SocialAuthSerializer(serializers.ModelSerializer):
    # Make civil_id optional for social login requests so existing users can login without it.
    civil_id = serializers.CharField(
        max_length=12,
        required=False,
        allow_blank=True,
        error_messages={
            "max_length": "Civil ID must not exceed 12 characters",
        },
    )
    email = serializers.EmailField(validators=[])
    is_new_user = serializers.SerializerMethodField(read_only=True)
    manual_id = serializers.CharField(read_only=True)
    organization_id = serializers.IntegerField(write_only=True, required=False)
    volunteer_is_verified = serializers.BooleanField(required=False, write_only=True)
    is_verified = serializers.SerializerMethodField(read_only=True)
    is_banned = serializers.BooleanField(read_only=True)
    nickname = serializers.CharField(required=False, allow_blank=True)
    gender = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="gender"),
        write_only=True,
        required=False,
    )
    gender_display = serializers.SerializerMethodField()
    birth_year = serializers.IntegerField(required=False, allow_null=True)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    country_code = serializers.CharField(max_length=5, required=False, allow_blank=True)
    organizer_type = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="org_type"),
        write_only=True,
        required=False,
    )
    organizer_type_display = serializers.SerializerMethodField()
    registration_number = serializers.CharField(required=False, allow_blank=True)
    license_number = serializers.CharField(required=False, allow_blank=True)
    documents = serializers.ListField(
        child=serializers.FileField(), required=False, write_only=True
    )
    social_profile_pic_url = serializers.URLField(required=False, allow_null=True)
    latitude = serializers.FloatField(required=False)
    longitude = serializers.FloatField(required=False)
    nationality = serializers.CharField(required=False)
    company_name = serializers.CharField(required=False, allow_blank=True)

    # Emergency contact fields (required for volunteers under 18)
    emergency_contact_name = serializers.CharField(
        max_length=100, required=False, allow_blank=True
    )
    emergency_contact_phone = serializers.CharField(
        max_length=20, required=False, allow_blank=True
    )
    emergency_contact_country_code = serializers.CharField(
        max_length=10, required=False, allow_blank=True
    )
    emergency_contact_civil_id = serializers.CharField(
        max_length=12, required=False, allow_blank=True
    )
    emergency_contact_relationship = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(
            choice_type__name="emergency_contact_relationship"
        ),
        required=False,
        allow_null=True,
    )
    emergency_contact_relationship_display = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "first_name",
            "last_name",
            "email",
            "social_profile_pic_url",
            "social_media_id",
            "social_media_provider",
            "user_type",
            "manual_id",
            "is_new_user",
            "organization_id",
            "nickname",
            "gender",
            "gender_display",
            "dob",
            "birth_year",
            "phone_number",
            "country_code",
            "organizer_type",
            "organizer_type_display",
            "registration_number",
            "license_number",
            "documents",
            "volunteer_is_verified",
            "is_verified",
            "is_banned",
            "latitude",
            "longitude",
            "nationality",
            "preferred_language",
            "company_name",
            "civil_id",
            "emergency_contact_name",
            "emergency_contact_phone",
            "emergency_contact_country_code",
            "emergency_contact_civil_id",
            "emergency_contact_relationship",
            "emergency_contact_relationship_display",
        )
        extra_kwargs = {
            "social_profile_pic_url": {"required": False},
            "social_media_id": {"required": False},
            "social_media_provider": {"required": True},
            "user_type": {"required": False, "allow_null": True},
            "birth_year": {"required": False},
            "country_code": {"required": False},
            "nationality": {"required": False},
        }

    def get_gender_display(self, obj):
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile._gender:
            return MasterChoiceSerializer(obj.volunteer_profile._gender).data
        return None

    def get_organizer_type_display(self, obj):
        if hasattr(obj, "organizer_profile") and obj.organizer_profile._organizer_type:
            return MasterChoiceSerializer(obj.organizer_profile._organizer_type).data
        return None

    def get_emergency_contact_relationship_display(self, obj):
        if obj.emergency_contact_relationship:
            return MasterChoiceSerializer(obj.emergency_contact_relationship).data
        return None

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        request = self.context.get("request")
        if instance.is_social_login:
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
            elif instance.social_profile_pic_url:
                ret["profile_pic"] = instance.social_profile_pic_url
        else:
            if instance.profile_pic:
                ret["profile_pic"] = (
                    request.build_absolute_uri(instance.profile_pic.url)
                    if request
                    else instance.profile_pic.url
                )
        if instance.user_type == UserType.VOLUNTEERS and hasattr(
            instance, "volunteer_profile"
        ):
            ret["volunteer"] = {
                "id": instance.volunteer_profile.id,
                "organization_id": instance.volunteer_profile.organization.id
                if instance.volunteer_profile.organization
                else None,
                "is_verified": instance.volunteer_profile.is_verified,
                "is_public": instance.volunteer_profile.is_public,
            }
        elif instance.user_type == UserType.ORGANIZATIONS and hasattr(
            instance, "organizer_profile"
        ):
            ret["organization"] = {
                "id": instance.organizer_profile.id,
                "organization_status": instance.organizer_profile.organization_status,
            }
        return ret

    def get_is_verified(self, obj):
        if obj.user_type == UserType.VOLUNTEERS and hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.is_verified
        elif obj.user_type == UserType.ORGANIZATIONS and hasattr(obj, "organizer_profile"):
            return (
                True
                if obj.organizer_profile.organization_status
                == OrganizationStatusChoices.APPROVED
                else False
            )
        return None

    def get_is_new_user(self, obj):
        return getattr(obj, "_is_new_user", False)

    def get_token(self, obj):
        return obj.auth_token if hasattr(obj, "auth_token") else None

    def validate_email(self, value):
        return value.lower()

    def validate(self, data):
        email = data.get("email")
        user_type = data.get("user_type")
        user = User.objects.filter(email__iexact=email).first()

        # If this is a new user (no existing user found) and user_type is volunteer, civil_id is required.
        if not user:
            if user_type == UserType.VOLUNTEERS:
                civil_id = data.get("civil_id", "").strip()
                if not civil_id:
                    raise ValidationError(
                        {
                            "civil_id": {
                                "en": "Civil ID is required",
                                "ar": "الرقم المدني مطلوب",
                            }
                        }
                    )
                if len(civil_id) > 12:
                    raise ValidationError(
                        {
                            "civil_id": {
                                "en": "Civil ID must not exceed 12 characters",
                                "ar": "يجب ألا يتجاوز الرقم المدني 12 حرفًا",
                            }
                        }
                    )
                if User.objects.filter(civil_id=civil_id).exists():
                    raise ValidationError(
                        {
                            "civil_id": {
                                "en": "This Civil ID is already registered.",
                                "ar": "هذا الرقم المدني مسجل بالفعل.",
                            }
                        }
                    )
                data["civil_id"] = civil_id
            else:
                # New non-volunteer users: accept civil_id if provided but do not require it
                civil_id_raw = data.get("civil_id")
                if civil_id_raw is not None:
                    civil_id = (civil_id_raw or "").strip()
                    if civil_id == "":
                        data.pop("civil_id", None)
                    else:
                        if len(civil_id) > 12:
                            raise ValidationError(
                                {
                                    "civil_id": {
                                        "en": "Civil ID must not exceed 12 characters",
                                        "ar": "يجب ألا يتجاوز الرقم المدني 12 حرفًا",
                                    }
                                }
                            )
                        if User.objects.filter(civil_id=civil_id).exists():
                            raise ValidationError(
                                {
                                    "civil_id": {
                                        "en": "This Civil ID is already registered.",
                                        "ar": "هذا الرقم المدني مسجل بالفعل.",
                                    }
                                }
                            )
                        data["civil_id"] = civil_id
        else:
            # Existing users: do not enforce civil_id presence. If provided, normalize it.
            civil_id = data.get("civil_id")
            if civil_id is not None:
                civil_id = civil_id.strip()
                if civil_id == "":
                    data.pop("civil_id", None)
                else:
                    if len(civil_id) > 12:
                        raise ValidationError(
                            {
                                "civil_id": {
                                    "en": "Civil ID must not exceed 12 characters",
                                    "ar": "يجب ألا يتجاوز الرقم المدني 12 حرفًا",
                                }
                            }
                        )
                    if User.objects.filter(civil_id=civil_id).exclude(email__iexact=email).exists():
                        raise ValidationError(
                            {
                                "civil_id": {
                                    "en": "This Civil ID is already registered.",
                                    "ar": "هذا الرقم المدني مسجل بالفعل.",
                                }
                            }
                        )
                    data["civil_id"] = civil_id
        if not user and user_type is None:
            raise serializers.ValidationError(
                {
                    "non_field_errors": {
                        "en": "This field is required for new users.",
                        "ar": "هذه الحقل مطلوب للمستخدمين الجدد.",
                    }
                }
            )

        # Validate emergency contact fields for volunteers under 18
        dob = data.get("dob")

        if user_type == UserType.VOLUNTEERS and dob:
            # Calculate age from DOB
            from datetime import date

            if isinstance(dob, str):
                from datetime import datetime

                dob = datetime.strptime(dob, "%Y-%m-%d").date()

            today = date.today()
            age = today.year - dob.year
            # Adjust age if birthday hasn't occurred yet this year
            if (today.month, today.day) < (dob.month, dob.day):
                age -= 1

            # If volunteer is under 18, emergency contact fields are required
            if age < 18:
                import re

                errors = {}

                # Validate emergency_contact_name
                emergency_contact_name = data.get("emergency_contact_name", "").strip()
                if not emergency_contact_name:
                    errors["emergency_contact_name"] = {
                        "en": "Emergency contact name is required for volunteers under 18.",
                        "ar": "اسم جهة الاتصال في حالات الطوارئ مطلوب للمتطوعين تحت سن 18.",
                    }
                elif len(emergency_contact_name) > 100:
                    errors["emergency_contact_name"] = {
                        "en": "Emergency contact name cannot exceed 100 characters.",
                        "ar": "لا يمكن أن يتجاوز اسم جهة الاتصال في حالات الطوارئ 100 حرف.",
                    }

                # Validate emergency_contact_phone
                emergency_contact_phone = data.get("emergency_contact_phone", "").strip()
                if not emergency_contact_phone:
                    errors["emergency_contact_phone"] = {
                        "en": "Emergency contact phone number is required for volunteers under 18.",
                        "ar": "رقم هاتف جهة الاتصال في حالات الطوارئ مطلوب للمتطوعين تحت سن 18.",
                    }

                # Validate emergency_contact_country_code
                emergency_contact_country_code = data.get(
                    "emergency_contact_country_code", ""
                ).strip()
                if not emergency_contact_country_code:
                    errors["emergency_contact_country_code"] = {
                        "en": "Emergency contact country code is required for volunteers under 18.",
                        "ar": "رمز البلد لجهة الاتصال في حالات الطوارئ مطلوب للمتطوعين تحت سن 18.",
                    }

                # Validate emergency_contact_civil_id
                emergency_contact_civil_id = data.get("emergency_contact_civil_id", "").strip()
                if not emergency_contact_civil_id:
                    errors["emergency_contact_civil_id"] = {
                        "en": "Emergency contact civil ID is required for volunteers under 18.",
                        "ar": "الرقم المدني لجهة الاتصال في حالات الطوارئ مطلوب للمتطوعين تحت سن 18.",
                    }
                elif not re.match(r"^[23]\d{11}$", emergency_contact_civil_id):
                    errors["emergency_contact_civil_id"] = {
                        "en": "Civil ID must be exactly 12 digits and start with 2 or 3.",
                        "ar": "يجب أن يكون الرقم المدني 12 رقمًا بالضبط ويبدأ بـ 2 أو 3.",
                    }

                # Validate emergency_contact_relationship
                emergency_contact_relationship = data.get("emergency_contact_relationship")
                if not emergency_contact_relationship:
                    errors["emergency_contact_relationship"] = {
                        "en": "Emergency contact relationship is required for volunteers under 18.",
                        "ar": "علاقة جهة الاتصال في حالات الطوارئ مطلوبة للمتطوعين تحت سن 18.",
                    }

                if errors:
                    raise ValidationError(errors)

        return data

    def create(self, validated_data):
        email = validated_data.get("email")
        user_type = validated_data.get("user_type")
        volunteer_is_verified = validated_data.pop("volunteer_is_verified", False)  # noqa
        organization_id = validated_data.pop("organization_id", None)
        profile_pic = validated_data.pop("social_profile_pic_url", None)
        country_code = validated_data.pop("country_code", None)
        nationality = validated_data.pop("nationality", None)

        if validated_data.get("dob"):
            dob = validated_data["dob"]
            if isinstance(dob, str):
                # Convert string to date object
                from datetime import datetime

                dob = datetime.strptime(dob, "%Y-%m-%d").date()
            validated_data["birth_year"] = dob.year if dob else None

        birth_year = validated_data.pop("birth_year", None)
        dob = validated_data.pop("dob", None)

        # Pop emergency contact fields
        emergency_contact_name = validated_data.pop("emergency_contact_name", None)
        emergency_contact_phone = validated_data.pop("emergency_contact_phone", None)
        emergency_contact_country_code = validated_data.pop(
            "emergency_contact_country_code", None
        )
        emergency_contact_civil_id = validated_data.pop("emergency_contact_civil_id", None)
        emergency_contact_relationship = validated_data.pop(
            "emergency_contact_relationship", None
        )

        nickname = validated_data.pop("nickname", "")
        volunteer_data = {
            "nickname": nickname,
            "_gender": validated_data.pop("gender", None),
        }
        organization_data = {
            "nickname": nickname,
            "_organizer_type": validated_data.pop("organizer_type", None),
            "registration_number": validated_data.pop("registration_number", ""),
            "license_number": validated_data.pop("license_number", ""),
            "latitude": validated_data.pop("latitude", None),
            "longitude": validated_data.pop("longitude", None),
            "documents": validated_data.pop("documents", []),
            "company_name": validated_data.pop("company_name", None),
        }

        user = User.objects.filter(email=email).first()
        if user:
            if not user.is_social_login:
                raise serializers.ValidationError(
                    {
                        "non_field_errors": {
                            "en": "This email is already registered with password authentication. "
                            "Please log in with your credentials.",
                            "ar": "هذا البريد الإلكتروني مسجل بالفعل باستخدام مصادقة كلمة المرور. "
                            "يرجى تسجيل الدخول باستخدام بيانات الاعتماد الخاصة بك.",
                        }
                    }
                )
            if user.social_media_id != validated_data.get("social_media_id"):
                raise serializers.ValidationError(
                    {
                        "non_field_errors": {
                            "en": "This social media ID is already registered with another account.",
                            "ar": "تم تسجيل معرف الوسائط الاجتماعية هذا بالفعل بحساب آخر.",
                        }
                    }
                )
            if (
                "user_type" in validated_data
                and validated_data["user_type"] is not None
                and user.user_type != user_type
            ):
                raise serializers.ValidationError(
                    {
                        "non_field_errors": {
                            "en": "This Email is already registered with another account. Please log in to continue.",
                            "ar": "هذا البريد الإلكتروني مسجل بالفعل بحساب آخر. يرجى تسجيل الدخول باستخدام بيانات الاعتماد الخاصة بك.",
                        }
                    }
                )
            user.first_name = validated_data.get("first_name", user.first_name)
            user.last_name = validated_data.get("last_name", user.last_name)
            # If organization and company_name present in payload, use it to populate names
            org_company_name = validated_data.get("company_name") or None
            if user.user_type == UserType.ORGANIZATIONS and org_company_name:
                parts = org_company_name.strip().split(None, 1)
                user.first_name = parts[0]
                user.last_name = parts[1] if len(parts) > 1 else ""
            user.social_media_id = validated_data.get("social_media_id", user.social_media_id)
            user.social_media_provider = validated_data.get(
                "social_media_provider", user.social_media_provider
            )
            if profile_pic and not user.profile_pic:
                user.social_profile_pic_url = profile_pic
            user.birth_year = birth_year or user.birth_year
            user.dob = dob or user.dob
            user.country_code = country_code or user.country_code
            user.nationality = nationality or user.nationality
            # Update emergency contact fields
            user.emergency_contact_name = emergency_contact_name or user.emergency_contact_name
            user.emergency_contact_phone = (
                emergency_contact_phone or user.emergency_contact_phone
            )
            user.emergency_contact_country_code = (
                emergency_contact_country_code or user.emergency_contact_country_code
            )
            user.emergency_contact_civil_id = (
                emergency_contact_civil_id or user.emergency_contact_civil_id
            )
            user.emergency_contact_relationship = (
                emergency_contact_relationship or user.emergency_contact_relationship
            )
            user.last_login = now()
            user.save()
            user._is_new_user = False
        else:
            base_username = email.split("@")[0]
            username = base_username
            while User.objects.filter(username=username).exists():
                username = f"{base_username}{random.randint(100, 999)}"
            validated_data["username"] = username
            validated_data["is_social_login"] = True
            validated_data["last_login"] = now()
            user = User.objects.create_user(**validated_data)
            user._is_new_user = True
            if profile_pic:
                user.social_profile_pic_url = profile_pic
            user.birth_year = birth_year
            user.dob = dob
            user.country_code = country_code
            user.nationality = nationality
            # Save emergency contact fields
            user.emergency_contact_name = emergency_contact_name
            user.emergency_contact_phone = emergency_contact_phone
            user.emergency_contact_country_code = emergency_contact_country_code
            user.emergency_contact_civil_id = emergency_contact_civil_id
            user.emergency_contact_relationship = emergency_contact_relationship
            user.save()

        # After creating/updating user, if organization data was provided and user is organization,
        # ensure user's names reflect company_name when available
        if user.user_type == UserType.ORGANIZATIONS:
            company_name = organization_data.get("company_name")
            if company_name:
                parts = company_name.strip().split(None, 1)
                user.first_name = parts[0]
                user.last_name = parts[1] if len(parts) > 1 else ""
                user.save()

        if user_type == UserType.VOLUNTEERS:
            volunteer_profile, created = VolunteerProfile.objects.get_or_create(user=user)
            for attr, value in volunteer_data.items():
                setattr(volunteer_profile, attr, value)
            volunteer_profile.organization = organization_id
            volunteer_profile.is_public = True
            volunteer_profile.is_verified = True
            volunteer_profile.save()
        elif user_type == UserType.ORGANIZATIONS:
            org_profile, created = OrganizationProfile.objects.get_or_create(user=user)
            for attr, value in organization_data.items():
                if attr != "documents":
                    setattr(org_profile, attr, value)
            org_profile.save()
            if organization_data["documents"]:
                OrganizationDocument.objects.bulk_create(
                    [
                        OrganizationDocument(organizer_profile=org_profile, document=document)
                        for document in organization_data["documents"]
                    ]
                )
        return user


class CheckUserSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False, allow_blank=True)
    nickname = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        email = attrs.get("email")
        nickname = attrs.get("nickname")

        # At least one field must be provided
        if not email and not nickname:
            raise serializers.ValidationError(
                {
                    "error": "At least one of email or nickname must be provided.",
                    "error_ar": "يجب توفير البريد الإلكتروني أو اسم المستخدم على الأقل.",
                }
            )

        result = {}

        # Check email if provided
        if email:
            is_new_user = not User.objects.filter(email__iexact=email).exists()
            result["email"] = {"is_new_user": is_new_user}

        # Check nickname if provided (case-insensitive across both profile types)
        if nickname:
            # Check in VolunteerProfile
            volunteer_exists = VolunteerProfile.objects.filter(
                nickname__iexact=nickname
            ).exists()

            # Check in OrganizationProfile
            organization_exists = OrganizationProfile.objects.filter(
                nickname__iexact=nickname
            ).exists()

            # Nickname is available only if it doesn't exist in either profile
            is_new_user = not (volunteer_exists or organization_exists)
            result["nickname"] = {"is_new_user": is_new_user}

        return result


class InterestSerializer(serializers.ModelSerializer):
    class Meta:
        model = Interest
        fields = ["id", "name_en", "name_ar", "interest_type"]


class VolunteerPublicSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    nickname = serializers.SerializerMethodField()
    gender_display = serializers.SerializerMethodField()
    _interests = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="user_interest"),
        source="user._interests",
        many=True,
        write_only=True,
        required=False,
    )
    interest_display = serializers.SerializerMethodField()
    profile_pic = serializers.SerializerMethodField()
    occupation = serializers.SerializerMethodField()
    experience = serializers.SerializerMethodField()
    current_badge = serializers.SerializerMethodField()
    total_volunteer_hours = serializers.SerializerMethodField()
    total_opportunities = serializers.SerializerMethodField()
    total_certificates = serializers.SerializerMethodField()
    opportunities_organized = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "full_name",
            "nickname",
            "profile_pic",
            "gender_display",
            "_interests",
            "interest_display",
            "occupation",
            "experience",
            "current_badge",
            "manual_id",
            "instagram_link",
            "whatsapp_link",
            "linkedin_link",
            "facebook_link",
            "twitter_link",
            "total_volunteer_hours",
            "total_opportunities",
            "total_certificates",
            "opportunities_organized",
        ]

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_nickname(self, obj):
        if hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.nickname
        return None

    def get_gender_display(self, obj):
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile._gender:
            return MasterChoiceSerializer(obj.volunteer_profile._gender).data
        return None

    def get_interest_display(self, obj):
        if obj._interests.exists():
            return MasterChoiceSerializer(obj._interests.all(), many=True).data
        return None

    def get_experience(self, obj):
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile.experience:
            return obj.volunteer_profile.experience
        return None

    def get_profile_pic(self, obj):
        if obj.profile_pic:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.profile_pic.url)
            return obj.profile_pic.url
        elif obj.social_profile_pic_url:
            return obj.social_profile_pic_url
        return None

    def get_occupation(self, obj):
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile.occupation:
            return obj.volunteer_profile.occupation
        return None

    def get_current_badge(self, obj):
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile.current_badge:
            badge = obj.volunteer_profile.current_badge
            return {
                "name": badge.name,
                "description": badge.description,
                "color": {"GOLD": "#FFD700", "SILVER": "#C0C0C0", "BRONZE": "#CD7F32"}.get(
                    badge.name
                ),
            }
        return None

    def get_total_volunteer_hours(self, obj):
        """
        Sum volunteer hours from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        if hasattr(obj, "volunteer_profile"):
            total = obj.volunteer_statistics.filter(
                month__isnull=False  # Only monthly records
            ).aggregate(total_hours=Sum("volunteer_hours"))["total_hours"]
            return round(total, 2) if total else 0
        return 0

    def get_total_opportunities(self, obj):
        """
        Sum opportunities from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        if hasattr(obj, "volunteer_profile"):
            total = obj.volunteer_statistics.filter(
                month__isnull=False  # Only monthly records
            ).aggregate(total_opps=Sum("opportunities_participated"))["total_opps"]
            return round(total, 2) if total else 0
        return 0

    def get_total_certificates(self, obj):
        """
        Returns total certificates directly from volunteer_profile.
        Matches logic in VolunteerProfileSerializer.
        """
        if hasattr(obj, "volunteer_profile"):
            return obj.volunteer_profile.total_certificates
        return 0

    def get_opportunities_organized(self, obj):
        """
        Sum organized opportunities from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        if hasattr(obj, "volunteer_profile"):
            total = obj.volunteer_statistics.filter(
                month__isnull=False  # Only monthly records
            ).aggregate(total_organized=Sum("opportunities_organized"))["total_organized"]
            return round(total, 2) if total else 0
        return 0


class OrganizationPublicSerializer(serializers.ModelSerializer):
    company_name = serializers.SerializerMethodField()
    registration_number = serializers.SerializerMethodField()
    nickname = serializers.SerializerMethodField()
    field = serializers.SerializerMethodField()
    documents = serializers.SerializerMethodField()
    social_media = serializers.SerializerMethodField()
    _interests = serializers.PrimaryKeyRelatedField(
        queryset=MasterChoice.objects.filter(choice_type__name="user_interest"),
        source="user._interests",
        many=True,
        write_only=True,
        required=False,
    )
    interest_display = serializers.SerializerMethodField()
    profile_pic = serializers.SerializerMethodField()
    organization_status = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    sector_display = serializers.SerializerMethodField()
    organization_hours = serializers.SerializerMethodField()
    vol_opportunity_organized = serializers.SerializerMethodField()
    learn_opportunity_organized = serializers.SerializerMethodField()
    sponsored = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "profile_pic",
            "company_name",
            "registration_number",
            "nickname",
            "field",
            "documents",
            "social_media",
            "_interests",
            "interest_display",
            "organization_status",
            "manual_id",
            "full_name",
            "sector_display",
            "instagram_link",
            "whatsapp_link",
            "linkedin_link",
            "facebook_link",
            "twitter_link",
            "organization_hours",
            "vol_opportunity_organized",
            "learn_opportunity_organized",
            "sponsored",
        ]

    def get_nickname(self, obj):
        if hasattr(obj, "organizer_profile"):
            return obj.organizer_profile.nickname
        return None

    def get_sector_display(self, obj):
        """Return the serialized `_organizer_type` details in response."""
        return (
            MasterChoiceSerializer(obj.organizer_profile.sector).data
            if obj.organizer_profile.sector
            else None
        )

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_company_name(self, obj):
        if hasattr(obj, "organizer_profile"):
            return obj.organizer_profile.company_name
        return None

    def get_registration_number(self, obj):
        if hasattr(obj, "organizer_profile"):
            return obj.organizer_profile.license_number
        return None

    def get_field(self, obj):
        if hasattr(obj, "organizer_profile") and obj.organizer_profile.sector:
            return obj.organizer_profile.sector.value_en
        return None

    def get_documents(self, obj):
        if hasattr(obj, "organizer_profile"):
            request = self.context.get("request")
            documents = obj.organizer_profile.documents.all()
            return [
                request.build_absolute_uri(doc.document.url) if request else doc.document.url
                for doc in documents
            ]
        return []

    def get_social_media(self, obj):
        return {"facebook": "", "twitter": "", "instagram": "", "linkedin": ""}

    def get_interest_display(self, obj):
        if obj._interests.exists():
            return MasterChoiceSerializer(obj._interests.all(), many=True).data
        return None

    def get_profile_pic(self, obj):
        if obj.profile_pic:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(obj.profile_pic.url)
            return obj.profile_pic.url
        elif obj.social_profile_pic_url:
            return obj.social_profile_pic_url
        return None

    def get_organization_status(self, obj):
        if hasattr(obj, "organizer_profile"):
            return obj.organizer_profile.organization_status
        return None

    def get_organization_hours(self, obj):
        """
        Sum organization hours from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        try:
            total = obj.organization_statistics.filter(
                month__isnull=False  # Only monthly records
            ).aggregate(total_hours=Sum("organization_hours"))["total_hours"]
            # round to 2 after decimal
            return round(total, 2) if total else 0  # Return the sum or 0 if none exist
        except AttributeError:
            return 0  # Fallback if no statistics exist

    def get_vol_opportunity_organized(self, obj):
        """
        Sum volunteer opportunities from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        try:
            total = obj.organization_statistics.filter(
                month__isnull=False  # Only monthly records
            ).aggregate(total_opps=Sum("vol_opportunity_organized"))["total_opps"]
            return round(total, 2) if total else 0
        except AttributeError:
            return 0

    def get_learn_opportunity_organized(self, obj):
        """
        Sum learn opportunities from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        try:
            total = obj.organization_statistics.filter(
                month__isnull=False  # Only monthly records
            ).aggregate(total_learn_opps=Sum("learn_opportunity_organized"))[
                "total_learn_opps"
            ]
            return round(total, 2) if total else 0
        except AttributeError:
            return 0

    def get_sponsored(self, obj):
        """
        Sum sponsored count from monthly records only.
        Excludes year-level records (month=NULL) to avoid double-counting.
        """
        try:
            total = obj.organization_statistics.filter(
                month__isnull=False  # Only monthly records
            ).aggregate(total_sponsored=Sum("sponsored"))["total_sponsored"]
            return round(total, 2) if total else 0
        except AttributeError:
            return 0


class PublicProfileSerializer(serializers.ModelSerializer):
    profile_data = serializers.SerializerMethodField()
    user_type = serializers.CharField(read_only=True)
    is_volunteer_team = serializers.SerializerMethodField(read_only=True)
    is_public = serializers.SerializerMethodField(read_only=True)
    badge_info = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "profile_data",
            "user_type",
            "is_volunteer_team",
            "is_public",
            "badge_info",
        ]

    def get_badge_info(self, obj):
        """
        Return the current badge for the user as dict with id and name.
        - Volunteers: from volunteer_profile.current_badge (based on current-year volunteer hours)
        - Organizations: from user.badge (based on current-year total_impact =
          vol_opps_completed + learn_opps_completed + sponsored_count, set by SyncService)
        """
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile.current_badge:
            badge = obj.volunteer_profile.current_badge
            return {"id": badge.id, "name": badge.name}
        if hasattr(obj, "organizer_profile") and obj.badge:
            return {"id": obj.badge.id, "name": obj.badge.name}
        return None

    def get_is_public(self, obj):
        if hasattr(obj, "volunteer_profile") and obj.volunteer_profile.is_public:
            return True
        return False

    def get_is_volunteer_team(self, obj):
        if (
            hasattr(obj, "organizer_profile")
            and obj.organizer_profile._organizer_type.value_en == "Volunteer Team"
        ):
            return True
        return False

    def get_profile_data(self, obj):
        if obj.user_type == UserType.VOLUNTEERS:
            return VolunteerPublicSerializer(obj, context=self.context).data
        elif obj.user_type == UserType.ORGANIZATIONS:
            return OrganizationPublicSerializer(obj, context=self.context).data
        return None
