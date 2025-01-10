from __future__ import annotations

import io
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import F
from django.test import TestCase
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .constants import UserType as ut
from .models import CustomUser
from .models import OTPVerification
from .models import TokenVerification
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
            "username": "testuser",
            "first_name": "John",
            "last_name": "Doe",
            "email": "testuser@example.com",
            "password": "testpassword123",
            "identity_verified": True,
        }
        self.user = CustomUser.objects.create_user(**self.user_data)

    def test_registration_with_already_exist_email(self):
        settings.AUTHENTICATION_METHOD = "LINK"

        user_data = {
            "first_name": "Michael",
            "last_name": "Test",
            "email": "testuser@example.com",
            "password": "testpassword123",
        }

        # User already exist with "testuser" username
        self.assertTrue(CustomUser.objects.filter(username="testuser").exists())

        # Simulate registration
        response = self.client.post(reverse("register-list"), user_data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CustomUser.objects.count(), 1)

        self.assertEqual(
            response.json()["email"][0],
            "custom user with this email address already exists.",
        )

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_registration_with_already_exist_username(self, mock_task):
        settings.AUTHENTICATION_METHOD = "LINK"

        user_data = {
            "first_name": "Michael",
            "last_name": "Test",
            "email": "testuser@yopmail.com",
            "password": "testpassword123",
            "user_type": "public user",
        }

        # User already exist with "testuser" username
        self.assertTrue(CustomUser.objects.filter(username="testuser").exists())

        # Simulate registration
        response = self.client.post(reverse("register-list"), user_data)
        user = CustomUser.objects.get(email=user_data["email"])

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CustomUser.objects.count(), 2)

        # Verify the username generated is unique and not duplicate
        self.assertNotEqual("testuser", user.username)
        self.assertIn("testuser", user.username)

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
                    self.assertEqual(volunteer.attended_workshops, 0)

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
                otp_data = {
                    "email": user_data["email"],
                    "otp": otp.otp,
                    "type": "register",
                }
                otp_response = self.client.post(reverse("verify_otp_or_token"), otp_data)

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
        invalid_otp_data = {"email": user.email, "otp": "000000", "type": "register"}
        response = self.client.post(reverse("verify_otp_or_token"), invalid_otp_data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Invalid OTP provided", response.json()["non_field_errors"])

        # Simulate OTP expiry
        OTPVerification.objects.filter(pk=otp.pk).update(
            created_at=F("created_at") - timedelta(minutes=3)
        )
        otp.refresh_from_db()

        # Attempt to verify with expired OTP
        expired_otp_data = {"email": user.email, "otp": otp.otp, "type": "register"}
        response = self.client.post(reverse("verify_otp_or_token"), expired_otp_data)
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
            reverse("resend_otp_or_token"),
            {"email": self.user.email, "type": "register"},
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
            reverse("resend_otp_or_token"),
            {"email": self.user.email, "type": "register"},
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
            reverse("resend_otp_or_token"),
            {"email": "nonexistent@example.com", "type": "register"},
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
            reverse("resend_otp_or_token"),
            {"email": self.user.email, "type": "register"},
        )
        response_data = response.json()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("User is already active.", response_data["message"])

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_login_with_password(self, mock_task):
        """
        Test the password-based login process.
        """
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

    def test_login_with_invalid_email(self):
        settings.AUTHENTICATION_METHOD = "LINK"

        # Request forgot password token
        response = self.client.post(
            reverse("login-login"),
            {
                "email": "no_user@test.com",
                "password": self.user_data["password"],
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json()["non_field_errors"][0],
            "User with email 'no_user@test.com' does not exist",
        )

    def test_login_with_invalid_password(self):
        settings.AUTHENTICATION_METHOD = "LINK"

        # Request forgot password token
        response = self.client.post(
            reverse("login-login"),
            {
                "email": self.user_data["email"],
                "password": "wrong_password",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["non_field_errors"][0], "Invalid password.")

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_forgot_password_for_inactive_user(self, mock_task):
        settings.AUTHENTICATION_METHOD = "LINK"

        user = self.user
        user.is_active = False
        user.save()

        # Request forgot password token
        response = self.client.post(reverse("login-forgot-password"), {"email": user.email})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json()["non_field_errors"][0],
            (
                f"User with email '{user.email}' is not active. "
                "Account activation link is sent to the email address."
            ),
        )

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

        # Simulate changing password with token
        response = self.client.post(
            reverse("login-change-password"),
            {
                "email": self.user.email,
                "token": token.token,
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
        self.assertFalse(
            TokenVerification.objects.filter(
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

        # Verify the OTP to get the Token
        response = self.client.post(
            reverse("verify_otp_or_token"),
            {"email": self.user.email, "type": "password", "otp": otp.otp},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual("OPT verified successfully.", response.json()["message"])
        token = response.json()["data"]["token"]

        old_password = self.user_data["password"]
        self.assertTrue(self.user.check_password(old_password))

        new_password = "NewPassword@123"

        # Simulate changing password with OTP
        response = self.client.post(
            reverse("login-change-password"),
            {
                "email": self.user.email,
                "token": token,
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

    @patch("apps.authentication.tasks.send_email_task.delay")
    def test_forgot_password_with_old_password(self, mock_task):
        """
        Test the forgot password process with Old Password.
        """

        old_password = self.user_data["password"]
        self.assertTrue(self.user.check_password(old_password))

        new_password = "NewPassword@123"

        # Simulate changing password with OTP
        response = self.client.post(
            reverse("login-change-password"),
            {
                "email": self.user.email,
                "old_password": old_password,
                "password": new_password,
            },
        )

        # Verify the response and that password is changed
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))


class UserProfileViewSetTestCase(APITestCase):
    def setUp(self):
        # Create a test user
        self.user = CustomUser.objects.create_user(
            email="testuser@example.com",
            username="testuser",
            password="password123",
            phone_number="1234567890",
            user_type=ut.PUBLIC_USERS,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.profile_url = reverse("user-profile-detail", kwargs={"id": self.user.id})

    def test_get_user_profile(self):
        """Test retrieving the authenticated user's profile."""
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], self.user.email)
        self.assertEqual(response.data["phone_number"], self.user.phone_number)
        self.assertEqual(response.data["user_type"], self.user.user_type)

    def test_update_user_profile(self):
        """Test updating the user's profile."""
        payload = {
            "phone_number": "0987654321",
        }
        response = self.client.patch(self.profile_url, payload)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone_number, payload["phone_number"])

    @patch("django.core.files.storage.default_storage.save")
    def test_update_profile_picture(self, mock_save):
        """Test updating the profile picture by mocking file storage."""

        # Mocking the save method to return a mock file path
        mock_save.return_value = "mocked/path/to/profile_picture.jpg"

        # Create an in-memory image using Pillow
        image = Image.new("RGB", (100, 100), color="red")
        image_io = io.BytesIO()
        image.save(image_io, format="JPEG")
        image_io.seek(0)

        # Creating a mock image file for the upload
        mock_image = SimpleUploadedFile(
            name="test_profile_picture.jpg",
            content=image_io.read(),
            content_type="image/jpeg",
        )

        # Sending the patch request to update the profile picture
        response = self.client.patch(
            self.profile_url,
            data={"profile_picture": mock_image},
            format="multipart",
        )

        # Assert the response status and check the mock behavior
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertIn("mocked/path/to/profile_picture.jpg", self.user.profile_picture.name)

        # Ensure the save method was called to store the file
        mock_save.assert_called_once()

    def test_read_only_fields(self):
        """Test that read-only fields cannot be updated."""
        payload = {
            "identity_verified": True,
            "user_type": "Admin",
        }
        response = self.client.patch(self.profile_url, payload)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertFalse(self.user.identity_verified)  # Should remain unchanged
        self.assertEqual(self.user.user_type, ut.PUBLIC_USERS)  # Should remain unchanged

    def test_unauthorized_access(self):
        """Test accessing the API without authentication."""
        self.client.force_authenticate(user=None)
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
