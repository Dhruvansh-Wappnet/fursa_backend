from __future__ import annotations

from datetime import datetime
from datetime import timedelta

from celery import shared_task
from django.utils.timezone import now

from .constants import EventStatus as es
from .models import Opportunity
from .models import Workshop
from apps.authentication.tasks import send_email_task
from apps.notification.models import Notification
from apps.profile.models import VolunteerRegistration
from apps.profile.models import VolunteerYearlyHour


@shared_task
def send_event_reminders():
    """
    Task to send reminders to volunteers for events happening in 3 days.
    """
    reminder_date = now() + timedelta(days=3)

    # Filter Opportunities
    upcoming_opportunities = Opportunity.objects.filter(
        start_datetime__date=reminder_date.date(),
        is_published=True,
        event_status=es.UPCOMING,
    )

    # Filter Workshops
    upcoming_workshops = Workshop.objects.filter(
        start_datetime__date=reminder_date.date(),
        is_published=True,
        event_status=es.UPCOMING,
    )

    # Send reminders for Opportunities
    for opportunity in upcoming_opportunities:
        registrations = VolunteerRegistration.objects.filter(opportunity=opportunity)
        for registration in registrations:
            send_email_task.delay(
                subject=f"Reminder: {opportunity.title} in 3 days",
                message=f"Dear {registration.volunteer.user.first_name}, "
                " \n\nThis is a reminder that you have registered for the event "
                f"'{opportunity.title}' happening on {opportunity.start_datetime}"
                f" at {opportunity.location}.\n\nBest regards,\nEvent Team",
                recipient_list=[registration.volunteer.user.email],
            )

    # Send reminders for Workshops
    for workshop in upcoming_workshops:
        registrations = VolunteerRegistration.objects.filter(workshop=workshop)
        for registration in registrations:
            send_email_task.delay(
                subject=f"Reminder: {workshop.title} in 3 days",
                message=f"Dear {registration.volunteer.user.first_name}, "
                "\n\nThis is a reminder that you have registered for the workshop "
                f"'{workshop.title}' happening on {workshop.start_datetime} "
                f"at {workshop.location}.\n\nBest regards,\nEvent Team",
                recipient_list=[registration.volunteer.user.email],
            )


@shared_task
def send_event_day_notifications():
    today = now().date()

    # Fetch opportunities and workshops happening today
    opportunities_today = Opportunity.objects.filter(
        start_datetime__date=today, is_published=True
    )
    workshops_today = Workshop.objects.filter(start_datetime__date=today, is_published=True)

    # Prepare and send notifications for Opportunities
    for opportunity in opportunities_today:
        registrations = VolunteerRegistration.objects.filter(opportunity=opportunity)
        volunteers = [registration.volunteer.user for registration in registrations]

        if volunteers:
            notification = Notification.objects.create(
                title=f"Reminder: {opportunity.title} is happening today!",
                message=f"Don't forget to attend the opportunity '{opportunity.title}'"
                f" at {opportunity.start_datetime.strftime('%H:%M %p')} "
                f"at {opportunity.location}. We look forward to seeing you!",
            )
            notification.users.set(volunteers)

    # Prepare and send notifications for Workshops
    for workshop in workshops_today:
        registrations = VolunteerRegistration.objects.filter(workshop=workshop)
        volunteers = [registration.volunteer.user for registration in registrations]

        if volunteers:
            notification = Notification.objects.create(
                title=f"Reminder: {workshop.title} is happening today!",
                message=f"Don't forget to attend the workshop '{workshop.title}' "
                f"at {workshop.start_datetime.strftime('%H:%M %p')} "
                f"at {workshop.location}. We look forward to seeing you!",
            )
            notification.users.set(volunteers)

    return (
        f"Notifications sent for {len(opportunities_today)} opportunities "
        f"and {len(workshops_today)} workshops."
    )


@shared_task
def check_and_update_event_status():
    current_time = now()
    current_datetime = datetime.now()

    # Update Opportunities
    opportunities_updated_to_ongoing = Opportunity.objects.filter(  # noqa
        start_datetime__lte=current_time,
        end_datetime__gte=current_time,
        event_status=es.UPCOMING,
    ).update(event_status=es.ONGOING)

    # Update Opportunities from ONGOING to COMPLETE
    opportunities_to_complete = Opportunity.objects.filter(
        end_datetime__lt=current_time,
        event_status=es.ONGOING,
    )

    for opportunity in opportunities_to_complete:
        opportunity.event_status = es.COMPLETED
        opportunity.save()

        volunteer_regs = VolunteerRegistration.objects.filter(opportunity=opportunity)
        for reg in volunteer_regs:
            volunteer = reg.volunteer
            if opportunity.volunteering_time:
                volunteering_hours = opportunity.volunteering_time.total_seconds() / 3600.0
                volunteer.total_volunteer_hours += volunteering_hours

                # Update VolunteerYearlyHour
                yearly_record, created = VolunteerYearlyHour.objects.get_or_create(
                    volunteer=volunteer,
                    year=current_datetime,
                )
                yearly_record.hours_worked += volunteering_hours
                yearly_record.save()

            volunteer.total_opportunities_participated += 1
            volunteer.save()

            # Send post-event notification for Opportunity
            send_post_event_notification(volunteer, opportunity.title)

    # Update Workshops
    workshops_updated_to_ongoing = Workshop.objects.filter(  # noqa
        start_datetime__lte=current_time,
        end_datetime__gte=current_time,
        event_status=es.UPCOMING,
    ).update(event_status=es.ONGOING)

    # Update Workshops from ONGOING to COMPLETE
    workshops_to_complete = Workshop.objects.filter(
        end_datetime__lt=current_time,
        event_status=es.ONGOING,
    )

    for workshop in workshops_to_complete:
        workshop.event_status = es.COMPLETED
        workshop.save()

        # Update Volunteer Statistics for Workshops
        volunteer_regs = VolunteerRegistration.objects.filter(
            workshop=workshop,
            attendance=True,
        )
        for reg in volunteer_regs:
            if not reg.is_certificate:
                # Generate certificate for the volunteer
                try:
                    certificate_file = generate_certificate_for_volunteer(
                        workshop, reg.volunteer
                    )
                    reg.certificate = certificate_file
                    reg.is_certificate = True
                    reg.save()
                except Exception as e:
                    print(f"Failed to generate certificate for {reg.volunteer}: {e}")

            volunteer = reg.volunteer
            volunteer.attended_workshops += 1
            volunteer.save()

            # # Update VolunteerYearlyHour for Workshop
            # yearly_record, created = VolunteerYearlyHour.objects.get_or_create(
            #     volunteer=volunteer,
            #     year=current_datetime,
            # )
            # yearly_record.hours_worked += (
            #     workshop.volunteering_time.total_seconds() / 3600.0
            # )
            # yearly_record.save()

        # Increment total_offered_services for Workshop Organizer
        if workshop.organizer:
            organizer = workshop.organizer
            organizer.total_offered_services += 1
            organizer.save()

        # In case if above code is not working properly
        # if workshop.organizer:
        #     get_organizer = Volunteer.objects.get(user=workshop.organizer.id)
        #     get_organizer.total_offered_services += 1
        #     get_organizer.save()

        # Send post-event notification for Workshop
        send_post_event_notification(volunteer, workshop.title)


def send_post_event_notification(volunteer, event_title):
    """
    Send a notification to the volunteer after event completion.
    """
    notification_title = f"Event Completed: {event_title}"
    notification_message = (
        f"Thank you for your participation in the {event_title}. Your efforts are appreciated!"
    )

    # Create a notification for the volunteer
    notification = Notification.objects.create(
        title=notification_title,
        message=notification_message,
    )

    # Add the volunteer to the notification
    notification.users.add(volunteer.user)


@shared_task
def check_and_publish_opportunities():
    """
    Task that checks for opportunities with a publish_datetime equal to the current date.
    If the publish_datetime matches, set is_published to True.
    """
    current_time = now()
    opportunities = Opportunity.objects.filter(  # noqa
        publish_datetime__date=current_time.date(),  # Check if the publish_datetime is today
        is_published=False,  # Only check opportunities that are not yet published
    ).update(is_published=True)

    workshops = Workshop.objects.filter(  # noqa
        publish_datetime__date=current_time.date(),  # Check if the publish_datetime is today
        is_published=False,  # Only check workshops that are not yet published
    ).update(is_published=True)


@shared_task
def generate_certificates_for_completed_workshops():
    # Find all workshops that are completed
    workshops_to_generate_certificates = Workshop.objects.filter(
        event_status=es.COMPLETED,  # Ensure that the event is completed
    )

    for workshop in workshops_to_generate_certificates:
        # Find all volunteer registrations for the workshop
        # where the certificate is not generated yet
        volunteer_regs = VolunteerRegistration.objects.filter(
            workshop=workshop,
            attendance=True,
            is_certificate=False,  # Only process volunteers without certificates
        )

        for reg in volunteer_regs:
            try:
                # Attempt to generate certificate
                certificate_file = generate_certificate_for_volunteer(workshop, reg.volunteer)
                reg.certificate = certificate_file
                reg.is_certificate = True  # Mark as certificate generated
                reg.save()

                # Log success
                print(
                    f"Certificate generated successfully for {reg.volunteer} "
                    f"in workshop {workshop.title}"
                )

            except Exception as e:
                # In case of failure, log the error
                print(
                    f"Failed to generate certificate for {reg.volunteer} "
                    f"in workshop {workshop.title}: {e}"
                )


def generate_certificate_for_volunteer(workshop, volunteer):
    """
    Generate a certificate for the volunteer after event completion.
    """
    # Generate certificate logic here
    # You can use a library like reportlab to create a PDF certificate
    # and save it to the VolunteerRegistration model's certificate field
    # Return the path to the generated certificate file
    pass
