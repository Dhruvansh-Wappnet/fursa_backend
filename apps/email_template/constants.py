# constants.py
from __future__ import annotations

LANGUAGE_CHOICES = [
    ("en", "English"),
    ("ar", "Arabic"),
]

TEMPLATE_CHOICES = [
    # contect-us related templates
    ("contact_us_notification", "Contact Us Notification"),
    # Authentication related templates
    ("account_activation_email", "Account Activation Email"),
    ("forgot_password", "Forgot Password"),
    # community related templates
    ("forbidden_words_user_email", "Forbidden Words User Email"),
    ("forbidden_words_admin_email", "Forbidden Words Admin Email"),
    ("forbidden_words_reply_user_email", "Forbidden Words Reply User Email"),
    ("forbidden_words_reply_admin_email", "Forbidden Words Reply Admin Email"),
    ("contact_post_creator_email", "Contact Post Creator Email"),
    # sponser related templates
    ("new_sponsor_admin_notification", "New Sponsor Admin Notification"),
    ("sponsor_approval_email", "Sponsor Approval Email"),
    ("sponsor_rejection_email", "Sponsor Rejection Email"),
    # organization profile related templates
    ("organization_profile_approval", "Organization Profile Approval"),
    ("organization_profile_rejection", "Organization Profile Rejection"),
    # opportunity related templates
    ("volunteer_opportunity_approval_email", "Volunteer Opportunity Approval Email"),
    ("learn_share_opportunity_approval_email", "Learn & Share Opportunity Approval Email"),
    ("opportunity_rejection_email", "Opportunity Rejection Email"),
    ("opportunity_update_notification", "Opportunity Update Notification"),
    ("learn_serve_update_notification", "Learn & Share Update Notification"),
    ("role_update_notification", "Role Update Notification"),
    # opportunity registration related templates
    (
        "volunteer_registration_creator_notification",
        "Volunteer Registration Creator Notification",
    ),
    ("volunteer_registration_confirmation", "Volunteer Registration Confirmation"),
    (
        "volunteer_unregistration_creator_notification",
        "Volunteer Unregistration Creator Notification",
    ),
    ("volunteer_bulk_registration_notification", "Volunteer Bulk Registration Notification"),
    (
        "volunteer_bulk_unregistration_notification",
        "Volunteer Bulk Unregistration Notification",
    ),
    ("learn_serve_unregistration_notification", "Learn & Share Unregistration Notification"),
    (
        "learn_serve_registration_creator_notification",
        "Learn & Share Registration Creator Notification",
    ),
    ("learn_serve_registration_confirmation", "Learn & Share Registration Confirmation"),
    # opportunity Delete related templates
    ("opportunity_deletion_request_admin", "Opportunity Deletion Request Admin"),
    ("opportunity_deletion_rejected", "Opportunity Deletion Rejected"),
    ("opportunity_deletion_approved", "Opportunity Deletion Approved"),
    ("opportunity_deleted_notification", "Opportunity Deleted Notification"),
    # event related templates
    ("event_approval_email", "Event Approval Email"),
    ("event_rejection_email", "Event Rejection Email"),
    # fursa friend related templates
    ("fursa_friend_backup_notification", "Forsa Friend Backup Notification"),
    ("fursa_friend_added", "Forsa Friend Added"),
    # Event related templates
    ("event_update_notification", "Event Update Notification"),
    ("event_unregistration_notification", "Event Unregistration Notification"),
    # Event Registration related templates
    ("event_registration_creator_notification", "Event Registration Creator Notification"),
    ("event_registration_confirmation", "Event Registration Confirmation"),
    # Event Deletion related templates
    ("event_deletion_request_admin", "Event Deletion Request Admin"),
    ("event_deletion_rejected", "Event Deletion Rejected"),
    ("event_deletion_approved", "Event Deletion Approved"),
    ("event_deleted_notification", "Event Deleted Notification"),
    # ban-unban related templates
    ("user_unban_email", "User Unban Email"),
    ("user_ban_notification_low_attendance", "User Ban Notification Low Attendance"),
    ("user_ban_notification_by_admin", "User Ban Notification by Admin"),
    (
        "admin_user_ban_notification_low_attendance",
        "Admin User Ban Notification Low Attendance",
    ),
    # Scan Permission Related Templates
    ("scan_permission_granted", "Scan Permission Granted"),
    ("scan_permission_revoked", "Scan Permission Revoked"),
    # Opportunity Reminder Email Templates
    ("volunteer_three_day_reminder", "3-Day Reminder for Volunteer Opportunity"),
    ("volunteer_day_of_notification", "Day-Of Notification for Volunteer Opportunity"),
    ("volunteer_completion_notification", "Completion Notification for Volunteer Opportunity"),
    ("learnserve_three_day_reminder", "3-Day Reminder for Learn & Share Opportunity"),
    ("learnserve_day_of_notification", "Day-Of Notification for Learn & Share Opportunity"),
    (
        "learnserve_completion_notification",
        "Completion Notification for Learn & Share Opportunity",
    ),
    ("event_three_day_reminder", "3-Day Reminder for Event"),
    ("event_day_of_notification", "Day-Of Notification for Event"),
    ("event_completion_notification", "Completion Notification for Event"),
    ("learnserve_unregister_notification", "Learn & Share Unregister Notification"),
    # Admin Notification Templates
    ("admin_notification_new_entity", "Admin Notification New Entity"),
    ("admin_notification_new_opportunity", "Admin Notification New Opportunity"),
    ("admin_notification_new_event", "Admin Notification New Event"),
    # Add more as needed
]
