# apps/opportunity/tasks.py
from __future__ import annotations

import logging
import os
import subprocess  # noqa
import tempfile
import time
import uuid
from datetime import timedelta
from io import BytesIO

from celery import shared_task
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models import F
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from selenium import webdriver  # noqa
from selenium.webdriver.chrome.options import Options  # noqa
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By  # noqa
from selenium.webdriver.support import expected_conditions as EC  # noqa
from selenium.webdriver.support.ui import WebDriverWait  # noqa

from .constants import OpportunityStatusChoices
from .models import LearnServeOpportunity
from .models import LearnServeOpportunityRegistration
from .models import VolunteerOpportunity
from .models import VolunteerOpportunityRegistration
from apps.authentication.constants import UserType
from apps.authentication.tasks import send_dynamic_email
from apps.event.models import Event
from apps.event.models import EventRegistration
from apps.notification.models import Notification
from apps.notification.models import UserNotification
from apps.organizationprofile.constants import OrganizationStatusChoices
from apps.organizationprofile.models import OrganizationStatistics


# Volunteer Opportunity Tasks
logger = logging.getLogger(__name__)


@shared_task
def update_opportunity_status():
    """Task to update opportunity status based on start and end dates"""
    today = timezone.now().date()

    # Update Volunteer Opportunities
    opportunities = VolunteerOpportunity.objects.all()
    for opp in opportunities:
        if opp.start_date > today:
            new_status = OpportunityStatusChoices.UPCOMING
        elif opp.start_date <= today <= opp.end_date:
            new_status = OpportunityStatusChoices.INPROGRESS
        elif opp.end_date < today:
            new_status = OpportunityStatusChoices.COMPLETED

        if opp.opportunity_status != new_status:
            opp.opportunity_status = new_status

            # Change private volunteer opportunities to public when completed
            if new_status == OpportunityStatusChoices.COMPLETED and not opp.is_public:
                opp.is_public = True
                logger.info(
                    f"Volunteer opportunity {opp.id} ({opp.title_en}) changed from private to public upon completion."
                )

            if new_status == OpportunityStatusChoices.COMPLETED:
                for sponsor_image in opp.opportunity_sponsor_images.all():
                    if sponsor_image.organization:
                        org_user = sponsor_image.organization.user
                        event_date = getattr(opp, "start_date", None) or timezone.now().date()
                        stats, created = OrganizationStatistics.objects.get_or_create(
                            user=org_user,
                            year=event_date.year,
                            month=event_date.month,
                            defaults={"sponsored": 0},
                        )
                        if not created:
                            stats.sponsored = F("sponsored") + 0
                            stats.save()

            opp.save()

    # Update LearnServe Opportunities
    learn_serve_opportunities = LearnServeOpportunity.objects.all()
    for opp in learn_serve_opportunities:
        if opp.start_date > today:
            new_status = OpportunityStatusChoices.UPCOMING
        elif opp.start_date <= today <= opp.end_date:
            new_status = OpportunityStatusChoices.INPROGRESS
        elif opp.end_date < today:
            new_status = OpportunityStatusChoices.COMPLETED

        if opp.opportunity_status != new_status:
            opp.opportunity_status = new_status
            opp.save()

            # Call certificate generation if status is COMPLETED
            if new_status == OpportunityStatusChoices.COMPLETED:
                logger.info(
                    f"Opportunity {opp.id} marked as COMPLETED, generating certificates."
                )
                generate_certificates_for_completed_learnserve_opportunities.delay()

                for sponsor_image in opp.opportunity_sponsor_images.all():
                    if sponsor_image.organization:
                        org_user = sponsor_image.organization.user
                        event_date = getattr(opp, "start_date", None) or timezone.now().date()
                        stats, created = OrganizationStatistics.objects.get_or_create(
                            user=org_user,
                            year=event_date.year,
                            month=event_date.month,
                            defaults={"sponsored": 0},
                        )
                        if not created:
                            stats.sponsored = F("sponsored") + 0
                            stats.save()

    # Update Events
    events = Event.objects.all()
    for event in events:
        if event.start_date > today:
            new_status = OpportunityStatusChoices.UPCOMING
        elif event.start_date <= today <= event.end_date:
            new_status = OpportunityStatusChoices.INPROGRESS
        elif event.end_date < today:
            new_status = OpportunityStatusChoices.COMPLETED

        # We need to save this to a field in the Event model
        # Check if event has event_status attribute, otherwise we need to implement this feature
        if hasattr(event, "event_status") and event.event_status != new_status:
            event.event_status = new_status

            if new_status == OpportunityStatusChoices.COMPLETED:
                for sponsor_image in event.event_sponsor_images.all():
                    if sponsor_image.organization:
                        org_user = sponsor_image.organization.user
                        event_date = (
                            getattr(event, "start_date", None) or timezone.now().date()
                        )
                        stats, created = OrganizationStatistics.objects.get_or_create(
                            user=org_user,
                            year=event_date.year,
                            month=event_date.month,
                            defaults={"sponsored": 0},
                        )
                        if not created:
                            stats.sponsored = F("sponsored") + 0
                            stats.save()
            event.save()


@shared_task
def send_three_day_reminder():
    today = timezone.now().date()
    target_date = today + timedelta(days=3)
    logger.info(f"Sending 3-day reminder for opportunities on {today}")
    logger.info(f"Sending 3-day reminder for opportunities on {target_date}")

    # Volunteer Opportunities
    volunteer_opps = VolunteerOpportunity.objects.filter(
        start_date=target_date,
        opportunity_status=OpportunityStatusChoices.UPCOMING,
    )
    for opp in volunteer_opps:
        for reg in VolunteerOpportunityRegistration.objects.filter(opportunity=opp):
            # NOTIFICATION_KEY: UPCOMING_VOLUNTEER_OPPORTUNITY
            Notification.objects.create(
                title_en=f"Upcoming Volunteer Opportunity: {opp.title_en}",
                title_ar=f"فرصة تطوعية قادمة: {opp.title_ar}",
                message_en=f"Reminder: Your opportunity '{opp.title_en}' starts in 3 days.",
                message_ar=f"تذكير: فرصتك التطوعية '{opp.title_ar}' تبدأ بعد 3 أيام.",
            )
            send_dynamic_email(
                template_name="volunteer_three_day_reminder",
                user=reg.user,
                context={
                    "user_name": reg.user.get_full_name(),
                    "opportunity_title": opp.title_en,
                    "start_date": opp.start_date,
                },
            )

    # Learn & Serve Opportunities
    learnserve_opps = LearnServeOpportunity.objects.filter(
        start_date=target_date,
        opportunity_status=OpportunityStatusChoices.UPCOMING,
    )
    logger.info(
        f"Sending 3-day reminder for {learnserve_opps.count()} Learn & Serve opportunities."
    )
    for opp in learnserve_opps:
        logger.info(f"Processing Learn & Serve opportunity {opp.id}")
        for reg in LearnServeOpportunityRegistration.objects.filter(opportunity=opp):
            logger.info(
                f"Sending 3-day reminder for Learn & Serve opportunity {opp.id} to user {reg.user.id}"
            )
            # NOTIFICATION_KEY: UPCOMING_LEARN_SHARE
            Notification.objects.create(
                title_en=f"Upcoming Learn & Share: {opp.title_en}",
                title_ar=f'فرصة "تعلم و شارك" قادمة: {opp.title_ar}',
                message_en=f"Reminder: Your Learn & Share opportunity '{opp.title_en}' starts in 3 days.",
                message_ar=f"تذكير: فرصة \"تعلم و شارك\" الخاصة بك '{opp.title_ar}' تبدأ بعد 3 أيام.",
            )
            send_dynamic_email(
                template_name="learnserve_three_day_reminder",
                user=reg.user,
                context={
                    "user_name": reg.user.get_full_name(),
                    "opportunity_title": opp.title_en,
                    "start_date": opp.start_date,
                },
            )

    # Events
    events = Event.objects.filter(
        start_date=target_date,
        approval_status=OrganizationStatusChoices.APPROVED,
    )
    for event in events:
        for reg in EventRegistration.objects.filter(event=event):
            # NOTIFICATION_KEY: UPCOMING_EVENT
            Notification.objects.create(
                title_en=f"Upcoming Event: {event.title_en}",
                title_ar=f"فعالية قادمة: {event.title_ar}",
                message_en=f"Reminder: Your event '{event.title_en}' starts in 3 days.",
                message_ar=f"تذكير: الفعالية الخاصة بك '{event.title_ar}' يبدأ بعد 3 أيام.",
            )
            send_dynamic_email(
                template_name="event_three_day_reminder",
                user=reg.user,
                context={
                    "user_name": reg.user.get_full_name(),
                    "opportunity_title": event.title_en,
                    "start_date": event.start_date,
                },
            )


@shared_task
def send_day_of_notification():
    """Send same-day notifications for Volunteer, Learn & Serve, and Event opportunities"""
    today = timezone.now().date()

    # Volunteer Opportunities
    for opp in VolunteerOpportunity.objects.filter(
        start_date=today, opportunity_status=OpportunityStatusChoices.INPROGRESS
    ):
        for reg in VolunteerOpportunityRegistration.objects.filter(opportunity=opp):
            # NOTIFICATION_KEY: TODAY_VOLUNTEER_OPPORTUNITY
            notification = Notification.objects.create(
                title_en=f"Today: Volunteer Opportunity - {opp.title_en}",
                title_ar=f"اليوم: فرصة تطوعية - {opp.title_ar}",
                message_en=f"Your volunteer opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.",
                message_ar=f"فرصتك التطوعية '{opp.title_ar}' تبدأ اليوم في {opp.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            send_dynamic_email(
                template_name="volunteer_day_of_notification",
                user=reg.user,
                context={"user": reg.user, "opportunity": opp},
            )

    # Learn & Serve Opportunities
    for opp in LearnServeOpportunity.objects.filter(
        start_date=today, opportunity_status=OpportunityStatusChoices.INPROGRESS
    ):
        for reg in LearnServeOpportunityRegistration.objects.filter(opportunity=opp):
            # NOTIFICATION_KEY: TODAY_LEARN_SHARE_OPPORTUNITY
            notification = Notification.objects.create(
                title_en=f"Today: Learn & Share Opportunity - {opp.title_en}",
                title_ar=f'اليوم: فرصة "تعلم و شارك" - {opp.title_ar}',
                message_en=f"Your Learn & Share opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.",
                message_ar=f"فرصة \"تعلم و شارك\" الخاصة بك '{opp.title_ar}' تبدأ اليوم في {opp.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            send_dynamic_email(
                template_name="learnserve_day_of_notification",
                user=reg.user,
                context={"user": reg.user, "opportunity": opp},
            )

    # Events
    for event in Event.objects.filter(
        start_date=today, approval_status=OrganizationStatusChoices.APPROVED
    ):
        for reg in EventRegistration.objects.filter(event=event):
            # NOTIFICATION_KEY: TODAY_EVENT
            notification = Notification.objects.create(
                title_en=f"Today: Event - {event.title_en}",
                title_ar=f"اليوم: فعالية - {event.title_ar}",
                message_en=f"Your event '{event.title_en}' starts today at {event.start_time}! We look forward to your participation.",
                message_ar=f"الفعالية الخاصة بك '{event.title_ar}' يبدأ اليوم في {event.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            send_dynamic_email(
                template_name="event_day_of_notification",
                user=reg.user,
                context={"user": reg.user, "opportunity": event},
            )


@shared_task
def send_completion_notification():
    """Send thank you notifications after opportunity/event completion (1 day after end_date)"""
    today = timezone.now().date()
    yesterday = today - timedelta(days=1)

    # Volunteer Opportunities
    volunteer_opps = VolunteerOpportunity.objects.filter(
        end_date=yesterday, opportunity_status=OpportunityStatusChoices.COMPLETED
    )

    for opp in volunteer_opps:
        registrations = VolunteerOpportunityRegistration.objects.filter(opportunity=opp)

        for reg in registrations:
            # NOTIFICATION_KEY: THANK_YOU_VOLUNTEER_OPPORTUNITY_COMPLETED
            notification = Notification.objects.create(
                title_en=f"Thank You: Volunteer Opportunity Completed - {opp.title_en}",
                title_ar=f"شكرًا: اكتملت الفرصة التطوعية - {opp.title_ar}",
                message_en=f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!",
                message_ar=f"شكرًا لمشاركتك في '{opp.title_ar}' التي اكتملت في {opp.end_date}. نحن نقدر مساهمتك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            send_dynamic_email(
                template_name="volunteer_completion_notification",
                user=reg.user,
                context={"user": reg.user, "opportunity": opp},
            )

    # Learn & Serve Opportunities
    learnserve_opps = LearnServeOpportunity.objects.filter(
        end_date=yesterday, opportunity_status=OpportunityStatusChoices.COMPLETED
    )

    for opp in learnserve_opps:
        registrations = LearnServeOpportunityRegistration.objects.filter(opportunity=opp)

        for reg in registrations:
            # NOTIFICATION_KEY: THANK_YOU_LEARN_SHARE_OPPORTUNITY_COMPLETED
            notification = Notification.objects.create(
                title_en=f"Thank You: Learn & Share Opportunity Completed - {opp.title_en}",
                title_ar=f'شكرًا: اكتملت فرصة "تعلم و شارك" - {opp.title_ar}',
                message_en=f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!",
                message_ar=f"شكرًا لمشاركتك في '{opp.title_ar}' التي اكتملت في {opp.end_date}. نحن نقدر مساهمتك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            send_dynamic_email(
                template_name="learnserve_completion_notification",
                user=reg.user,
                context={"user": reg.user, "opportunity": opp},
            )

    # Events
    events = Event.objects.filter(
        end_date=yesterday, approval_status=OrganizationStatusChoices.APPROVED
    )

    for event in events:
        registrations = EventRegistration.objects.filter(event=event)

        for reg in registrations:
            # NOTIFICATION_KEY: THANK_YOU_EVENT_COMPLETED
            notification = Notification.objects.create(
                title_en=f"Thank You: Event Completed - {event.title_en}",
                title_ar=f"شكرًا: اكتملت الفعالية - {event.title_ar}",
                message_en=f"Thank you for participating in '{event.title_en}' which completed on {event.end_date}. We appreciate your attendance!",
                message_ar=f"شكرًا لمشاركتك في '{event.title_ar}' الذي اكتمل في {event.end_date}. نحن نقدر حضورك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            send_dynamic_email(
                template_name="event_completion_notification",
                user=reg.user,
                context={"user": reg.user, "opportunity": event},
            )


@shared_task
def generate_certificates_for_completed_learnserve_opportunities():
    completed_opportunities = LearnServeOpportunity.objects.filter(
        opportunity_status=OpportunityStatusChoices.COMPLETED
    )

    logger.info(
        f"Generating certificates for {completed_opportunities.count()} completed LearnServe opportunities."
    )

    for opportunity in completed_opportunities:
        certificate_type = (
            opportunity._certificate_type.value_en.lower()
            if opportunity._certificate_type
            else None
        )
        learning_type = (
            opportunity._learning_type.value_en.lower() if opportunity._learning_type else None
        )

        # Case 1: Forsa Certificates (keep logic same)
        if certificate_type == "forsa certificate" and learning_type in [
            "internship",
            "course",
        ]:
            registrations = LearnServeOpportunityRegistration.objects.filter(
                opportunity=opportunity, is_attended=True, is_certified=False
            )

            for registration in registrations:
                try:
                    organizer_profile = getattr(
                        opportunity.created_by, "organizer_profile", None
                    )

                    if (
                        opportunity.created_by.user_type == UserType.ORGANIZATIONS
                        and organizer_profile
                    ):
                        instructor_name = (  # noqa
                            organizer_profile.company_name or "Organization"
                        )
                    else:
                        instructor_name = (  # noqa
                            opportunity.created_by.get_full_name() or "Instructor"
                        )

                    context = {
                        "name": registration.user.get_full_name(),
                        "course": opportunity.title_en,
                        "start_date": opportunity.start_date.strftime("%d-%m-%Y"),
                        "end_date": opportunity.end_date.strftime("%d-%m-%Y"),
                        "instructor": opportunity.created_by.get_full_name(),
                        "instructor_title": getattr(
                            opportunity.created_by, "title", "Instructor"
                        ),
                        "organization_name": getattr(
                            organizer_profile, "organization_name", "Organization"
                        ),
                    }

                    html_string = render_to_string("Certificate/certificate.html", context)
                    with tempfile.NamedTemporaryFile(
                        suffix=".html", delete=False, mode="w", encoding="utf-8"
                    ) as temp_html:
                        temp_html.write(html_string)
                        temp_html_path = temp_html.name

                    chrome_options = Options()
                    chrome_options.add_argument("--headless=new")
                    chrome_options.add_argument("--disable-gpu")
                    # Print-quality viewport: 3300×2550px (11×8.5 inches @ 300 DPI)
                    chrome_options.add_argument("--window-size=3300,2315")
                    # Device scale factor 2 = 600 DPI equivalent for ultra-crisp output
                    chrome_options.add_argument("--force-device-scale-factor=2")
                    chrome_options.add_argument("--no-sandbox")
                    chrome_options.add_argument("--disable-dev-shm-usage")
                    chrome_options.add_argument("--disable-web-security")
                    chrome_options.add_argument("--allow-running-insecure-content")
                    # Enhanced rendering options for maximum quality
                    chrome_options.add_argument("--high-dpi-support=1")
                    chrome_options.add_argument("--force-color-profile=srgb")
                    chrome_options.add_argument("--disable-software-rasterizer")
                    chrome_options.add_argument(
                        "--enable-features=NetworkService,NetworkServiceInProcess"
                    )
                    chrome_options.add_argument("--disable-features=VizDisplayCompositor")
                    # Set preferences for better image rendering
                    prefs = {
                        "profile.default_content_setting_values.images": 1,
                        "profile.managed_default_content_settings.images": 1,
                    }
                    chrome_options.add_experimental_option("prefs", prefs)

                    service = Service("/usr/bin/chromedriver")
                    driver = webdriver.Chrome(service=service, options=chrome_options)

                    # Set viewport for high-DPI rendering via Chrome DevTools Protocol
                    driver.execute_cdp_cmd(
                        "Emulation.setDeviceMetricsOverride",
                        {
                            "width": 3300,
                            "height": 2315,
                            "deviceScaleFactor": 2,  # 2x scale = 600 DPI equivalent
                            "mobile": False,
                        },
                    )

                    url = f"{settings.BACKEND_HOST}{reverse('certificate_preview', args=[registration.id])}"
                    driver.get(url)
                    WebDriverWait(driver, 15).until(
                        lambda d: d.execute_script("return document.readyState") == "complete"
                    )
                    # Extended wait time to ensure SVG and all resources are fully rendered
                    time.sleep(5)

                    driver.execute_script(
                        """
                        document.body.style.margin = '0';
                        document.body.style.padding = '0';
                        document.body.style.overflow = 'hidden';
                        document.documentElement.style.margin = '0';
                        document.documentElement.style.padding = '0';
                        var certificates = document.querySelectorAll('.certificate-container, .certificate, [class*="certificate"], [id*="certificate"]');
                        certificates.forEach(function(cert) {
                            cert.style.margin = '0';
                            cert.style.padding = '0';
                        });
                    """
                    )

                    # Capture high-resolution screenshot of certificate container only (not body)
                    certificate_element = driver.find_element(
                        By.CLASS_NAME, "certificate-container"
                    )
                    png_data = certificate_element.screenshot_as_png
                    driver.quit()
                    os.remove(temp_html_path)

                    # Open image and save at maximum quality with DPI metadata
                    image = Image.open(BytesIO(png_data))

                    # Save as PNG with maximum quality, no compression, with 300 DPI metadata
                    buffer = BytesIO()
                    image.save(
                        buffer,
                        format="PNG",
                        compress_level=0,  # No compression for maximum quality
                        optimize=False,  # Skip optimization to preserve quality
                        dpi=(300, 300),  # Embed 300 DPI metadata for print
                    )
                    image_data = buffer.getvalue()

                    filename = f"{registration.user.get_full_name().replace(' ', '_')}_{uuid.uuid4()}.png"
                    relative_path = os.path.join(
                        "learn_serve_certificates", str(opportunity.id), filename
                    )
                    full_path = os.path.join(settings.STORAGE_PATH, relative_path)
                    os.makedirs(os.path.dirname(full_path), exist_ok=True)

                    image_file = ContentFile(image_data)
                    default_storage.save(full_path, image_file)

                    if hasattr(registration._meta.get_field("certificate_image"), "upload_to"):
                        registration.certificate_image.name = full_path
                    else:
                        registration.certificate_image = default_storage.url(full_path)

                    registration.is_certified = True
                    registration.save()

                    # Update volunteer statistics
                    volunteer_profile = getattr(registration.user, "volunteer_profile", None)
                    if volunteer_profile:
                        volunteer_profile.total_certificates += 1
                        volunteer_profile.save(update_fields=["total_certificates"])

                    logger.info(
                        f"Certificate generated for {registration.user.id} at {relative_path}"
                    )

                except Exception as e:
                    logger.error(
                        f"Error generating certificate for user {registration.user.id}: {e}"
                    )
                    try:
                        driver.quit()
                    except:  # noqa
                        pass

        # Case 2: Organization Certificates
        elif certificate_type == "organizer’s certificate":
            registrations = LearnServeOpportunityRegistration.objects.filter(
                opportunity=opportunity, is_attended=True, is_certified=False
            )

            for registration in registrations:
                try:
                    registration.is_certified = True
                    registration.save()

                    # Update volunteer statistics
                    volunteer_profile = getattr(registration.user, "volunteer_profile", None)
                    if volunteer_profile:
                        volunteer_profile.total_certificates += 1
                        volunteer_profile.save(update_fields=["total_certificates"])

                    logger.info(
                        f"Organization certificate credited to user {registration.user.id}"
                    )

                except Exception as e:
                    logger.error(
                        f"Error updating organization certificate for user {registration.user.id}: {e}"  # noqa
                    )
