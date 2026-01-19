from __future__ import annotations

from django.conf import settings
from django.utils.timezone import now
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from .models import Sponsor
from .models import SponsorDocument
from .serializers import SponsorSerializer
from apps.authentication.models import CustomUser as User
from apps.authentication.tasks import send_dynamic_email
from apps.base.models import MasterChoice
from apps.base.paginator import CustomPagination
from apps.base.response import CustomResponse
from apps.notification.utils import create_notification_for_users
from apps.organizationprofile.constants import OrganizationStatusChoices


class SponsorViewSet(viewsets.ModelViewSet):
    serializer_class = SponsorSerializer
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get_queryset(self):
        """Filter sponsors to only show those with approval_status = 'Approved'
          and not soft deleted.
        Optionally filter by sponsor_type if provided in query params."""
        queryset = Sponsor.objects.filter(
            approval_status=OrganizationStatusChoices.APPROVED, is_deleted=False
        )
        sponsor_type_name = self.request.query_params.get("sponsor_type")

        if sponsor_type_name:
            try:
                sponsor_type = MasterChoice.objects.get(
                    value_en__icontains=sponsor_type_name,
                    choice_type__name="sponsor_type",
                    is_deleted=False,
                )
                queryset = queryset.filter(_sponsor_type=sponsor_type)
            except MasterChoice.DoesNotExist:
                # Return empty queryset if sponsor_type name doesn't exist
                queryset = queryset.none()

        return queryset.order_by("-created_at")

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                name="sponsor_type",
                in_=openapi.IN_QUERY,
                description="Filter sponsors by sponsor_type (e.g., 'Corporate', 'Non-Profit')",
                type=openapi.TYPE_STRING,
                required=False,
            )
        ],
        responses={200: SponsorSerializer(many=True)},
    )
    def list(self, request, *args, **kwargs):
        """List sponsors with pagination, filtered by sponsor_type if provided."""
        queryset = self.filter_queryset(self.get_queryset())
        # page = self.paginate_queryset(queryset)
        # if page is not None:
        #     serializer = self.get_serializer(page, many=True)
        #     return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return CustomResponse(
            data=serializer.data,
            message_en="Sponsors retrieved successfully",
            message_ar="تم استرداد الرعاة بنجاح",
        )

    def retrieve(self, request, *args, **kwargs):
        """Retrieve a single sponsor."""
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return CustomResponse(
            data=serializer.data,
            message_en="Sponsor details retrieved successfully",
            message_ar="تم استرداد تفاصيل الراعي بنجاح",
        )

    def create(self, request, *args, **kwargs):
        """Create a new sponsor."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sponsor = self.perform_create(serializer)

        # Send notification to admin users
        self.notify_admins_about_new_sponsor(sponsor)

        return CustomResponse(
            data=serializer.data,
            message_en="Sponsor created successfully",
            message_ar="تم إنشاء الراعي بنجاح",
            status_code=201,
        )

    def perform_create(self, serializer):
        """Save the sponsor and return the instance."""
        return serializer.save()

    def notify_admins_about_new_sponsor(self, sponsor):
        """Send notification and dynamic email to all admin users about new sponsor."""
        try:
            # Prepare sponsor type name
            sponsor_type_name = ""
            if sponsor._sponsor_type:
                sponsor_type_name = sponsor._sponsor_type.value_en

            # Get all admin users
            admin_users = User.objects.filter(is_staff=True, is_active=True)
            admin_user_ids = list(admin_users.values_list("id", flat=True))

            if not admin_user_ids:
                return

            # Prepare common context for the email template
            sponsor.refresh_from_db()
            deep_link = f"{settings.BACKEND_HOST}/admin/sponsors/sponsor/"
            context = {
                "sponsor": {
                    "name_en": sponsor.org_name or sponsor.person_name,
                    "email": sponsor.email,
                    "phone_number": sponsor.phone_number,
                    "sponsor_type_name": sponsor_type_name,
                },
                "created_date": now().strftime("%B %d, %Y"),
                "deep_link": deep_link,
            }

            # Send dynamic email to each admin user individually (to respect their preferred language)
            for admin in admin_users:
                send_dynamic_email(
                    template_name="new_sponsor_admin_notification",
                    user=admin,
                    context=context,
                )

            # Send internal notification to all admins
            create_notification_for_users(
                title_en=f"New Sponsor Added: {sponsor.org_name or sponsor.person_name} on {now().strftime('%B %d, %Y')}",
                title_ar=f"تمت إضافة راعي جديد: {sponsor.org_name or sponsor.person_name} في {now().strftime('%d/%m/%Y')}",
                message_en=(
                    f"A new sponsor '{sponsor.org_name or sponsor.person_name}' has been added to the platform. "
                    f"The sponsor type is {sponsor_type_name or 'not specified'}. Please review it in the admin panel."
                ),
                message_ar=(
                    f"تمت إضافة راعي جديد '{sponsor.org_name or sponsor.person_name}' إلى المنصة. "
                    f"نوع الراعي هو {sponsor_type_name or 'غير محدد'}. يرجى مراجعته في لوحة الإدارة."
                ),
                user_ids=admin_user_ids,
            )

        except Exception as e:
            import logging

            logger = logging.getLogger(__name__)
            logger.error(f"Error sending admin notification for new sponsor: {str(e)}")

    def update(self, request, *args, **kwargs):
        """Update an existing sponsor."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        return CustomResponse(
            data=serializer.data,
            message_en="Sponsor updated successfully",
            message_ar="تم تحديث الراعي بنجاح",
        )

    def perform_update(self, serializer):
        """Handles document uploads while updating a sponsor."""
        sponsor = serializer.save()
        new_sponsor_documents = self.request.FILES.getlist("new_sponsor_documents")

        if new_sponsor_documents:
            # Remove existing documents
            sponsor.sponsor_documents.all().delete()
            # Upload new documents
            for document in new_sponsor_documents:
                SponsorDocument.objects.create(partner=sponsor, document=document)

    def destroy(self, request, *args, **kwargs):
        """Soft delete a sponsor."""
        instance = self.get_object()
        instance.is_deleted = True
        instance.deleted_at = now()
        instance.save(update_fields=["is_deleted", "deleted_at"])
        return CustomResponse(
            data=None,
            message_en="Sponsor soft deleted successfully",
            message_ar="تم حذف الراعي بنجاح (حذف ناعم)",
            status_code=204,
        )
