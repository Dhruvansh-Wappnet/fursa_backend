from __future__ import annotations

import secrets
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.db.models import F
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import CustomUser
from .models import OTPVerification
from .models import TokenVerification
from apps.authentication.serializers import UserProfileSerializer
from apps.base.constants import VerificationType as vt
from apps.collaboration.models import Organization
from apps.profile.models import Volunteer


class AuthenticationTests(TestCase):
    """
    Test case for user authentication-related functionalities.
    This includes user registration, account activation, OTP logic,
    login with link, and forgot password.
    """

    def setUp(self):
        """
        Set up the test environment by creating a test client and a sample user.
        """
        self.client = APIClient()
        self.user_data = {
            "username": "test",
            "first_name": "John",
            "last_name": "Doe",
            "email": "testuser@example.com",
            "password": "testpassword123",
        }
        self.user = CustomUser.objects.create_user(**self.user_data)

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_registration_with_activation_link(self, mock_task):
        """
        Test user registration with activation link for both
        'public user', 'volunteer', and 'organization' types.
        """
        settings.AUTHENTICATION_METHOD = "LINK"

        # Define user types to test
        user_types = ["public user", "volunteer", "organization"]

        for user_type in user_types:
            with self.subTest(user_type=user_type):
                user_data = {
                    "first_name": "Michael",
                    "last_name": "Test",
                    "email": f"michael.{user_type.replace(' ', '')}@example.com",
                    "password": "testpassword123",
                    "user_type": user_type,
                }

                # Include organization-related data if user_type is organization
                if user_type == "organization":
                    user_data.update(
                        {
                            "org_name": "Test Organization",
                            "org_email": "testorg@example.com",
                            "org_description": "This is a test organization",
                            "org_website": "https://testorg.com",
                            "org_phone_number": "1234567890",
                            "org_address": "123 Test St.",
                            "org_country": "Country",
                            "org_state": "State",
                            "org_city": "City",
                            "org_postal_code": "12345",
                            "org_type": "non-profit",
                        }
                    )

                # Simulate registration
                response = self.client.post(reverse("register-list"), user_data)
                self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

                # Ensure the user is created in the database
                try:
                    user = CustomUser.objects.get(email=user_data["email"])
                except CustomUser.DoesNotExist:
                    self.fail(f"User with email {user_data['email']} was not created.")

                # Verify user is inactive initially
                self.assertFalse(user.is_active, "User should be inactive after registration.")

                # Additional checks for user types
                if user_type == "volunteer":
                    self.assertTrue(
                        Volunteer.objects.filter(user=user).exists(),
                        "Volunteer profile should be created for 'volunteer' user type",
                    )
                elif user_type == "organization":
                    self.assertTrue(
                        Organization.objects.filter(creator=user).exists(),
                        "Organization profile should be created for 'organization' user type",
                    )

                # Retrieve the account activation token
                token = TokenVerification.objects.filter(
                    user=user,
                    verification_type=vt.ACCOUNT_ACTIVATION,
                    is_used=False,
                ).first()

                self.assertIsNotNone(token, "Account activation token should be created.")

                # Simulate token verification
                response = self.client.get(
                    reverse("register-verify_token", kwargs={"token": token.token})
                )
                self.assertEqual(response.status_code, status.HTTP_302_FOUND)

                user.refresh_from_db()

                # Verify user is activated and token is deleted
                self.assertTrue(
                    user.is_active, "User should be active after token verification."
                )
                self.assertFalse(
                    TokenVerification.objects.filter(
                        user=user,
                        verification_type=vt.ACCOUNT_ACTIVATION,
                        is_used=False,
                    ).exists(),
                    "Token should be marked as used after verification.",
                )

                # Cleanup for the next iteration
                CustomUser.objects.all().delete()
                Volunteer.objects.all().delete()
                Organization.objects.all().delete()

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_activation_with_invalid_or_expired_token(self, mock_task):
        """
        Test the account activation process with an invalid or expired token.
        """
        settings.AUTHENTICATION_METHOD = "LINK"

        user_data = {
            "first_name": "Michael",
            "last_name": "Test",
            "email": "michael.test@example.com",
            "password": "testpassword123",
            "user_type": "public user",  # or 'volunteer'
        }

        # Simulate registration
        response = self.client.post(reverse("register-list"), user_data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = CustomUser.objects.get(email=user_data["email"])
        token = TokenVerification.objects.get(
            user=user,
            verification_type=vt.ACCOUNT_ACTIVATION,
            is_used=False,
        )

        # Simulate invalid token verification
        invalid_token = secrets.token_bytes(64)
        response = self.client.get(
            reverse("register-verify_token", kwargs={"token": invalid_token})
        )
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("token_expired", response.url)

        # Simulate token expiry
        TokenVerification.objects.filter(pk=token.pk).update(
            created_at=F("created_at") - timedelta(minutes=3)
        )
        token.refresh_from_db()

        # Attempt to activate account with expired token
        response = self.client.get(
            reverse("register-verify_token", kwargs={"token": token.token})
        )
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertIn("token_expired", response.url)

        # Verify that the token still exists after failed verification
        self.assertTrue(
            TokenVerification.objects.filter(
                user=user,
                verification_type=vt.ACCOUNT_ACTIVATION,
                is_used=False,
            ).exists()
        )

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_registration_with_otp(self, mock_task):
        """
        Test user registration with OTP for 'public user',
        'volunteer', and 'organization' types, ensuring that
        users are created as inactive and can be activated via OTP.
        """
        settings.AUTHENTICATION_METHOD = "OTP"

        # Define user types to test
        user_types = ["public user", "volunteer", "organization"]

        for user_type in user_types:
            with self.subTest(user_type=user_type):
                user_data = {
                    "first_name": "Michael",
                    "last_name": "Test",
                    "email": f"michael.{user_type.replace(' ', '')}@example.com",
                    "password": "testpassword123",
                    "user_type": user_type,
                }

                # Organization-specific data
                org_data = {
                    "org_name": "Test Organization",
                    "org_description": "This is a test organization",
                    "org_email": "test@example.com",
                    "org_website": "https://testorg.com",
                    "org_phone_number": "1234567890",
                    "org_address": "123 Test St.",
                    "org_country": "Country",
                    "org_state": "State",
                    "org_city": "City",
                    "org_postal_code": "12345",
                    "org_type": "non-profit",
                }

                # Include organization data if user_type is organization
                if user_type == "organization":
                    user_data.update(org_data)

                # Simulate registration
                response = self.client.post(reverse("register-list"), user_data)

                # Verify response
                self.assertEqual(
                    response.status_code,
                    status.HTTP_201_CREATED,
                    f"Registration failed for {user_type}",
                )

                # Retrieve the user
                user = CustomUser.objects.get(email=user_data["email"])

                # Verify user is inactive initially
                self.assertFalse(user.is_active, "User should be inactive after registration")

                # Additional checks for specific user types
                if user_type == "volunteer":
                    self.assertTrue(
                        Volunteer.objects.filter(user=user).exists(),
                        "Volunteer profile should be created for 'volunteer' user type",
                    )
                    volunteer = Volunteer.objects.get(user=user)
                    self.assertEqual(volunteer.total_volunteer_hours, 0.0)
                    self.assertEqual(volunteer.completed_workshops, 0)

                if user_type == "organization":
                    self.assertTrue(
                        Organization.objects.filter(creator=user).exists(),
                        "Organization profile should be created for 'organization' user type",
                    )

                # Retrieve the OTP
                otp = OTPVerification.objects.get(
                    user=user,
                    verification_type=vt.ACCOUNT_ACTIVATION,
                    is_used=False,
                )

                # Simulate OTP verification
                otp_data = {"email": user_data["email"], "otp": otp.otp}
                otp_response = self.client.post(reverse("register-verify_otp"), otp_data)

                # Refresh user and verify activation
                user.refresh_from_db()
                self.assertEqual(
                    otp_response.status_code,
                    status.HTTP_200_OK,
                    "OTP verification failed",
                )
                self.assertTrue(user.is_active, "User should be active after OTP verification")
                self.assertFalse(
                    OTPVerification.objects.filter(
                        user=user,
                        verification_type=vt.ACCOUNT_ACTIVATION,
                        is_used=False,
                    ).exists(),
                    "OTP should be marked as used after verification",
                )

                # Verify that the email task was triggered
                mock_task.assert_called_once()

                # Cleanup
                CustomUser.objects.all().delete()
                Volunteer.objects.all().delete()
                Organization.objects.all().delete()
                OTPVerification.objects.all().delete()
                mock_task.reset_mock()

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_activation_with_invalid_or_expired_otp(self, mock_task):
        """
        Test the account activation process with an invalid or expired OTP.
        """
        settings.AUTHENTICATION_METHOD = "OTP"

        user_data = {
            "first_name": "Michael",
            "last_name": "Test",
            "email": "michael.test@example.com",
            "password": "testpassword123",
            "user_type": "public user",  # or 'volunteer'
        }

        # Simulate registration
        response = self.client.post(reverse("register-list"), user_data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = CustomUser.objects.get(email=user_data["email"])
        otp = OTPVerification.objects.get(
            user=user,
            verification_type=vt.ACCOUNT_ACTIVATION,
            is_used=False,
        )

        # Simulate invalid OTP verification
        invalid_otp_data = {"email": user.email, "otp": "000000"}
        response = self.client.post(reverse("register-verify_otp"), invalid_otp_data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Invalid OTP provided", response.json()["non_field_errors"])

        # Simulate OTP expiry
        OTPVerification.objects.filter(pk=otp.pk).update(
            created_at=F("created_at") - timedelta(minutes=3)
        )
        otp.refresh_from_db()

        # Attempt to verify with expired OTP
        expired_otp_data = {"email": user.email, "otp": otp.otp}
        response = self.client.post(reverse("register-verify_otp"), expired_otp_data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            f"'{otp.otp}' OTP is expired, please try again",
            response.json()["non_field_errors"],
        )

        # Verify that the OTP still exists after failed verification
        self.assertTrue(
            OTPVerification.objects.filter(
                user=user,
                verification_type=vt.ACCOUNT_ACTIVATION,
                is_used=False,
            ).exists()
        )

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_resend_otp(self, mock_task):
        """
        Test resending OTP for account activation.
        """

        settings.AUTHENTICATION_METHOD = "OTP"

        self.user.is_active = False
        self.user.save()

        response = self.client.post(
            reverse("register-resend_otp_or_token"), {"email": self.user.email}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("OTP has been sent to the email address.", response.data["message"])

        # Check that a new OTP is created
        otp_count = OTPVerification.objects.filter(
            user=self.user,
            verification_type=vt.ACCOUNT_ACTIVATION,
            is_used=False,
        ).count()
        self.assertEqual(otp_count, 1)

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_resend_token(self, mock_task):
        """
        Test resending token for account activation.
        """

        settings.AUTHENTICATION_METHOD = "LINK"

        self.user.is_active = False
        self.user.save()

        response = self.client.post(
            reverse("register-resend_otp_or_token"), {"email": self.user.email}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn(
            "Account activation link has been sent to the email address.",
            response.data["message"],
        )

        # Check that a new token is created
        token_count = TokenVerification.objects.filter(
            user=self.user,
            verification_type=vt.ACCOUNT_ACTIVATION,
            is_used=False,
        ).count()
        self.assertEqual(token_count, 1)

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_resend_otp_or_token_user_not_found(self, mock_task):
        """
        Test resending OTP/Token when the user is not found.
        """
        response = self.client.post(
            reverse("register-resend_otp_or_token"),
            {"email": "nonexistent@example.com"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response_data = response.json()

        self.assertIn(
            "User with email 'nonexistent@example.com' does not exist",
            response_data["message"],
        )

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_resend_otp_or_token_user_already_active(self, mock_task):
        """
        Test resending OTP/Token when the user is already active.
        """
        self.user.is_active = True
        self.user.save()

        response = self.client.post(
            reverse("register-resend_otp_or_token"), {"email": self.user.email}
        )
        response_data = response.json()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("User is already active", response_data["message"])

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_login_with_password(self, mock_task):
        """
        Test the password-based login process.
        """
        self.user.identity_verified = True
        self.user.save()
        response = self.client.post(
            reverse("login-login"),
            {
                "email": self.user_data["email"],
                "password": self.user_data["password"],
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        response_data = response.json()
        auth_token = Token.objects.get(user=self.user)
        self.assertEqual(response_data["data"]["auth_token"], auth_token.key)

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_forgot_password_with_link(self, mock_task):
        """
        Test the forgot password process with an activation link,
        ensuring that a token is generated and the password can be changed using this token.
        """
        settings.AUTHENTICATION_METHOD = "LINK"

        # Ensure no forgot password token exists before request
        self.assertFalse(
            TokenVerification.objects.filter(
                user=self.user,
                verification_type=vt.FORGOT_PASSWORD,
                is_used=False,
            ).exists()
        )

        # Request forgot password token
        response = self.client.post(
            reverse("login-forgot-password"), {"email": self.user.email}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify token is generated
        self.assertTrue(
            TokenVerification.objects.filter(
                user=self.user,
                verification_type=vt.FORGOT_PASSWORD,
                is_used=False,
            ).exists()
        )

        token = TokenVerification.objects.get(
            user=self.user,
            verification_type=vt.FORGOT_PASSWORD,
            is_used=False,
        )

        old_password = self.user_data["password"]
        self.assertTrue(self.user.check_password(old_password))

        new_password = "NewPassword@123"

        # Simulate changing password with token (AllowAny should be applied)
        response = self.client.post(
            reverse("login-change-password"),
            {
                "email": self.user.email,
                "otp_or_token": token.token,
                "password": new_password,
            },
        )

        # Verify the response and that password is changed
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))

        # Verify that the forgot password token is deleted after use
        self.assertFalse(
            TokenVerification.objects.filter(
                user=self.user,
                verification_type=vt.FORGOT_PASSWORD,
                is_used=False,
            ).exists()
        )

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_forgot_password_with_otp(self, mock_task):
        """
        Test the forgot password process with OTP,
        ensuring that an OTP is generated and the password can be changed using this OTP.
        """
        settings.AUTHENTICATION_METHOD = "OTP"

        # Ensure no forgot password OTP exists before request
        self.assertFalse(
            OTPVerification.objects.filter(
                user=self.user,
                verification_type=vt.FORGOT_PASSWORD,
                is_used=False,
            ).exists()
        )

        # Request forgot password OTP
        response = self.client.post(
            reverse("login-forgot-password"), {"email": self.user.email}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify OTP is generated
        self.assertTrue(
            OTPVerification.objects.filter(
                user=self.user,
                verification_type=vt.FORGOT_PASSWORD,
                is_used=False,
            ).exists()
        )

        otp = OTPVerification.objects.get(
            user=self.user,
            verification_type=vt.FORGOT_PASSWORD,
            is_used=False,
        )

        old_password = self.user_data["password"]
        self.assertTrue(self.user.check_password(old_password))

        new_password = "NewPassword@123"

        # Simulate changing password with OTP (AllowAny should be applied)
        response = self.client.post(
            reverse("login-change-password"),
            {
                "email": self.user.email,
                "otp_or_token": otp.otp,
                "password": new_password,
            },
        )

        # Verify the response and that password is changed
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))

        # Verify that the forgot password OTP is deleted after use
        self.assertFalse(
            OTPVerification.objects.filter(
                user=self.user,
                verification_type=vt.FORGOT_PASSWORD,
                is_used=False,
            ).exists()
        )

    def test_get_user_profile(self):
        """
        Test retrieving the authenticated user's profile.
        """
        self.profile_url = reverse("user-profile-detail", kwargs={"id": self.user.id})
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        expected_data = UserProfileSerializer(self.user).data
        self.assertEqual(response.data, expected_data)

    def test_update_user_profile(self):
        """
        Test updating the authenticated user's profile.
        """
        self.profile_url = reverse("user-profile-detail", kwargs={"id": self.user.id})
        self.client.force_authenticate(user=self.user)

        update_data = {
            # "dob": "1990-01-01",
            "phone_number": "1234567890",
            # "bio": "Updated bio",
        }
        response = self.client.patch(self.profile_url, update_data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        # self.assertEqual(self.user.dob.strftime("%Y-%m-%d"), update_data["dob"])
        self.assertEqual(self.user.phone_number, update_data["phone_number"])
        # self.assertEqual(self.user.bio, update_data["bio"])

    def test_update_read_only_fields(self):
        """
        Test that read-only fields cannot be updated.
        """
        self.profile_url = reverse("user-profile-detail", kwargs={"id": self.user.id})
        self.client.force_authenticate(user=self.user)

        update_data = {
            "email": "newemail@example.com",
            "identity_verified": True,
        }
        response = self.client.patch(self.profile_url, update_data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        # self.assertNotEqual(self.user.email, update_data["email"])
        self.assertNotEqual(self.user.identity_verified, update_data["identity_verified"])


# class ProfilePictureUpdateTests(APITestCase):
#     def setUp(self):
#         self.client = APIClient()
#         # Provide a 'username' along with 'email' and 'password'
#         self.user = CustomUser.objects.create_user(
#             username="testuser",  # Add this line
#             email="testuser@example.com",
#             password="testpassword",
#         )
#         self.client.force_authenticate(user=self.user)

#     def test_update_profile_picture_success(self):
#         # Simulate file upload
#         image_path = os.path.join(os.path.dirname(__file__), "test_image.jpg")
#         with open(image_path, "rb") as img_file:
#             image = SimpleUploadedFile(
#                 name="profile_picture.jpg",
#                 content=img_file.read(),
#                 content_type="image/jpeg",
#             )
#             response = self.client.patch(
#                 "/profile-picture/", {"profile_picture": image}, format="multipart"
#             )

#         self.assertEqual(response.status_code, status.HTTP_200_OK)
#         self.assertIn("profile_picture", response.data)
#         self.assertEqual(
#             response.data["profile_picture"],
#             "http://testserver/media/profile_picture.jpg",
#         )
