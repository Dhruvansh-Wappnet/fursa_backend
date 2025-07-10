from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.email_template.models import EmailTemplate

# # Initialize Django settings
# os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fursa_backend.settings')
# django.setup()


class Command(BaseCommand):
    help = "Create or update email templates"

    def handle(self, *args, **kwargs):
        templates = [
            # Contact Us Templates
            {
                "name": "contact_us_notification",
                "subject": "Contact Us Notification",
                "content": """
                    <p>Dear Admin,</p>
                    <p>You have received a new contact us request.</p>
                    <p><strong>Name:</strong> {{ name_en }}</p>
                    <p><strong>Email:</strong> {{ email }}</p>
                    <p><strong>Message:</strong> {{ message_en }}</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Authentication Templates
            {
                "name": "account_activation_email",
                "subject": "Activate Your Account",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>Thank you for registering with Forsa.</p>
                    <p> Use the below OTP code to complete your verification process:</p>
                    <p>{{ otp_code }}</p>
                    <p>This {{method|lower}} is valid for {{ expiry_time }} minutes.</p>
                    <p>If you did not register, please ignore this email.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "forgot_password",
                "subject": "Reset Your Password",
                "content": """
                    <p>Hi {{ user.first_name }},</p>
                    <p>You requested to reset your password.</p>
                    <p>Use the below OTP code to reset your password:</p
                    <p>{{ otp_code }}</p>
                    <p>This {{method|lower}} is valid for {{ expiry_time }} minutes.</p>
                    <p>If you didn't request a password reset, please ignore this email.</p>
                """,
            },
            # Community Templates
            {
                "name": "forbidden_words_user_email",
                "subject": "Forbidden Words Detected in Your Post",
                "content": """
                    <p>Hello {{ user.first_name }},</p>
                    <p>The following forbidden words were detected in your post "<strong>{{ post_title }}</strong>":</p>
                    <ul>
                        {% for word in detected_words %}
                        <li>{{ word }}</li>
                        {% endfor %}
                    </ul>
                    <p>As a result, your post will not be displayed on the platform.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "forbidden_words_reply_user_email",
                "subject": "Forbidden Words Detected in Your Reply",
                "content": """
                    <p style="text-align: center; font-size: 18px; font-weight: bold; color: #333;">Hello {{ user.first_name|default:"User" }},</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">The following forbidden words were detected in your reply:</p>
                    <div style="display: flex; justify-content: center; align-items: center; flex-direction: column; margin: 20px 0;">
                        <ul style="list-style: none; padding: 0; margin: 0; text-align: center; width: 100%; max-width: 400px;">
                            {% for word in detected_words %}
                            <li style="padding: 5px; border-bottom: 0px solid #ddd; font-size: 16px; color: #333;">{{ word }}</li>
                            {% endfor %}
                        </ul>
                    </div>
                    <p style="text-align: center; font-size: 16px; color: #555;">As a result, your reply will not be displayed on the platform.</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">If you have any questions, please contact support.</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">Best regards,<br><strong>The Volunteer Team</strong></p>
                """,
            },
            {
                "name": "forbidden_words_reply_admin_email",
                "subject": "Forbidden Words Detected in a Reply",
                "content": """
                    <p style="text-align: center; font-size: 18px; font-weight: bold; color: #333;">Hello Admin,</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">The following forbidden words were detected in a reply created by {{ user.get_full_name }} ({{ user.email }}):</p>
                    <div style="display: flex; justify-content: center; align-items: center; flex-direction: column; margin: 20px 0;">
                        <ul style="list-style: none; padding: 0; margin: 0; text-align: center; width: 100%; max-width: 400px;">
                            {% for word in detected_words %}
                            <li style="padding: 5px; border-bottom: 0px solid #ddd; font-size: 16px; color: #333;">{{ word }}</li>
                            {% endfor %}
                        </ul>
                    </div>
                    <p style="text-align: center; font-size: 16px; color: #555;">As a result, the reply will not be displayed on the platform.</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">Best regards,<br><strong>The Volunteer Team</strong></p>
                """,
            },
            {
                "name": "forbidden_words_admin_email",
                "subject": "Forbidden Words Detected in a Post",
                "content": """
                    <p>Hello Admin,</p>
                    <p>The following forbidden words were detected in a post titled "<strong>{{ post_title }}</strong>" created by {{ user.get_full_name }}:</p>
                    <ul>
                        {% for word in detected_words %}
                        <li>{{ word }}</li>
                        {% endfor %}
                    </ul>
                    <p>As a result, the post will not be displayed on the platform.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # contact_post_creator_email: Contact Post Creator Email
            {
                "name": "contact_post_creator_email",
                "subject": "Message Regarding Your Post",
                "content": """
                    <p>Dear {{ post.user.first_name }},</p>
                    <p>You have received a message regarding your post "<b>{{ post.title_en }}</b>" from {{ sender.get_full_name }}.</p>
                    <p>Message:</p>
                    <p><i>{{ message }}</i></p>
                    <p>You can reply to this email to contact the sender directly.</p>
                """,
            },
            # Sponsor Templates
            {
                "name": "sponsor_approval_email",
                "subject": "Sponsorship Application Approved",
                "content": """
                    <p>Dear {{ sponsor.person_name }},</p>
                    <p>We are delighted to inform you that your sponsorship application has been approved.</p>
                    <p>Thank you for your support and contribution to our platform. We look forward to working with you.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "sponsor_rejection_email",
                "subject": "Sponsorship Application Rejected",
                "content": """
                    <p>Dear {{ sponsor.person_name }},</p>
                    <p>We regret to inform you that your sponsorship application has been rejected.</p>
                    <p><b>Reason:</b> {{ rejection_reason }}</p>
                    <p>If you have any questions, please feel free to contact us.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # new_sponsor_admin_notification: New Sponsor Admin Notification
            {
                "name": "new_sponsor_admin_notification",
                "subject": "New Sponsor Added",
                "content": """
                    <p>Dear Admin,</p>
                    <p>A new sponsor has been added to the Fursa platform.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <h3 style="margin-top: 0;">Sponsor Details:</h3>
                        <p><strong>Organization Name:</strong> {{ sponsor.name_en }}</p>
                        {% if sponsor.email %}
                        <p><strong>Email:</strong> {{ sponsor.email }}</p>
                        {% endif %}
                        {% if sponsor.phone_number %}
                        <p><strong>Phone:</strong> {{ sponsor.phone_number }}</p>
                        {% endif %}
                        {% if sponsor.sponsor_type_name %}
                        <p><strong>Sponsor Type:</strong> {{ sponsor.sponsor_type_name }}</p>
                        {% endif %}
                    </div>
                    <p>Please review the new sponsor information in the admin panel.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Organization Profile Templates
            {
                "name": "organization_profile_approval",
                "subject": "Organization Profile Approved",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We are delighted to inform you that your organization profile "<b>{{ organization_name }}</b>" has been successfully approved.</p>
                    <p>Thank you for your efforts and contribution to our platform. We look forward to your continued engagement.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "organization_profile_rejection",
                "subject": "Organization Profile Rejected",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We regret to inform you that your organization profile "<b>{{ organization_name }}</b>" has been rejected.</p>
                    <p><b>Reason:</b> {{ rejection_reason }}</p>
                    <p>If you have any questions, please feel free to contact us.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Opportunity Templates
            {
                "name": "opportunity_approval_email",
                "subject": "Opportunity Approved",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We are pleased to inform you that your opportunity "<b>{{ opportunity_title }}</b>" has been approved.</p>
                    <p>Thank you for your contribution!</p>
                """,
            },
            {
                "name": "opportunity_rejection_email",
                "subject": "Opportunity Rejected",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We regret to inform you that your opportunity "<b>{{ opportunity_title }}</b>" has been rejected.</p>
                    <p><b>Reason:</b> {{ rejection_reason }}</p>
                    <p>If you have any questions, please feel free to contact us.</p>
                """,
            },
            # opportunity_update_notification: Opportunity Update Notification
            {
                "name": "opportunity_update_notification",
                "subject": "Opportunity Updated",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your registered opportunity "<b>{{ opportunity.title_en }}</b>" has been updated.</p>
                    <p>Please log in to your account to view the complete details.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # learn_serve_update_notification: Learn & Serve Update Notification
            {
                "name": "learn_serve_update_notification",
                "subject": "Learn & Serve Opportunity Updated",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your registered Learn & Serve opportunity "<b>{{ opportunity.title_en }}</b>" has been updated.</p>
                    <p>Please log in to your account to view the complete details.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Event Templates
            {
                "name": "event_approval_email",
                "subject": "Event Approved",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We are pleased to inform you that your event "<b>{{ event_title }}</b>" has been approved.</p>
                    <p>Thank you for your contribution!</p>
                """,
            },
            {
                "name": "event_rejection_email",
                "subject": "Event Rejected",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We regret to inform you that your event "<b>{{ event_title }}</b>" has been rejected.</p>
                    <p>Reason: <b>{{ rejection_reason }}</b></p>
                    <p>If you have any questions, please feel free to contact us.</p>
                """,
            },
            # Opportunity Registration Related Templates
            # volunteer_registration_creator_notification: Volunteer Registration Creator Notification
            {
                "name": "volunteer_registration_creator_notification",
                "subject": "New Volunteer Registration",
                "content": """
                    <p>Hello {{ opportunity.created_by.first_name }},</p>
                    <p>A new volunteer has registered for your opportunity: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>Volunteer details:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>Name: {{ volunteer.get_full_name }}</li>
                            <li>Email: {{ volunteer.email }}</li>
                            <li>Registration time: {{ registration_time }}</li>
                        </ul>
                    </div>
                    <p>You can view all registrations for this opportunity in your dashboard.</p>
                    <p>Thank you for creating opportunities with Fursa!</p>
                """,
            },
            # volunteer_registration_confirmation: Volunteer Registration Confirmation
            {
                "name": "volunteer_registration_confirmation",
                "subject": "Volunteer Registration Confirmation",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Thank you for registering for the volunteer opportunity: <strong>{{ opportunity.title_en }}</strong>.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <h3 style="margin-top: 0;">Opportunity Details:</h3>
                        <p><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }}
                            {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %}
                            to {{ opportunity.end_date|date:"F j, Y" }}
                            {% endif %}
                        </p>
                        {% if opportunity.start_time and opportunity.end_time %}
                        <p><strong>Time:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p>
                        {% endif %}
                        {% if opportunity.location_en %}
                        <p><strong>Location:</strong> {{ opportunity.location_en }}</p>
                        {% endif %}
                    </div>
                    {% if link %}
                    <p>You can join via WhatsApp using the link below:</p>
                    <p><a href="{{ link }}">{{ link }}</a></p>
                    {% endif %}
                    <p>We are excited to have you on board. Please feel free to reach out if you have any questions.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # volunteer_unregistration_creator_notification: Volunteer Unregistration Creator Notification
            {
                "name": "volunteer_unregistration_creator_notification",
                "subject": "Volunteer Unregistered",
                "content": """
                    <p>Dear {{ opportunity.created_by.get_full_name }},</p>
                    <p>A volunteer has unregistered from your opportunity: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Volunteer Name:</strong> {{ user.get_full_name }}</p>
                        <p><strong>Email:</strong> {{ user.email }}</p>
                        <p style="margin-bottom: 0;"><strong>Unregistered on:</strong> {{ unregistered_at }}</p>
                    </div>
                    <p>You can review this and other registrations in your dashboard.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # volunteer_bulk_registration_notification: Volunteer Bulk Registration Notification
            {
                "name": "volunteer_bulk_registration_notification",
                "subject": "Bulk Volunteer Registration",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>You have been registered for the following volunteer opportunity by the opportunity owner:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Opportunity:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>Organizer:</strong> {{ opportunity.created_by.get_full_name }}</p>
                        <p><strong>Registered on:</strong> {{ registered_at }}</p>
                        {% if opportunity.link %}
                        <p><strong>Event Link:</strong> <a href="{{ opportunity.link }}">{{ opportunity.link }}</a></p>
                        {% endif %}
                    </div>
                    <p>You can find more details about this opportunity in your dashboard. If you have any questions, please contact the opportunity organizer.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # volunteer_bulk_unregistration_notification: Volunteer Bulk Unregistration Notification
            {
                "name": "volunteer_bulk_unregistration_notification",
                "subject": "Bulk Volunteer Unregistration",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>You have been unregistered from the following volunteer opportunity by the opportunity owner:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Opportunity:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>Organizer:</strong> {{ opportunity.created_by.get_full_name }}</p>
                        <p style="margin-bottom: 0;"><strong>Unregistered on:</strong> {{ unregistered_at }}</p>
                    </div>
                    <p>If you have any questions, please contact the opportunity organizer.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # learn_serve_unregistration_notification: Learn & Serve Unregistration Notification
            {
                "name": "learn_serve_unregistration_notification",
                "subject": "Learn & Serve Unregistration",
                "content": """
                    <p>Dear {{ opportunity.created_by.get_full_name }},</p>
                    <p>A participant has unregistered from your Learn & Serve opportunity: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Participant Name:</strong> {{ user.get_full_name }}</p>
                        <p><strong>Email:</strong> {{ user.email }}</p>
                        <p style="margin-bottom: 0;"><strong>Unregistered on:</strong> {{ unregistered_at }}</p>
                    </div>
                    <p>You can review this and other registrations in your dashboard.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # learn_serve_registration_creator_notification: Learn & Serve Registration Creator Notification
            {
                "name": "learn_serve_registration_creator_notification",
                "subject": "New Learn & Serve Registration",
                "content": """
                    <p>Hello {{ opportunity.created_by.first_name }},</p>
                    <p>A new attendee has registered for your Learn & Serve opportunity: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>Attendee details:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>Name: {{ attendee.get_full_name }}</li>
                            <li>Email: {{ attendee.email }}</li>
                            <li>Registration time: {{ registration_time }}</li>
                        </ul>
                    </div>
                    <p>You can view all registrations for this opportunity in your dashboard.</p>
                    <p>Thank you for creating opportunities with Fursa!</p>
                """,
            },
            # learn_serve_registration_confirmation: Learn & Serve Registration Confirmation
            {
                "name": "learn_serve_registration_confirmation",
                "subject": "Learn & Serve Registration Confirmation",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Thank you for registering for the Learn & Serve opportunity: <strong>{{ opportunity.title_en }}</strong>.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <h3 style="margin-top: 0;">Opportunity Details:</h3>
                        <p><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }}
                            {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %}
                            to {{ opportunity.end_date|date:"F j, Y" }}
                            {% endif %}
                        </p>
                        {% if opportunity.start_time and opportunity.end_time %}
                        <p><strong>Time:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p>
                        {% endif %}
                        {% if opportunity.location_en %}
                        <p><strong>Location:</strong> {{ opportunity.location_en }}</p>
                        {% endif %}
                    </div>
                    {% if link %}
                    <p>You can join the meeting using the link below:</p>
                    <p><a href="{{ link }}">{{ link }}</a></p>
                    {% endif %}
                    <p>We are excited to have you join us. Please feel free to reach out if you have any questions.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Opportunity Deletion Related Templates
            # opportunity_deletion_request_admin: Opportunity Deletion Request Admin
            {
                "name": "opportunity_deletion_request_admin",
                "subject": "Opportunity Deletion Request",
                "content": """
                    <p>Dear Admin,</p>
                    <p>A user has requested to delete an opportunity: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>Created By:</strong> {{ opportunity.created_by.get_full_name }}</p>
                        <p><strong>Creator Email:</strong> {{ opportunity.created_by.email }}</p>
                        <p><strong>Due Date:</strong> {{ opportunity.due_date }}</p>
                        <p><strong>Request Date:</strong> {{ request_date }}</p>
                        <p style="margin-bottom: 0;"><strong>Request Reason:</strong> {{ reason|default:"No reason provided" }}</p>
                    </div>
                    <p>Please review this deletion request in the admin dashboard. The opportunity can only be deleted up to one week before the due date.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # opportunity_deletion_rejected: Opportunity Deletion Rejected
            {
                "name": "opportunity_deletion_rejected",
                "subject": "Opportunity Deletion Rejected",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your request to delete the opportunity <strong>{{ opportunity.title_en }}</strong> has been rejected.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>Request Date:</strong> {{ request_date }}</p>
                        <p><strong>Rejection Date:</strong> {{ rejection_date }}</p>
                        {% if rejection_reason %}
                        <p style="margin-bottom: 0;"><strong>Reason for Rejection:</strong> {{ rejection_reason }}</p>
                        {% endif %}
                    </div>
                    <p>If you have any questions or need further clarification, please contact our support team.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # opportunity_deletion_approved: Opportunity Deletion Approved
            {
                "name": "opportunity_deletion_approved",
                "subject": "Opportunity Deletion Approved",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your request to delete the opportunity <strong>{{ opportunity.title_en }}</strong> has been approved and the opportunity has been successfully removed.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>Request Date:</strong> {{ request_date }}</p>
                        <p style="margin-bottom: 0;"><strong>Approval Date:</strong> {{ approval_date }}</p>
                    </div>
                    <p>Thank you for using our platform.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # opportunity_deleted_notification: Opportunity Deleted Notification
            {
                "name": "opportunity_deleted_notification",
                "subject": "Opportunity Deleted",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>We regret to inform you that an opportunity you registered for has been deleted by the organizer.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Opportunity:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>Organizer:</strong> {{ opportunity.created_by.get_full_name }}</p>
                        <p><strong>Deleted on:</strong> {{ deletion_date }}</p>
                    </div>
                    <p>If you have any questions, please contact the opportunity organizer directly.</p>
                    <p>We apologize for any inconvenience this may cause. Please check our platform for other available opportunities that match your interests.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Fursa Friend Related Templates
            # fursa_friend_backup_notification: Fursa Friend Backup Notification
            {
                "name": "fursa_friend_backup_notification",
                "subject": "Fursa Friend Backup Needed",
                "content": """
                    <p>Dear {{ friend.user.get_full_name }},</p>
                    <p><strong>URGENT:</strong> Volunteer opportunity '<strong>{{ opportunity.title_en }}</strong>' needs additional volunteers.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px; background-color: #fff9f9;">
                        <h3 style="margin-top: 0; color: #e53e3e;">Backup Support Needed</h3>
                        <p>As a valued Fursa Friend, your help is urgently needed to support this volunteer opportunity regardless of skills or interests.</p>
                        <p><strong>Volunteers needed:</strong> {{ volunteers_needed }} more</p>
                        <h4 style="margin-top: 15px;">Opportunity Details:</h4>
                        <p><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }}
                            {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %}
                            to {{ opportunity.end_date|date:"F j, Y" }}
                            {% endif %}
                        </p>
                        {% if opportunity.start_time and opportunity.end_time %}
                        <p><strong>Time:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p>
                        {% endif %}
                        {% if opportunity.location_en %}
                        <p><strong>Location:</strong> {{ opportunity.location_en }}</p>
                        {% endif %}
                    </div>
                    <p>Please log in to the Fursa platform to register for this opportunity as soon as possible.</p>
                    <p>Thank you for your dedication as a Fursa Friend!</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # fursa_friend_added: Fursa Friend Added
            {
                "name": "fursa_friend_added",
                "subject": "Welcome to Fursa Friends",
                "content": """
                    <p>Dear {% if user.get_full_name %}{{ user.get_full_name }}{% else %}{{ user.email }}{% endif %},</p>
                    <p>Congratulations! You have been added to the <strong>Fursa Friends</strong> by {% with admin_name=added_by.get_full_name %}{% if admin_name %}{{ admin_name }}{% else %}{{ added_by.email }}{% endif %}{% endwith %}.</p>
                    <p>We're excited to have you as part of our community. We look forward to your participation and contributions!</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Event Related Templates
            # event_update_notification: Event Update Notification
            {
                "name": "event_update_notification",
                "subject": "Event Updated",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your registered event <span style="font-weight: bold;">{{ event.title_en }}</span> has been updated.</p>
                    <p>Please log in to your account to view the complete details.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # event_unregistration_notification: Event Unregistration Notification
            {
                "name": "event_unregistration_notification",
                "subject": "Event Unregistration",
                "content": """
                    <p>Dear Event Creator,</p>
                    <p>A participant has unregistered from your event: <strong>{{ event_title }}</strong></p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Participant Name:</strong> {{ user_name }}</p>
                        <p><strong>Email:</strong> {{ user_email }}</p>
                        <p style="margin-bottom: 0;"><strong>Unregistered on:</strong> {{ unregistration_time }}</p>
                    </div>
                    <p>You can review this and other registrations in your dashboard.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Event Registration Related Templates
            # event_registration_creator_notification: Event Registration Creator Notification
            {
                "name": "event_registration_creator_notification",
                "subject": "New Event Registration",
                "content": """
                    <p>Hello {{ event.created_by.first_name }},</p>
                    <p>A new participant has registered for your event: <strong>{{ event.title_en }}</strong></p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>Participant details:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>Name: {{ user.get_full_name }}</li>
                            <li>Email: {{ user.email }}</li>
                            <li>Registration time: {{ registration_time }}</li>
                        </ul>
                    </div>
                    <p>You can view all registrations for this event in your dashboard.</p>
                    <p>Thank you for creating events with Fursa!</p>
                """,
            },
            # event_registration_confirmation: Event Registration Confirmation
            {
                "name": "event_registration_confirmation",
                "subject": "Event Registration Confirmation",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Thank you for registering for the event: <strong>{{ event.title_en }}</strong>.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <h3 style="margin-top: 0;">Event Details:</h3>
                        <p><strong>Date:</strong> {{ event.start_date|date:"F j, Y" }}
                            {% if event.end_date and event.end_date != event.start_date %}
                            to {{ event.end_date|date:"F j, Y" }}
                            {% endif %}
                        </p>
                        {% if event.start_time and event.end_time %}
                        <p><strong>Time:</strong> {{ event.start_time|time:"g:i A" }} - {{ event.end_time|time:"g:i A" }}</p>
                        {% endif %}
                        {% if event.location_en %}
                        <p><strong>Location:</strong> {{ event.location_en }}</p>
                        {% endif %}
                    </div>
                    <p>We look forward to your participation!</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Event Deletion Related Templates
            # event_deletion_request_admin: Event Deletion Request Admin
            {
                "name": "event_deletion_request_admin",
                "subject": "Event Deletion Request",
                "content": """
                    <p>Dear Admin,</p>
                    <p>A deletion request has been submitted for the event: <strong>{{ event.title_en }}</strong>.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Event Title:</strong> {{ event.title_en }}</p>
                        <p><strong>Created By:</strong> {{ event.created_by.user.get_full_name }}</p>
                        <p><strong>Creator Email:</strong> {{ event.created_by.user.email }}</p>
                        <p><strong>Start Date:</strong> {{ event.start_date }}</p>
                        <p><strong>End Date:</strong> {{ event.end_date }}</p>
                        <p><strong>Due Date:</strong> {{ event.due_date }}</p>
                        <p><strong>Request Date:</strong> {{ request_date }}</p>
                        <p style="margin-bottom: 0;"><strong>Request Reason:</strong> {{ reason|default:"No reason provided" }}</p>
                    </div>
                    <p>Please review this deletion request in the admin dashboard. The event can only be deleted up to one week before the due date.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # event_deletion_rejected: Event Deletion Rejected
            {
                "name": "event_deletion_rejected",
                "subject": "Event Deletion Rejected",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your request to delete the following event has been rejected:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Event:</strong> {{ event.title_en }}</p>
                        <p><strong>Request Date:</strong> {{ request_date }}</p>
                        <p><strong>Rejected on:</strong> {{ rejection_date }}</p>
                        <p><strong>Reason for Rejection:</strong> {{ rejection_reason }}</p>
                    </div>
                    <p>Your event remains active on our platform. If you have any questions about this decision or need further assistance, please contact our support team.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # event_deletion_approved: Event Deletion Approved
            {
                "name": "event_deletion_approved",
                "subject": "Event Deletion Approved",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your request to delete the following event has been approved:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Event:</strong> {{ event.title_en }}</p>
                        <p><strong>Request Date:</strong> {{ request_date }}</p>
                        <p><strong>Approved on:</strong> {{ approval_date }}</p>
                    </div>
                    <p>The event has been removed from our platform and is no longer visible to users. All registered participants have been notified about this change.</p>
                    <p>Thank you for using our platform. If you have any questions, please contact our support team.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # event_deleted_notification: Event Deleted Notification
            {
                "name": "event_deleted_notification",
                "subject": "Event Deleted",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>We regret to inform you that an event you registered for has been deleted by the organizer.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>Event:</strong> {{ event.title_en }}</p>
                        <p><strong>Organizer:</strong> {{ event.created_by.user.get_full_name }}</p>
                        <p><strong>Deleted on:</strong> {{ deletion_date }}</p>
                    </div>
                    <p>If you have any questions, please contact the event organizer directly.</p>
                    <p>We apologize for any inconvenience this may cause. Please check our platform for other available events that match your interests.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            # Ban-Unban Related Templates
            # user_unban_email: User Unban Email
            {
                "name": "user_unban_email",
                "subject": "Your Account Has Been Unbanned",
                "content": """
                    <p>Hello {{ user.first_name|default:"User" }},</p>
                    <p>Your account has been unbanned. You can now access the platform again.</p>
                    <p>We look forward to your continued participation.</p>
                    <p>Best regards,<br>The Volunteer Team</p>
                """,
            },
            # user_ban_notification_low_attendance: User Ban Notification Low Attendance
            {
                "name": "user_ban_notification_low_attendance",
                "subject": "Account Temporarily Banned Due to Low Attendance",
                "content": """
                    <p>Hello {{ user.first_name|default:"User" }},</p>
                    <p>Your account has been temporarily banned due to non-attendance at <strong>{{ non_attended_count }}</strong> volunteer opportunities.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>Ban Details:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>Email: {{ user.email }}</li>
                            <li>Missed Opportunities: {{ non_attended_count }}</li>
                            <li>Status: Temporarily Banned</li>
                            <li>Duration: Your account will be automatically unbanned after 1 month</li>
                        </ul>
                    </div>
                    <p>We value your participation and look forward to your return after the ban period.</p>
                    <p>Best regards,<br>The Volunteer Team</p>
                """,
            },
            # user_ban_notification_by_admin: User Ban Notification by Admin
            {
                "name": "user_ban_notification_by_admin",
                "subject": "Your Account Has Been Banned",
                "content": """
                    <p>Hello {{ user.first_name|default:"User" }},</p>
                    <p>Your account has been banned for the following reason:</p>
                    <p><strong>{{ reason }}</strong></p>
                    <p>If you have any questions, please contact support.</p>
                    <p>Best regards,<br>The Volunteer Team</p>
                """,
            },
            # admin_user_ban_notification_low_attendance: Admin User Ban Notification Low Attendance
            {
                "name": "admin_user_ban_notification_low_attendance",
                "subject": "User Temporarily Banned Due to Low Attendance",
                "content": """
                    <p>Hello Admin,</p>
                    <p>A user has been temporarily banned from the platform for non-attendance.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>Banned User Details:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>Name: {{ banned_user_full_name }}</li>
                            <li>Email: {{ banned_user.email }}</li>
                            <li>Missed Opportunities: {{ non_attended_count }}</li>
                            <li>Status: Temporarily Banned</li>
                            <li>Duration: The ban will automatically lift after 1 month</li>
                        </ul>
                    </div>
                    <p>Please review the user's account in the admin dashboard for any further action if necessary.</p>
                    <p>Best regards,<br>The Volunteer System</p>
                """,
            },
            # role update notification template
            {
                "name": "role_update_notification",
                "subject": "Update on Your Opportunity Role",
                "content": """
                    <p>Dear {{ user.get_full_name }},,</p>

                    <p>The role you are registered for in the opportunity
                    <strong>{{ opportunity.title_en }}</strong> has been updated.</p>

                    <p>Please log in to your account to view the updated details.</p>

                    <p>Thank you for your continued contribution and commitment!</p>

                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "scan_permission_granted",
                "subject": "Scan Permission Granted",
                "content": """
                    <p>Dear {{ user_name }},</p>

                    <p>Your scan permission for {{ entity_type }}
                    <strong>{{ entity_title }}</strong> has been granted.</p>

                    <p>You can now scan participants for this {{ entity_type }} using your account.</p>

                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "scan_permission_revoked",
                "subject": "Scan Permission Revoked",
                "content": """
                    <p>Dear {{ user_name }},</p>

                    <p>Your scan permission for {{ entity_type }}
                    <strong>{{ entity_title }}</strong> has been revoked.</p>

                    <p>You no longer have access to scan participants for this {{ entity_type }}.</p>

                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
        ]

        for template in templates:
            EmailTemplate.objects.update_or_create(
                name=template["name"],
                defaults={
                    "subject": template["subject"],
                    "content": template["content"].strip(),
                },
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Template '{template['name']}' created/updated successfully."
                )
            )
