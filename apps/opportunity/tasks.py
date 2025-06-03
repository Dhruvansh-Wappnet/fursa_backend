# apps/opportunity/tasks.py
from __future__ import annotations

import logging
import os
import tempfile
import time
import uuid
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.template.loader import render_to_string
from django.utils import timezone
from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .constants import OpportunityStatusChoices
from .models import LearnServeOpportunity
from .models import LearnServeOpportunityRegistration
from .models import VolunteerOpportunity
from .models import VolunteerOpportunityRegistration
from apps.authentication.tasks import send_email_task
from apps.event.models import Event
from apps.event.models import EventRegistration
from apps.notification.models import Notification
from apps.notification.models import UserNotification
from apps.organizationprofile.constants import OrganizationStatusChoices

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
            event.save()


@shared_task
def send_three_day_reminder():
    """Task to send reminder 3 days before opportunity/event starts"""
    today = timezone.now().date()
    target_date = today + timedelta(days=3)

    # Volunteer Opportunities
    opportunities = VolunteerOpportunity.objects.filter(
        start_date=target_date, opportunity_status=OpportunityStatusChoices.UPCOMING
    )

    for opp in opportunities:
        registrations = VolunteerOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Upcoming Volunteer Opportunity: {opp.title_en}",
                title_ar=f"فرصة تطوعية قادمة: {opp.title_ar}",
                message_en=f"This is a reminder that your volunteer opportunity '{opp.title_en}' starts in 3 days on {opp.start_date}.",
                message_ar=f"هذا تذكير بأن فرصتك التطوعية '{opp.title_ar}' ستبدأ بعد 3 أيام في {opp.start_date}.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Reminder: Upcoming Volunteer Opportunity - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"This is a reminder that your volunteer opportunity '{opp.title_en}' starts in 3 days on {opp.start_date}.\n\n"
                f"Best regards,\nVolunteer Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # LearnServe Opportunities
    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
        start_date=target_date, opportunity_status=OpportunityStatusChoices.UPCOMING
    )

    for opp in learn_serve_opportunities:
        registrations = LearnServeOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Upcoming Learn & Serve Opportunity: {opp.title_en}",
                title_ar=f"فرصة تعلم وخدمة قادمة: {opp.title_ar}",
                message_en=f"This is a reminder that your Learn & Serve opportunity '{opp.title_en}' starts in 3 days on {opp.start_date}.",
                message_ar=f"هذا تذكير بأن فرصة التعلم والخدمة الخاصة بك '{opp.title_ar}' ستبدأ بعد 3 أيام في {opp.start_date}.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Reminder: Upcoming Learn & Serve Opportunity - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"This is a reminder that your Learn & Serve opportunity '{opp.title_en}' starts in 3 days on {opp.start_date}.\n\n"
                f"Best regards,\nLearn & Serve Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # Events
    events = Event.objects.filter(
        start_date=target_date, approval_status=OrganizationStatusChoices.APPROVED
    )

    for event in events:
        registrations = EventRegistration.objects.filter(
            event=event, registration_status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Upcoming Event: {event.title_en}",
                title_ar=f"حدث قادم: {event.title_ar}",
                message_en=f"This is a reminder that your event '{event.title_en}' starts in 3 days on {event.start_date}.",
                message_ar=f"هذا تذكير بأن الحدث الخاص بك '{event.title_ar}' سيبدأ بعد 3 أيام في {event.start_date}.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Reminder: Upcoming Event - {event.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"This is a reminder that your event '{event.title_en}' starts in 3 days on {event.start_date}.\n\n"
                f"Best regards,\nEvent Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )


@shared_task
def send_day_of_notification():
    """Task to send notification on the day of the opportunity/event"""
    today = timezone.now().date()

    # Volunteer Opportunities
    opportunities = VolunteerOpportunity.objects.filter(
        start_date=today, opportunity_status=OpportunityStatusChoices.INPROGRESS
    )

    for opp in opportunities:
        registrations = VolunteerOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Today: Volunteer Opportunity - {opp.title_en}",
                title_ar=f"اليوم: فرصة تطوعية - {opp.title_ar}",
                message_en=f"Your volunteer opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.",
                message_ar=f"فرصتك التطوعية '{opp.title_ar}' تبدأ اليوم في {opp.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Today: Volunteer Opportunity - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Your volunteer opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.\n\n"
                f"Best regards,\nVolunteer Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # LearnServe Opportunities
    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
        start_date=today, opportunity_status=OpportunityStatusChoices.INPROGRESS
    )

    for opp in learn_serve_opportunities:
        registrations = LearnServeOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Today: Learn & Serve Opportunity - {opp.title_en}",
                title_ar=f"اليوم: فرصة تعلم وخدمة - {opp.title_ar}",
                message_en=f"Your Learn & Serve opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.",
                message_ar=f"فرصة التعلم والخدمة الخاصة بك '{opp.title_ar}' تبدأ اليوم في {opp.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Today: Learn & Serve Opportunity - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Your Learn & Serve opportunity '{opp.title_en}' starts today at {opp.start_time}! We look forward to your participation.\n\n"
                f"Best regards,\nLearn & Serve Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # Events
    events = Event.objects.filter(
        start_date=today, approval_status=OrganizationStatusChoices.APPROVED
    )

    for event in events:
        registrations = EventRegistration.objects.filter(
            event=event, registration_status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Today: Event - {event.title_en}",
                title_ar=f"اليوم: حدث - {event.title_ar}",
                message_en=f"Your event '{event.title_en}' starts today at {event.start_time}! We look forward to your participation.",
                message_ar=f"الحدث الخاص بك '{event.title_ar}' يبدأ اليوم في {event.start_time}! نتطلع إلى مشاركتك.",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Today: Event - {event.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Your event '{event.title_en}' starts today at {event.start_time}! We look forward to your participation.\n\n"
                f"Best regards,\nEvent Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )


@shared_task
def send_completion_notification():
    """Task to send notification after opportunity/event completion"""
    today = timezone.now().date()
    yesterday = today - timedelta(days=1)

    # Volunteer Opportunities
    opportunities = VolunteerOpportunity.objects.filter(
        end_date=yesterday, opportunity_status=OpportunityStatusChoices.COMPLETED
    )

    for opp in opportunities:
        registrations = VolunteerOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Thank You: Volunteer Opportunity Completed - {opp.title_en}",
                title_ar=f"شكرًا: اكتملت الفرصة التطوعية - {opp.title_ar}",
                message_en=f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!",
                message_ar=f"شكرًا لمشاركتك في '{opp.title_ar}' التي اكتملت في {opp.end_date}. نحن نقدر مساهمتك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Thank You: Volunteer Opportunity Completed - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!\n\n"
                f"Best regards,\nVolunteer Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # LearnServe Opportunities
    learn_serve_opportunities = LearnServeOpportunity.objects.filter(
        end_date=yesterday, opportunity_status=OpportunityStatusChoices.COMPLETED
    )

    for opp in learn_serve_opportunities:
        registrations = LearnServeOpportunityRegistration.objects.filter(
            opportunity=opp, status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Thank You: Learn & Serve Opportunity Completed - {opp.title_en}",
                title_ar=f"شكرًا: اكتملت فرصة التعلم والخدمة - {opp.title_ar}",
                message_en=f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!",
                message_ar=f"شكرًا لمشاركتك في '{opp.title_ar}' التي اكتملت في {opp.end_date}. نحن نقدر مساهمتك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Thank You: Learn & Serve Opportunity Completed - {opp.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Thank you for participating in '{opp.title_en}' which completed on {opp.end_date}. We appreciate your contribution!\n\n"
                f"Best regards,\nLearn & Serve Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )

    # Events
    events = Event.objects.filter(
        end_date=yesterday, approval_status=OrganizationStatusChoices.APPROVED
    )

    for event in events:
        registrations = EventRegistration.objects.filter(
            event=event, registration_status=OrganizationStatusChoices.APPROVED
        )

        for reg in registrations:
            # Create notification with both languages
            notification = Notification.objects.create(
                title_en=f"Thank You: Event Completed - {event.title_en}",
                title_ar=f"شكرًا: اكتمل الحدث - {event.title_ar}",
                message_en=f"Thank you for participating in '{event.title_en}' which completed on {event.end_date}. We appreciate your attendance!",
                message_ar=f"شكرًا لمشاركتك في '{event.title_ar}' الذي اكتمل في {event.end_date}. نحن نقدر حضورك!",
            )
            UserNotification.objects.create(user=reg.user, notification=notification)

            # Send email
            subject = f"Thank You: Event Completed - {event.title_en}"
            plain_message = (
                f"Dear {reg.user.get_full_name()},\n\n"
                f"Thank you for participating in '{event.title_en}' which completed on {event.end_date}. We appreciate your attendance!\n\n"
                f"Best regards,\nEvent Team"
            )
            send_email_task.delay(
                subject=subject, plain_message=plain_message, recipient_list=[reg.user.email]
            )


@shared_task
# def generate_certificates_for_completed_learnserve_opportunities():
#     """Generate certificates for users of completed LearnServe opportunities."""
#     completed_opportunities = LearnServeOpportunity.objects.filter(
#         opportunity_status=OpportunityStatusChoices.COMPLETED
#     )

#     logger.info(
#         f"Generating certificates for {completed_opportunities.count()} completed LearnServe opportunities."
#     )

#     for opportunity in completed_opportunities:
#         # Check if the _learning_type value_en (converted to lowercase) is 'internship' or 'courses'
#         if (
#             opportunity._certificate_type
#             and opportunity._certificate_type.value_en.lower() == "forsa certificate"
#         ) and (
#             opportunity._learning_type
#             and opportunity._learning_type.value_en.lower() in ["internship", "courses"]
#         ):
#             registrations = LearnServeOpportunityRegistration.objects.filter(
#                 opportunity=opportunity, is_attended=True, is_certified=False
#             )

#             for registration in registrations:
#                 try:
#                     # Prepare dynamic data for the certificate
#                     organizer_profile = getattr(
#                         opportunity.created_by, "organizer_profile", None
#                     )
#                     context = {
#                         "name": registration.user.get_full_name(),
#                         "course": opportunity.title_en,
#                         "start_date": opportunity.start_date.strftime("%Y-%m-%d"),
#                         "end_date": opportunity.end_date.strftime("%Y-%m-%d"),
#                         "instructor": opportunity.created_by.get_full_name(),
#                         "instructor_title": getattr(
#                             opportunity.created_by, "title", "Instructor"
#                         ),
#                         "organization_name": getattr(
#                             organizer_profile, "organization_name", "Organization"
#                         ),
#                     }

#                     # Render HTML for the certificate
#                     html_string = render_to_string("Certificate/cerificate.html", context)
#                     with tempfile.NamedTemporaryFile(
#                         suffix=".html", delete=False, mode="w", encoding="utf-8"
#                     ) as temp_html:
#                         temp_html.write(html_string)
#                         temp_html_path = temp_html.name

#                     # Setup headless Chrome
#                     # chrome_options = Options()
#                     # chrome_options.add_argument("--headless")
#                     # chrome_options.add_argument("--disable-gpu")
#                     # chrome_options.add_argument("--window-size=1200,990")
#                     # chrome_options.add_argument("--force-device-scale-factor=1")
#                     # chrome_options.add_argument("--no-sandbox")  # Bypass OS security model
#                     # chrome_options.add_argument("--disable-dev-shm-usage")
#                     # chrome_options.add_argument("executable_path=/usr/bin/chromium-browser")

#                     # driver = webdriver.Chrome(options=chrome_options)

#                     chrome_options = Options()
#                     chrome_options.add_argument("--headless")
#                     chrome_options.add_argument("--disable-gpu")
#                     chrome_options.add_argument("--window-size=1200,990")
#                     chrome_options.add_argument("--force-device-scale-factor=1")
#                     chrome_options.add_argument("--no-sandbox")
#                     chrome_options.add_argument("--disable-dev-shm-usage")
#                     service = Service("/usr/bin/chromedriver")  # correct path to chromedriver
#                     driver = webdriver.Chrome(service=service, options=chrome_options)

#                     logger.info(
#                         f"Loading certificate HTML for user {registration.user.id} from {temp_html_path}"
#                     )

#                     driver.get(f"file://{temp_html_path}")
#                     WebDriverWait(driver, 10).until(
#                         lambda d: d.execute_script("return document.readyState") == "complete"
#                     )
#                     logger.info(f"Certificate HTML loaded for user {registration.user.id}")

#                     logger.info(f"Certificate HTML loaded for user {registration.user.id}")

#                     # Wait to ensure rendering
#                     time.sleep(1)

#                     # Optional: Ensure no scroll/margin
#                     driver.execute_script(
#                         """
#                         document.body.style.margin = '0';
#                         document.body.style.padding = '0';
#                         document.body.style.overflow = 'hidden';
#                     """
#                     )

#                     logger.info(f"Taking screenshot for user {registration.user.id}")

#                     # Find the certificate container
#                     # element = driver.find_element(By.CLASS_NAME, "certificate-container")

#                     element = driver.find_element(By.CLASS_NAME, "certificate-container")

#                     logger.info(f"Found certificate element for user {registration.user.id}")

#                     # Take screenshot of the exact element only
#                     image_data = element.screenshot_as_png

#                     logger.info(f"Screenshot taken for user {registration.user.id}")

#                     # Clean up
#                     driver.quit()

#                     logger.info(f"Driver quit for user {registration.user.id}")
#                     os.remove(temp_html_path)

#                     logger.info(f"Temporary HTML file removed for user {registration.user.id}")

#                     # Save image
#                     filename = f"{registration.user.get_full_name().replace(' ', '_')}_{uuid.uuid4()}.png"

#                     logger.info(
#                         f"Saving certificate image for user {registration.user.id} as {filename}"
#                     )

#                     file_path = os.path.join(
#                         settings.STORAGE_PATH,
#                         "learn_serve_certificates",
#                         str(opportunity.id),
#                         filename,
#                     )

#                     logger.info(f"File path for certificate image: {file_path}")

#                     image_file = ContentFile(image_data)
#                     default_storage.save(file_path, image_file)

#                     # Generate download URL
#                     download_url = default_storage.url(file_path)

#                     logger.info(
#                         f"Certificate image URL generated for user {registration.user.id}: {download_url}"
#                     )

#                     # Store the generated certificate image URL in the registration
#                     registration.certificate_image = download_url
#                     registration.is_certified = True
#                     registration.save()

#                     logger.info(
#                         f"Certificate generated and saved for user {registration.user.id}"
#                     )
#                 except Exception as e:
#                     # Log error for debugging
#                     print(f"Error generating certificate for user {registration.user.id}: {e}")


def generate_certificates_for_completed_learnserve_opportunities():
    """Generate certificates for users of completed LearnServe opportunities."""
    completed_opportunities = LearnServeOpportunity.objects.filter(
        opportunity_status=OpportunityStatusChoices.COMPLETED
    )

    logger.info(
        f"Generating certificates for {completed_opportunities.count()} completed LearnServe opportunities."
    )

    for opportunity in completed_opportunities:
        if (
            opportunity._certificate_type
            and opportunity._certificate_type.value_en.lower() == "forsa certificate"
        ) and (
            opportunity._learning_type
            and opportunity._learning_type.value_en.lower() in ["internship", "courses"]
        ):
            registrations = LearnServeOpportunityRegistration.objects.filter(
                opportunity=opportunity, is_attended=True, is_certified=False
            )

            for registration in registrations:
                try:
                    organizer_profile = getattr(
                        opportunity.created_by, "organizer_profile", None
                    )
                    context = {
                        "name": registration.user.get_full_name(),
                        "course": opportunity.title_en,
                        "start_date": opportunity.start_date.strftime("%Y-%m-%d"),
                        "end_date": opportunity.end_date.strftime("%Y-%m-%d"),
                        "instructor": opportunity.created_by.get_full_name(),
                        "instructor_title": getattr(
                            opportunity.created_by, "title", "Instructor"
                        ),
                        "organization_name": getattr(
                            organizer_profile, "organization_name", "Organization"
                        ),
                    }

                    html_string = render_to_string("Certificate/cerificate.html", context)

                    with tempfile.NamedTemporaryFile(
                        suffix=".html", delete=False, mode="w", encoding="utf-8"
                    ) as temp_html:
                        temp_html.write(html_string)
                        temp_html_path = temp_html.name

                    chrome_options = Options()
                    chrome_options.add_argument("--headless")
                    chrome_options.add_argument("--disable-gpu")
                    chrome_options.add_argument("--window-size=1200,990")
                    chrome_options.add_argument("--force-device-scale-factor=1")
                    chrome_options.add_argument("--no-sandbox")
                    chrome_options.add_argument("--disable-dev-shm-usage")
                    service = Service("/usr/bin/chromedriver")
                    driver = webdriver.Chrome(service=service, options=chrome_options)

                    logger.info(
                        f"Loading certificate HTML for user {registration.user.id} from {temp_html_path}"
                    )
                    driver.get(f"file://{temp_html_path}")

                    # Wait for document readiness
                    WebDriverWait(driver, 10).until(
                        lambda d: d.execute_script("return document.readyState") == "complete"
                    )

                    logger.info(f"Certificate HTML loaded for user {registration.user.id}")

                    time.sleep(1)

                    driver.execute_script(
                        """
                        document.body.style.margin = '0';
                        document.body.style.padding = '0';
                        document.body.style.overflow = 'hidden';
                    """
                    )

                    logger.info(f"Taking screenshot for user {registration.user.id}")

                    try:
                        WebDriverWait(driver, 10).until(
                            EC.presence_of_element_located(
                                (By.CLASS_NAME, "certificate-container")
                            )
                        )
                        element = driver.find_element(By.CLASS_NAME, "certificate-container")
                    except TimeoutException:
                        logger.error(
                            f".certificate-container not found for user {registration.user.id}"
                        )
                        logger.debug(driver.page_source)
                        driver.quit()
                        os.remove(temp_html_path)
                        continue

                    logger.info(f"Found certificate element for user {registration.user.id}")

                    image_data = element.screenshot_as_png

                    driver.quit()
                    os.remove(temp_html_path)

                    filename = f"{registration.user.get_full_name().replace(' ', '_')}_{uuid.uuid4()}.png"
                    file_path = os.path.join(
                        settings.STORAGE_PATH,
                        "learn_serve_certificates",
                        str(opportunity.id),
                        filename,
                    )

                    image_file = ContentFile(image_data)
                    default_storage.save(file_path, image_file)

                    download_url = default_storage.url(file_path)

                    registration.certificate_image = download_url
                    registration.is_certified = True
                    registration.save()

                    logger.info(
                        f"Certificate generated and saved for user {registration.user.id}"
                    )

                except Exception as e:
                    logger.exception(
                        f"Error generating certificate for user {registration.user.id}"
                    )
