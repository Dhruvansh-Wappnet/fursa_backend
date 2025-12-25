from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.email_template.models import EmailTemplate

# # Initialize Django settings
# os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fursa_backend.settings')
# django.setup()


class Command(BaseCommand):
    help = "Create or update email templates with data from database"

    def handle(self, *args, **kwargs):
        templates = [
            {
                "name": "account_activation_email",
                "language": "ar",
                "subject": "تفعيل حسابك",
                "content": """<p>{{ user.first_name }}</p><p>شكراً لك على التسجيل في فرصة</p><p>استخدم رمز التحقق أدناه لإكمال عملية تفعيل حسابك</p><p>{{ otp_code }}</p><p>&nbsp;صالح لمدة {{method|lower}} هذا&nbsp;</p><p>دقائق {{ expiry_time }}&nbsp;</p><p>إذا لم تقم بالتسجيل، يرجى تجاهل هذا البريد الإلكتروني</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "account_activation_email",
                "language": "en",
                "subject": "Activate Your Account",
                "content": """<p>{{ user.first_name }}</p><p>Thank you for registering with Forsa.</p><p>Use the below OTP code to complete your verification process:</p><p>{{ otp_code }}</p><p>This {{method|lower}} is valid for {{ expiry_time }} minutes.</p><p>If you did not register, please ignore this email.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "admin_notification_new_entity",
                "language": "ar",
                "subject": "تم تسجيل كيان جديد",
                "content": """<p><strong>المشرف</strong></p>
                            <p>تم تسجيل كيان جديد على المنصة.</p>
                            <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p>
                            <p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "admin_notification_new_entity",
                "language": "en",
                "subject": "New Entity Registered",
                "content": """<p><strong>Admin</strong></p>
                            <p>A new entity has been registered on the platform.</p>
                            <p>Please log in to your account to view the complete details.</p>
                            <p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "admin_notification_new_event",
                "language": "ar",
                "subject": "تم تقديم مبادرة جديدة",
                "content": """<p><strong>المشرف</strong></p>
                            <p>تم تقديم فعالية جديدة للموافقة عليها.</p>
                            <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p>
                            <p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "admin_notification_new_event",
                "language": "en",
                "subject": "New Initiative Submitted",
                "content": """<p><strong>Admin</strong></p>
                            <p>A new event has been submitted for approval.</p>
                            <p>Please log in to your account to view the complete details.</p>
                            <p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "admin_notification_new_opportunity",
                "language": "ar",
                "subject": "تم تقديم مبادرة جديدة",
                "content": """<p><strong>المشرف</strong></p>
                            <p>تم تقديم فرصة جديدة للموافقة عليها.</p>
                            <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p>
                            <p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "admin_notification_new_opportunity",
                "language": "en",
                "subject": "New Initiative Submitted",
                "content": """<p><strong>Admin</strong></p>
                            <p>A new opportunity has been submitted for approval.</p>
                            <p>Please log in to your account to view the complete details.</p>
                            <p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "admin_user_ban_notification_low_attendance",
                "language": "ar",
                "subject": "تم حظر مستخدم بسبب انخفاض الحضور",
                "content": """<p><strong>المشرف</strong></p>
                            <p>تم حظر مستخدم بسبب انخفاض الحضور.</p>
                            <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p>
                            <p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "admin_user_ban_notification_low_attendance",
                "language": "en",
                "subject": "User Banned Due to Low Attendance",
                "content": """<p><strong>Admin</strong></p>
                            <p>A user has been banned due to low attendance.</p>
                            <p>Please log in to your account to view the complete details.</p>
                            <p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "contact_us_notification",
                "language": "ar",
                "subject": "إشعار اتصل بنا",
                "content": """<p>عزيزي المشرف</p><p>لقد تلقيت طلب اتصال جديد منا.</p><p><strong>الاسم</strong></p><p>{{ name_en }}</p><p><strong>البريد الإلكتروني</strong></p><p>{{ email }}</p><p><strong>الرسالة</strong></p><p>{{ message_en }}</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "contact_us_notification",
                "language": "en",
                "subject": "Admin : Contact Us Notification",
                "content": """<p>Dear Admin</p><p>You have received a new contact us request.</p><p><strong>Name:</strong> {{ name_en }}</p><p><strong>Email:</strong> {{ email }}</p><p><strong>Message:</strong> {{ message_en }}</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "contact_post_creator_email",
                "language": "ar",
                "subject": "رسالة بخصوص مشاركتك",
                "content": """<p><strong>{{ post.user.first_name }}</strong></p><p>لقد تلقيت رسالة بخصوص مشاركتك</p><p>&nbsp;"<strong>{{ post.title_en }}</strong>"</p><p>&nbsp;من</p><p>&nbsp;{{ sender.get_full_name }}</p><p><strong>الرسالة</strong></p><p><i>{{ message }}</i></p><p>يمكنك الرد على هذا البريد الإلكتروني للاتصال بالمرسل مباشر</p>""",
            },
            {
                "name": "contact_post_creator_email",
                "language": "en",
                "subject": "Message Regarding Your Post",
                "content": """<p><strong>{{ post.user.first_name }}</strong></p><p>You have received a message regarding your post "<strong>{{ post.title_en }}</strong>" from {{ sender.get_full_name }}.</p><p>Message:</p><p><i>{{ message }}</i></p><p>You can reply to this email to contact the sender directly.</p>""",
            },
            {
                "name": "event_approval_email",
                "language": "ar",
                "subject": "تمت الموافقة على الفعالية",
                "content": """<p>{{ user.first_name }}</p><p>يسعدنا إعلامك بأنه تمت الموافقة على فعاليتك</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>شكراً لك</p>""",
            },
            {
                "name": "event_approval_email",
                "language": "en",
                "subject": "Event Approved",
                "content": """<p>{{ user.first_name }}</p><p>We are pleased to inform you that your event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"&nbsp;</p><p>has been approved.</p><p>Thank you for your contribution!</p>""",
            },
            {
                "name": "event_completion_notification",
                "language": "ar",
                "subject": "إشعار إتمام الفعالية",
                "content": """<p><strong>{{ user_name }}</strong></p><p>هذا إشعار إتمام فعاليتك</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p><p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "event_completion_notification",
                "language": "en",
                "subject": "Completion Notification for Event",
                "content": """<p><strong>{{ user_name }}</strong></p><p>This is a completion notification for your event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "event_day_of_notification",
                "language": "ar",
                "subject": "إشعار يوم الفعالية",
                "content": """<p><strong>{{ user_name }}</strong></p><p>هذا إشعار يوم الفعالية</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p><p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "event_day_of_notification",
                "language": "en",
                "subject": "Day-Of Notification for Event",
                "content": """<p><strong>{{ user_name }}</strong></p><p>This is a day-of notification for your event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "event_deletion_approved",
                "language": "ar",
                "subject": "تمت الموافقة على طلب حذف الفعالية",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>تمت الموافقة على طلبك لحذف الفعالية</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p><p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "event_deletion_approved",
                "language": "en",
                "subject": "Event Deletion Approved",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>Your request to delete the event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>has been approved.</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "event_deletion_rejected",
                "language": "ar",
                "subject": "تم رفض طلب حذف الفعالية",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>تم رفض طلبك لحذف الفعالية</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p><p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "event_deletion_rejected",
                "language": "en",
                "subject": "Event Deletion Rejected",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>Your request to delete the event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>has been rejected.</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "event_deletion_request_admin",
                "language": "ar",
                "subject": "طلب حذف الفعالية",
                "content": """<p><strong>المشرف</strong></p><p>طلب مستخدم حذف فعالية</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p><p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "event_deletion_request_admin",
                "language": "en",
                "subject": "Event Deletion Request",
                "content": """<p><strong>Admin</strong></p><p>A user has requested to delete an event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "event_deleted_notification",
                "language": "ar",
                "subject": "تم حذف الفعالية",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>تم حذف الفعالية</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p><p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "event_deleted_notification",
                "language": "en",
                "subject": "Event Deleted",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>The event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>has been deleted.</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "event_registration_confirmation",
                "language": "ar",
                "subject": "تأكيد تسجيل الفعالية",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>لقد قمت بالتسجيل بنجاح للفعالية</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p><p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "event_registration_confirmation",
                "language": "en",
                "subject": "Event Registration Confirmation",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>You have successfully registered for the event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "event_registration_creator_notification",
                "language": "ar",
                "subject": "تسجيل جديد في الفعالية",
                "content": """<p><strong>{{ event.created_by.first_name }}</strong></p><p>قام مشارك جديد بالتسجيل لفعاليتك</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p><p>شكراً لك على مساهمتك</p>""",
            },
            {
                "name": "event_registration_creator_notification",
                "language": "en",
                "subject": "New Event Registration",
                "content": """<p><strong>{{ event.created_by.first_name }}</strong></p><p>A new participant has registered for your event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "event_rejection_email",
                "language": "ar",
                "subject": "تم رفض الفعالية",
                "content": """<p>{{ user.first_name }}</p><p>نأسف لإعلامك بأنه تم رفض فعاليتك</p><p>&nbsp;"<strong>{{ event_title }}</strong>"</p><p>السبب</p><p><strong>{{ rejection_reason }}</strong></p><p>إذا كانت لديك أي أسئلة، يرجى التواصل معنا</p>""",
            },
            {
                "name": "event_rejection_email",
                "language": "en",
                "subject": "Event Rejected",
                "content": """<p>{{ user.first_name }}</p><p>We regret to inform you that your event</p><p>&nbsp;"<strong>{{ event_title }}</strong>"&nbsp;</p><p>has been rejected.</p><p>Reason: <strong>{{ rejection_reason }}</strong></p><p>If you have any questions, please feel free to contact us.</p>""",
            },
            {
                "name": "event_three_day_reminder",
                "language": "ar",
                "subject": "تذكير: الحدث بعد 3 أيام",
                "content": """<p>عزيزي {{ user_name }},</p>
                            <p>تذكير بأن الحدث <strong>{{ event_title }}</strong> مقرر في {{ start_date }} (بعد 3 أيام).</p>                                                                                             <p>نتطلع إلى مشاركتك!</p>
                            <p>مع التحية,<br>فريق فرصة</p>""",
            },
            {
                "name": "event_three_day_reminder",
                "language": "en",
                "subject": "Reminder: Upcoming Event in 3 Days",
                "content": """<p>Dear {{ user_name }},</p>
                            <p>This is a reminder that your event <strong>{{ event_title }}</strong> is scheduled for {{ start_date }} (in 3 days).</p>                                                              <p>Looking forward to your participation!</p>
                            <p>Regards,<br>Forsa Team</p>""",
            },
            {
                "name": "event_unregistration_notification",
                "language": "ar",
                "subject": "إلغاء تسجيل الحدث",
                "content": """<p>عزيزي منشئ الحدث,</p>
                            <p>قام مشارك بإلغاء التسجيل من حدثك: <strong>{{ event_title }}</strong></p>                                                                                                              <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">                                                                                <p style="margin-top: 0;"><strong>اسم المشارك:</strong> {{ user_name }}</p>                                                                                                              <p><strong>البريد الإلكتروني:</strong> {{ user_email }}</p>
                                <p style="margin-bottom: 0;"><strong>تم الإلغاء في:</strong> {{ unregistration_time }}</p>                                                                                           </div>
                            <p>يمكنك مراجعة هذا التسجيل والتسجيلات الأخرى في لوحة التحكم الخاصة بك.</p>                                                                                                              <p>أطيب التحيات,<br>فريق Forsa</p>""",
            },
            {
                "name": "event_unregistration_notification",
                "language": "en",
                "subject": "Event Unregistration",
                "content": """<p>Dear Event Creator,</p>
                            <p>A participant has unregistered from your event: <strong>{{ event_title }}</strong></p>                                                                                                <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">                                                                                <p style="margin-top: 0;"><strong>Participant Name:</strong> {{ user_name }}</p>                                                                                                         <p><strong>Email:</strong> {{ user_email }}</p>
                                <p style="margin-bottom: 0;"><strong>Unregistered on:</strong> {{ unregistration_time }}</p>                                                                                         </div>
                            <p>You can review this and other registrations in your dashboard.</p>
                            <p>Best regards,<br>The Forsa Team</p>""",
            },
            {
                "name": "event_update_notification",
                "language": "ar",
                "subject": "تم تحديث الحدث",
                "content": """<p>عزيزي {{ user.get_full_name }},</p>
                            <p>تم تحديث الحدث المسجل <span style="font-weight: bold;">{{ event.title_en }}</span> الذي قمت بالتسجيل له.</p>                                                                          <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p>
                            <p>أطيب التحيات,<br>فريق Forsa</p>""",
            },
            {
                "name": "event_update_notification",
                "language": "en",
                "subject": "Event Updated",
                "content": """<p>Dear {{ user.get_full_name }},</p>
                            <p>Your registered event <span style="font-weight: bold;">{{ event.title_en }}</span> has been updated.</p>                                                                              <p>Please log in to your account to view the complete details.</p>
                            <p>Best regards,<br>The Forsa Team</p>""",
            },
            {
                "name": "forbidden_words_admin_email",
                "language": "ar",
                "subject": "تم اكتشاف كلمات محظورة في مشاركة",
                "content": """<p>مرحباً المشرف</p><p>تم اكتشاف الكلمات المحظورة التالية في مشاركة بعنوان "<strong>{{ post_title }}</strong>" أنشأه {{ user.get_full_name }}:</p><p>{% for word in detected_words %}</p><ul><li>{{ word }}</li></ul><p>{% endfor %}</p><p>نتيجة لذلك، لن يتم عرض المنشور على المنصة</p><p>&nbsp;</p>""",
            },
            {
                "name": "forbidden_words_admin_email",
                "language": "en",
                "subject": "Forbidden Words Detected in a Post",
                "content": """<p>Hello Admin,</p><p>The following forbidden words were detected in a post titled "<strong>{{ post_title }}</strong>" created by {{ user.get_full_name }}:</p><p>{% for word in detected_words %}</p><ul><li>{{ word }}</li></ul><p>{% endfor %}</p><p>As a result, the post will not be displayed on the platform.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "forbidden_words_reply_admin_email",
                "language": "ar",
                "subject": "تم اكتشاف كلمات محظورة في رد",
                "content": """<p style="text-align:center;"><strong>مرحباً المشرف</strong></p><p style="text-align:center;">تم اكتشاف الكلمات المحظورة التالية في رد أنشأه {{ user.get_full_name }} ({{ user.email }}):</p><p style="margin-left:0;">{% for word in detected_words %}</p><ul><li><p style="margin-left:0;text-align:center;">{{ word }}</p></li></ul><p style="margin-left:0;text-align:center;">{% endfor %}</p><p style="text-align:center;">نتيجة لذلك، لن يتم عرض الرد على المنصة.</p><p style="text-align:center;">مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "forbidden_words_reply_admin_email",
                "language": "en",
                "subject": "Forbidden Words Detected in a Reply",
                "content": """<p style="text-align:center;"><strong>Hello Admin</strong></p><p style="text-align:center;">The following forbidden words were detected in a reply created by {{ user.get_full_name }} ({{ user.email }}):</p><p style="margin-left:0;">{% for word in detected_words %}</p><ul><li><p style="margin-left:0;text-align:center;">{{ word }}</p></li></ul><p style="margin-left:0;text-align:center;">{% endfor %}</p><p style="text-align:center;">As a result, the reply will not be displayed on the platform.</p><p style="text-align:center;">Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "forbidden_words_reply_user_email",
                "language": "ar",
                "subject": "تم اكتشاف كلمات محظورة في ردك",
                "content": """<p style="text-align:center;"><strong>{{ user.first_name|default:"مستخدم" }}</strong></p><p style="text-align:center;">تم اكتشاف الكلمات المحظورة التالية في ردك</p><p style="margin-left:0;">{% for word in detected_words %}</p><ul><li><p style="margin-left:0;text-align:center;">{{ word }}</p></li></ul><p style="margin-left:0;text-align:center;">{% endfor %}</p><p style="text-align:center;">نتيجة لذلك، لن يتم عرض ردك على المنصة</p><p style="text-align:center;">إذا كانت لديك أي أسئلة، يرجى الاتصال بالدعم</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "forbidden_words_reply_user_email",
                "language": "en",
                "subject": "Forbidden Words Detected in Your Reply",
                "content": """<p style="text-align:center;"><strong>&nbsp;{{ user.first_name|default:"User" }}</strong></p><p style="text-align:center;">The following forbidden words were detected in your reply:</p><p style="margin-left:0;">{% for word in detected_words %}</p><ul><li><p style="margin-left:0;text-align:center;">{{ word }}</p></li></ul><p style="margin-left:0;text-align:center;">{% endfor %}</p><p style="text-align:center;">As a result, your reply will not be displayed on the platform.</p><p style="text-align:center;">If you have any questions, please contact support.</p><p style="text-align:center;">Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "forbidden_words_user_email",
                "language": "ar",
                "subject": "تم اكتشاف كلمات محظورة في مشاركتك",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>تم اكتشاف الكلمات المحظورة التالية في مشاركتك</p><p>&nbsp;"<strong>{{ post_title }}</strong>"</p><p>{% for word in detected_words %}</p><p>{{ word }}</p><p>{% endfor %}</p><p>نتيجة لذلك، لن يتم عرض مشاركتك على المنصة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "forbidden_words_user_email",
                "language": "en",
                "subject": "Forbidden Words Detected in Your Post",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>The following forbidden words were detected in your post "<strong>{{ post_title }}</strong>":</p><p>{% for word in detected_words %}</p><ul><li>{{ word }}</li></ul><p>{% endfor %}</p><p>As a result, your post will not be displayed on the platform.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "forgot_password",
                "language": "ar",
                "subject": "إعادة تعيين كلمة المرور",
                "content": """<p><strong>&nbsp;{{ user.first_name }}</strong></p><p>لقد طلبت إعادة تعيين كلمة المرور الخاصة بك</p><p>استخدم رمزر التحقيق أدناه لإعادة تعيين كلمة المرور</p><p>{{ otp_code }}</p><p>{{method|lower}} هذا</p><p>&nbsp;دقائق {{ expiry_time }} &nbsp;صالح لمدة</p><p>إذا لم تطلب إعادة تعيين كلمة المرور، يرجى تجاهل هذا البريد الإلكتروني.</p>""",
            },
            {
                "name": "forgot_password",
                "language": "en",
                "subject": "Reset Your Password",
                "content": """<p>{{ user.first_name }}</p><p>You requested to reset your password.</p><p>Use the below OTP code to reset your password:</p><p>{{ otp_code }}</p><p>&nbsp;</p><p>This {{method|lower}} is valid for {{ expiry_time }} minutes.</p><p>If you didn't request a password reset, please ignore this email.</p>""",
            },
            {
                "name": "fursa_friend_added",
                "language": "ar",
                "subject": "مرحباً بك في أصدقاء فرصة",
                "content": """<p>{% if user.get_full_name %}{{ user.get_full_name }}{% else %}{{ user.email }}{% endif %},</p><p>تهانينا! لقد تمت إضافتك إلى <strong>أصدقاء فرصة</strong></p><p><strong>&nbsp;</strong>من قبل</p><p>&nbsp;{% with admin_name=added_by.get_full_name %}{% if admin_name %}{{ admin_name }}{% else %}{{ added_by.email }}{% endif %}{% endwith %}.</p><p>يسعدنا انضمامك إلى مجتمعنا. نتطلع إلى مشاركتك ومساهماتك</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "fursa_friend_added",
                "language": "en",
                "subject": "Welcome to Forsa Friends",
                "content": """<p>{% if user.get_full_name %}{{ user.get_full_name }}{% else %}{{ user.email }}{% endif %},</p><p>Congratulations! You have been added to the <strong>Forsa Friends</strong> by {% with admin_name=added_by.get_full_name %}{% if admin_name %}{{ admin_name }}{% else %}{{ added_by.email }}{% endif %}{% endwith %}.</p><p>We're excited to have you as part of our community. We look forward to your participation and contributions!</p><p>Best wishes<br>Forsa Team</p><p>&nbsp;</p>""",
            },
            {
                "name": "fursa_friend_backup_notification",
                "language": "ar",
                "subject": "مطلوب دعم طوارئ من أصدقاء فرصة",
                "content": """<p>{{ friend.user.get_full_name }},</p><p><strong>طارئ:</strong> فرصة التطوع</p><p>&nbsp;'<strong>{{ opportunity.title_en }}</strong>'&nbsp;</p><p>تحتاج إلى متطوعين إضافيين</p><h4 style="margin-left:0;">مطلوب دعم طوارئ</h4><p style="margin-left:0;">كصديق مميز في فرصة ، مساعدتك مطلوبة عاجلاً لدعم فرصة التطوع هذه بغض النظر عن المهارات أو الاهتمامات<//p><p style="margin-left:0;">&nbsp;{{ volunteers_needed }} <strong>:المتطوعين المطلوبين</strong></p><h4 style="margin-left:0;">تفاصيل الفرصة</h4><p style="margin-left:0;"><strong>:التاريخ</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} إلى {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if opportunity.start_time and opportunity.end_time %}</p><p style="margin-left:0;"><strong>:الوقت</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>:الموقع</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>يرجى تسجيل الدخول إلى منصة فرصة للتسجيل لهذه الفرصة في أقرب وقت ممكن.</p><p>شكراً لك على التفاني كصديق في فرصة&nbsp;</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "fursa_friend_backup_notification",
                "language": "en",
                "subject": "Forsa Friend Backup Needed",
                "content": """<p>{{ friend.user.get_full_name }}</p><p><strong>URGENT:</strong> Volunteer opportunity '<strong>{{ opportunity.title_en }}</strong>' needs additional volunteers.</p><h4 style="margin-left:0;">Backup Support Needed</h4><p style="margin-left:0;">As a valued Forsa Friend, your help is urgently needed to support this volunteer opportunity regardless of skills or interests.</p><p style="margin-left:0;"><strong>Volunteers needed:</strong> {{ volunteers_needed }} more</p><h4 style="margin-left:0;">Opportunity Details:</h4><p style="margin-left:0;"><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} to {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if opportunity.start_time and opportunity.end_time %}</p><p style="margin-left:0;"><strong>Time:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>Location:</strong> {{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>Please log in to the Forsa platform to register for this opportunity as soon as possible.</p><p>Thank you for your dedication as a Forsa Friend!</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "learn_serve_registration_confirmation",
                "language": "ar",
                "subject": "تأكيد تسجيل مشارك في فرصة تعلم و شارك",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>"شكراً لك على التسجيل بفرصة "تعلم وشارك</p><p><strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل الفرصة</strong></p><p style="margin-left:0;"><strong>التاريخ</strong></p><p style="margin-left:0;">{{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} إلى {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if opportunity.start_time and opportunity.end_time %}</p><p style="margin-left:0;"><strong>الوقت</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>الموقع</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>{% if link %}</p><p>يمكنك الانضمام إلى الاجتماع باستخدام الرابط أدناه</p><p><a href="{{ link }}">{{ link }}</a></p><p>{% endif %}</p><p>يسعدنا انضمامك إلينا يرجى التواصل معنا إذا كانت لديك أي أسئلة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "learn_serve_registration_confirmation",
                "language": "en",
                "subject": "Learn & Share Registration Confirmation",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>Thank you for registering for the Learn &amp; Share opportunity:</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong>.</p><h4 style="margin-left:0;">Opportunity Details:</h4><p style="margin-left:0;"><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} to {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if opportunity.start_time and opportunity.end_time %}</p><p style="margin-left:0;"><strong>Time:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>Location:</strong> {{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>{% if link %}</p><p>You can join the meeting using the link below:</p><p><a href="{{ link }}">{{ link }}</a></p><p>{% endif %}</p><p>We are excited to have you join us. Please feel free to reach out if you have any questions.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "learn_serve_registration_creator_notification",
                "language": "ar",
                "subject": "تسجيل مشارك جديد في فرصة تعلم و شارك",
                "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>قام مشارك جديد بالتسجيل بفرصتك</p><p><strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل المشارك</strong></p><p style="margin-left:0;">&nbsp;{{ attendee.get_full_name }} <strong>:الاسم</strong></p><p style="margin-left:0;">&nbsp;{{ attendee.email }} <strong>:البريد الإلكتروني</strong></p><p style="margin-left:0;">{{ registration_time }} <strong>:وقت التسجيل</strong></p><p>يمكنك عرض جميع المسجلين لهذه الفرصة في لوحة التحكم الخاصة بك</p><p>شكراً لك على إنشاء الفرص مع فرصة</p>""",
            },
            {
                "name": "learn_serve_registration_creator_notification",
                "language": "en",
                "subject": "New Learn & Share Registration",
                "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>A new attendee has registered for your Learn &amp; Share opportunity: <strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>Attendee details:</strong></p><ul><li><p style="margin-left:0;">Name: {{ attendee.get_full_name }}</p></li><li><p style="margin-left:0;">Email: {{ attendee.email }}</p></li><li><p style="margin-left:0;">Registration time: {{ registration_time }}</p></li></ul><p>You can view all registrations for this opportunity in your dashboard.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "learn_serve_unregistration_notification",
                "language": "ar",
                "subject": "إلغاء تسجيل مشارك في فرصة تعلم و شارك",
                "content": """<p><strong>{{ opportunity.created_by.get_full_name }}</strong></p><p>قام مشارك بإلغاء التسجيل بفرصتك</p><p><strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;">&nbsp;{{ user.get_full_name }} <strong>:اسم المشارك</strong></p><p style="margin-left:0;">&nbsp;{{ user.email }} <strong>:البريد الإلكتروني</strong></p><p style="margin-left:0;">&nbsp;{{ unregistered_at }} <strong>:تم الإلغاء في</strong></p><p>يمكنك عرض جميع المسجلين لهذه الفرصة في لوحة التحكم الخاصة بك</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "learn_serve_unregistration_notification",
                "language": "en",
                "subject": "Learn & Share Unregistration",
                "content": """<p><strong>{{ opportunity.created_by.get_full_name }}</strong></p><p>A participant has unregistered from your Learn &amp; Share opportunity:</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p><strong>Participant Name:</strong> {{ user.get_full_name }}</p><p><strong>Email:</strong> {{ user.email }}</p><p><strong>Unregistered on:</strong> {{ unregistered_at }}</p><p>You can review this and other registrations in your dashboard.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "learn_serve_update_notification",
                "language": "ar",
                "subject": "تم تحديث فرصة تعلم و شارك",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>تم تحديث فرصتك المسجلة في تعلم و شارك&nbsp;</p><p>"<strong>{{ opportunity.title_en }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "learn_serve_update_notification",
                "language": "en",
                "subject": "Learn & Share Opportunity Updated",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>Your registered Learn &amp; Share opportunity&nbsp;</p><p>"<strong>{{ opportunity.title_en }}</strong>"&nbsp;</p><p>has been updated.</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "learnserve_completion_notification",
                "language": "ar",
                "subject": '"شكرًا: تم الانتهاء من فرصة "تعلم وشارك"',
                "content": """<p><strong>{{ user_name }}</strong></p><p>"شكرًا لمشاركتك فرصة "تعلم وشارك</p><p><strong>{{ opportunity_title }}</strong></p><p>التي انتهت في</p><p>{{ end_date }}</p><p>مع أطيب التحيات<br>فريق فرصة</p>""",
            },
            {
                "name": "learnserve_completion_notification",
                "language": "en",
                "subject": "Thank You: Learn & Share Opportunity Completed",
                "content": """<p><strong>{{ user_name }}</strong></p><p>Thank you for completing the Learn &amp; Share opportunity <strong>{{ opportunity_title }}</strong> on {{ end_date }}</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "learnserve_day_of_notification",
                "language": "ar",
                "subject": 'اليوم هو موعد فرصة "تعلم وشارك" الخاصة بك',
                "content": """<p><strong>{{ user_name }}</strong></p><p>فرصة "تعلم وشارك" الخاصة بك</p><p><strong>{{ opportunity_title }}</strong></p><p>&nbsp;تبدأ اليوم</p><p>&nbsp;({{ start_date }})</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "learnserve_day_of_notification",
                "language": "en",
                "subject": "Today is Your Learn & Share Opportunity!",
                "content": """<p><strong>{{ user_name }}</strong></p><p>Your Learn &amp; Share opportunity</p><p><strong>{{ opportunity_title }}</strong>&nbsp;</p><p>starts today ({{ start_date }})</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "learnserve_three_day_reminder",
                "language": "ar",
                "subject": 'تذكير: فرصة "تعلم وشارك"بعد 3 أيام',
                "content": """<p><strong>{{ user_name }}</strong></p><p>&nbsp;"فرصة "تعلم وشارك</p><p><strong>{{ opportunity_title }}</strong></p><p>ستبدأ بعد 3 أيام</p><p>&nbsp;({{ start_date }})</p><p>نتطلع لمشاركتك</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "learnserve_three_day_reminder",
                "language": "en",
                "subject": "Reminder: Learn & Share Opportunity in 3 Days",
                "content": """<p><strong>{{ user_name }}</strong></p><p>Your Learn &amp; Share opportunity&nbsp;</p><p><strong>{{ opportunity_title }}</strong>&nbsp;</p><p>starts in 3 days ({{ start_date }}).</p><p>We look forward to your participation!</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "learnserve_unregister_notification",
                "language": "ar",
                "subject": "تمت إزالتك من الفرصة",
                "content": """<p>عزيزي {{ user.get_full_name }},</p>
                            <p>لقد تم إلغاء تسجيلك من فرصة التعلم والخدمة:</p>
                            <p><strong>{{ opportunity.title_ar }}</strong></p>
                            <p>إذا كنت تعتقد أن هذا حدث عن طريق الخطأ أو تحتاج إلى مساعدة إضافية، يرجى التواصل مع منظم الفرصة.</p>                                                                                    <br>
                            <p>مع أطيب التحيات,<br>فريق فرصة</p>""",
            },
            {
                "name": "learnserve_unregister_notification",
                "language": "en",
                "subject": "You have been removed from an opportunity",
                "content": """<p>Dear {{ user.get_full_name }},</p>
                            <p>You have been unregistered from the Learn & Serve opportunity:</p>
                            <p><strong>{{ opportunity.title_en }}</strong></p>
                            <p>If you believe this was done by mistake or require further assistance, please contact the opportunity organizer.</p>                                                                   <br>
                            <p>Sincerely,<br>Forsa Team</p>""",
            },
            {
                "name": "new_sponsor_admin_notification",
                "language": "ar",
                "subject": "تمت إضافة راعٍ جديد",
                "content": """<p>عزيزي المشرف</p><p>تمت إضافة راعٍ جديد إلى منصة فرصة</p><p style="margin-left:0;"><strong>تفاصيل الراعي:</strong></p><p style="margin-left:0;"><strong>اسم المنظمة</strong></p><p style="margin-left:0;">&nbsp;{{ sponsor.name_en }}</p><p style="margin-left:0;">{% if sponsor.email %}</p><p style="margin-left:0;"><strong>البريد الإلكتروني</strong></p><p style="margin-left:0;">{{ sponsor.email }}</p><p style="margin-left:0;">{% endif %} {% if sponsor.phone_number %}</p><p style="margin-left:0;"><strong>الهاتف</strong></p><p style="margin-left:0;">&nbsp;{{ sponsor.phone_number }}</p><p style="margin-left:0;">{% endif %} {% if sponsor.sponsor_type_name %}</p><p style="margin-left:0;"><strong>نوع الرعاية</strong></p><p style="margin-left:0;">&nbsp;{{ sponsor.sponsor_type_name }}</p><p style="margin-left:0;">{% endif %}</p><p>يرجى مراجعة معلومات الراعي الجديد في لوحة الإدارة.</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "new_sponsor_admin_notification",
                "language": "en",
                "subject": "New Sponsor Added",
                "content": """<p>Dear Admin,</p><p>A new sponsor has been added to the Forsa platform.</p><h4 style="margin-left:0;">Sponsor Details:</h4><p style="margin-left:0;"><strong>Entity Name:</strong> {{ sponsor.name_en }}</p><p style="margin-left:0;">{% if sponsor.email %}</p><p style="margin-left:0;"><strong>Email:</strong> {{ sponsor.email }}</p><p style="margin-left:0;">{% endif %} {% if sponsor.phone_number %}</p><p style="margin-left:0;"><strong>Phone:</strong> {{ sponsor.phone_number }}</p><p style="margin-left:0;">{% endif %} {% if sponsor.sponsor_type_name %}</p><p style="margin-left:0;"><strong>Sponsor Type:</strong> {{ sponsor.sponsor_type_name }}</p><p style="margin-left:0;">{% endif %}</p><p>Please review the new sponsor information in the admin panel.</p><p>Best regards,<br>The Forsa Team</p>""",
            },
            {
                "name": "opportunity_approval_email",
                "language": "ar",
                "subject": "تمت الموافقة على الفرصة",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>يسعدنا إعلامك بأنه تم الموافقة على فرصتك</p><p>&nbsp;"<strong>{{ opportunity_title }}</strong>"</p><p>شكراً لك على ممساهمتك</p>""",
            },
            {
                "name": "opportunity_approval_email",
                "language": "en",
                "subject": "Opportunity Approved",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>We are pleased to inform you that your opportunity&nbsp;</p><p>"<strong>{{ opportunity_title }}</strong>"&nbsp;</p><p>has been approved.</p><p>Thank you for your contribution!</p>""",
            },
            {
                "name": "opportunity_deleted_notification",
                "language": "ar",
                "subject": "تم حذف الفرصة",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>نأسف لإعلامك بأنه تم حذف فرصة قمت بالتسجيل لها من قبل المنظم</p><p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:الفرصة</strong></p><p style="margin-left:0;">{{ opportunity.created_by.get_full_name }} <strong>:المنظم</strong></p><p style="margin-left:0;">&nbsp;{{ deletion_date }} <strong>:تم الحذف في</strong></p><p>إذا كانت لديك أي أسئلة، يرجى التواصل مع منظم الفرصة مباشرة</p><p>نعتذر عن أي إزعاج قد يسببه هذا</p><p>يرجى التحقق من منصتنا للحصول على فرص أخرى متاحة تتناسب مع اهتماماتك</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "opportunity_deleted_notification",
                "language": "en",
                "subject": "Opportunity Deleted",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>We regret to inform you that an opportunity you registered for has been deleted by the organizer.</p><p style="margin-left:0;"><strong>Opportunity:</strong> {{ opportunity.title_en }}</p><p style="margin-left:0;"><strong>Organizer:</strong> {{ opportunity.created_by.get_full_name }}</p><p style="margin-left:0;"><strong>Deleted on:</strong> {{ deletion_date }}</p><p>If you have any questions, please contact the opportunity organizer directly.</p><p>We apologize for any inconvenience this may cause. Please check our platform for other available opportunities that match your interests.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "opportunity_deletion_approved",
                "language": "ar",
                "subject": "تمت الموافقة على حذف الفرصة",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>لقد تمت الموافقة على طلبك لحذف الفرصة&nbsp;</p><p><strong>{{ opportunity.title_en }}</strong></p><p>وتمت إزالتها بنجاح</p><p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:عنوان الفرصة</strong></p><p style="margin-left:0;">&nbsp;{{ request_date }} <strong>:تاريخ الطلب</strong></p><p style="margin-left:0;">&nbsp;{{ approval_date }} <strong>:تاريخ الموافقة</strong></p><p>شكراً لك على استخدام منصتنا</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "opportunity_deletion_approved",
                "language": "en",
                "subject": "Opportunity Deletion Approved",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>Your request to delete the opportunity</p><p><strong>{{ opportunity.title_en }}</strong></p><p>has been approved and the opportunity has been successfully removed.</p><p style="margin-left:0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p><p style="margin-left:0;"><strong>Request Date:</strong> {{ request_date }}</p><p style="margin-left:0;"><strong>Approval Date:</strong> {{ approval_date }}</p><p>Thank you for using our platform.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "opportunity_deletion_rejected",
                "language": "ar",
                "subject": "تم رفض حذف الفرصة",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>&nbsp;لقد تم رفض طلبك لحذف الفرصة&nbsp;</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:عنوان الفرصة</strong></p><p style="margin-left:0;">&nbsp;{{ request_date }} <strong>:تاريخ الطلب</strong></p><p style="margin-left:0;">&nbsp;{{ rejection_date }} <strong>:تاريخ الرفض</strong></p><p style="margin-left:0;">{% if rejection_reason %}</p><p style="margin-left:0;">&nbsp;{{ rejection_reason }} <strong>:سبب الرفض</strong></p><p style="margin-left:0;">{% endif %}</p><p>إذا كانت لديك أي أسئلة أو كنت بحاجة إلى توضيحات إضافية، يرجى التواصل مع فريق الدعم لدينا.</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "opportunity_deletion_rejected",
                "language": "en",
                "subject": "Opportunity Deletion Rejected",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>Your request to delete the opportunity&nbsp;</p><p><strong>{{ opportunity.title_en }}</strong> has been rejected.</p><p style="margin-left:0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p><p style="margin-left:0;"><strong>Request Date:</strong> {{ request_date }}</p><p style="margin-left:0;"><strong>Rejection Date:</strong> {{ rejection_date }}</p><p style="margin-left:0;">{% if rejection_reason %}</p><p style="margin-left:0;"><strong>Reason for Rejection:</strong> {{ rejection_reason }}</p><p style="margin-left:0;">{% endif %}</p><p>If you have any questions or need further clarification, please contact our support team.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "opportunity_deletion_request_admin",
                "language": "ar",
                "subject": "طلب حذف الفرصة",
                "content": """<p>عزيزي المشرف</p><p>طلب مستخدم حذف فرصة</p><p><strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>عنوان الفرصة</strong></p><p style="margin-left:0;">{{ opportunity.title_en }}</p><p style="margin-left:0;"><strong>أنشأها</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.created_by.get_full_name }}</p><p style="margin-left:0;"><strong>بريد المنشئ</strong></p><p style="margin-left:0;">{{ opportunity.created_by.email }}</p><p style="margin-left:0;"><strong>تاريخ الاستحقاق</strong></p><p style="margin-left:0;">{{ opportunity.due_date }}</p><p style="margin-left:0;"><strong>تاريخ الطلب</strong></p><p style="margin-left:0;">{{ request_date }}</p><p style="margin-left:0;"><strong>سبب الطلب</strong></p><p style="margin-left:0;">{{ reason|default:"لم يتم تقديم سبب" }}</p><p>يرجى مراجعة طلب الحذف في لوحة تحكم المشرف. يمكن حذف الفرصة فقط حتى أسبوع قبل تاريخ الاستحقاق.</p><p>&nbsp;</p>""",
            },
            {
                "name": "opportunity_deletion_request_admin",
                "language": "en",
                "subject": "Admin:Opportunity Deletion Request",
                "content": """<p>Dear Admin,</p><p>A user has requested to delete an opportunity: <strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p><p style="margin-left:0;"><strong>Created By:</strong> {{ opportunity.created_by.get_full_name }}</p><p style="margin-left:0;"><strong>Creator Email:</strong> {{ opportunity.created_by.email }}</p><p style="margin-left:0;"><strong>Due Date:</strong> {{ opportunity.due_date }}</p><p style="margin-left:0;"><strong>Request Date:</strong> {{ request_date }}</p><p style="margin-left:0;"><strong>Request Reason:</strong> {{ reason|default:"No reason provided" }}</p><p>Please review this deletion request in the admin dashboard. The opportunity can only be deleted up to one week before the due date.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "opportunity_rejection_email",
                "language": "ar",
                "subject": "تم رفض الفرصة",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>نأسف لإعلامك بأنه تم رفض فرصتك</p><p>&nbsp;"<strong>{{ opportunity_title }}</strong>".</p><p><strong>السبب</strong></p><p>&nbsp;{{ rejection_reason }}</p><p>إذا كانت لديك أي أسئلة، يرجى التواصل معنا</p>""",
            },
            {
                "name": "opportunity_rejection_email",
                "language": "en",
                "subject": "Opportunity Rejected",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>We regret to inform you that your opportunity&nbsp;</p><p>"<strong>{{ opportunity_title }}</strong>"&nbsp;</p><p>has been rejected.</p><p><strong>Reason:</strong> {{ rejection_reason }}</p><p>If you have any questions, please feel free to contact us.</p>""",
            },
            {
                "name": "opportunity_update_notification",
                "language": "ar",
                "subject": "تم تحديث الفرصة",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>تم تحديث فرصتك المسجلة</p><p>&nbsp;"<strong>{{ opportunity.title_en }}</strong>"</p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "opportunity_update_notification",
                "language": "en",
                "subject": "Opportunity Updated",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>Your registered opportunity</p><p>&nbsp;"<strong>{{ opportunity.title_en }}</strong>"</p><p>&nbsp;has been updated.</p><p>Please log in to your account to view the complete details.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "organization_profile_approval",
                "language": "ar",
                "subject": "تمت الموافقة على حسابك",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>يسعدنا إعلامك بأنه تم الموافقة على حسابك</p><p>&nbsp;"<strong>{{ organization_name }}</strong>"&nbsp;</p><p>شكراً لكك لإنضمامك لمنصتنا</p><p>&nbsp;نتطلع إلى استمرار مشاركتك</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "organization_profile_approval",
                "language": "en",
                "subject": "Entity Account Approved",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>We are delighted to inform you that your account</p><p>&nbsp;"<strong>{{ organization_name }}</strong>"</p><p>&nbsp;has been successfully approved.</p><p>Thank you for your efforts and contribution to our platform. We look forward to your continued engagement.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "organization_profile_rejection",
                "language": "ar",
                "subject": "تم رفض حسابك",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>نأسف لإعلامك بأنه تم رفض حسابك</p><p>&nbsp;"<strong>{{ organization_name }}</strong>"</p><p><strong>السبب</strong></p><p>&nbsp;{{ rejection_reason }}</p><p>إذا كانت لديك أي أسئلة، يرجى التواصل معنا.</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "organization_profile_rejection",
                "language": "en",
                "subject": "Entity Account Rejected",
                "content": """<p><strong>{{ user.first_name }}</strong></p><p>We regret to inform you that your account</p><p>"<strong>{{ organization_name }}</strong>"&nbsp;</p><p>has been rejected.</p><p><strong>Reason:</strong> {{ rejection_reason }}</p><p>If you have any questions, please feel free to contact us.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "role_update_notification",
                "language": "ar",
                "subject": "تحديث على دورك في الفرصة",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>لقد تم تحديث الدور الذي قمت بالتسجيل له في الفرصة</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل المحدثة</p><p>شكراً لك على مساهمتك والتزامك المستمر<</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "role_update_notification",
                "language": "en",
                "subject": "Update on Your Opportunity Role",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>The role you are registered for in the opportunity&nbsp;</p><p><strong>{{ opportunity.title_en }}</strong>&nbsp;</p><p>has been updated.</p><p>Please log in to your account to view the updated details.</p><p>Thank you for your continued contribution and commitment!</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "scan_permission_granted",
                "language": "ar",
                "subject": "تم منح إذن المسح",
                "content": """<p><strong>{{ user_name }}</strong></p><p>لقد تم منح إذن المسح الخاص بك لـ</p><p>{{ entity_type }} <strong>{{ entity_title }}</strong></p><p>يمكنك الآن مسح المشاركين في&nbsp;</p><p>{{ entity_type }}</p><p>باستخدام حسابك</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "scan_permission_granted",
                "language": "en",
                "subject": "Scan Permission Granted",
                "content": """<p>{{ user_name }}</p><p>Your scan permission for&nbsp;</p><p>{{ entity_type }} <strong>{{ entity_title }}</strong> has been granted.</p><p>You can now scan participants for this {{ entity_type }} using your account.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "scan_permission_revoked",
                "language": "ar",
                "subject": "تم إلغاء إذن المسح",
                "content": """<p><strong>{{ user_name }}</strong></p><p>لقد تم إلغاء إذن المسح الخاص بك لـ</p><p>&nbsp;{{ entity_type }} <strong>{{ entity_title }}</strong>.</p><p>لم يعد لديك حق الوصول لمسح المشاركين في&nbsp;</p><p>&nbsp;{{ entity_type }}.</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "scan_permission_revoked",
                "language": "en",
                "subject": "Scan Permission Revoked",
                "content": """<p><strong>{{ user_name }}</strong></p><p>Your scan permission for&nbsp;</p><p>{{ entity_type }} <strong>{{ entity_title }}</strong></p><p>&nbsp;has been revoked.</p><p>You no longer have access to scan participants for this {{ entity_type }}.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "sponsor_approval_email",
                "language": "ar",
                "subject": "تمت الموافقة على طلب الرعاية",
                "content": """<p><strong>{{ sponsor.person_name }}</strong></p><p>يسعدنا إعلامك بأنه تم الموافقة على طلب رعايتك</p><p>شكراً لك على دعمك لمنصتنا. نتطلع إلى العمل معكم</p><p>مع اطييب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "sponsor_approval_email",
                "language": "en",
                "subject": "Sponsorship Application Approved",
                "content": """<p><strong>{{ sponsor.person_name }}</strong></p><p>We are delighted to inform you that your sponsorship application has been approved.</p><p>Thank you for your support and contribution to our platform. We look forward to working with you.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "sponsor_rejection_email",
                "language": "ar",
                "subject": "تم رفض طلب الرعاية",
                "content": """<p><strong>{{ sponsor.person_name }}</strong></p><p>نأسف لإعلامك بأنه تم رفض طلب رعايتك</p><p><strong>السبب</strong></p><p>&nbsp;{{ rejection_reason }}</p><p>إذا كانت لديك أي أسئلة، يرجى التواصل معنا</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "sponsor_rejection_email",
                "language": "en",
                "subject": "Sponsorship Application Rejected",
                "content": """<p>{{ sponsor.person_name }}</p><p>We regret to inform you that your sponsorship application has been rejected.</p><p><strong>Reason:</strong> {{ rejection_reason }}</p><p>If you have any questions, please feel free to contact us.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "user_ban_notification_by_admin",
                "language": "ar",
                "subject": "تم حظر حسابك",
                "content": """<p><strong>{{ user.first_name|default:"المستخدم" }}</strong></p><p>تم حظر حسابك للسبب التالي</p><p><strong>{{ reason }}</strong></p><p>إذا كانت لديك أي أسئلة، يرجى التواصل مع الدعم</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "user_ban_notification_by_admin",
                "language": "en",
                "subject": "Your Account Has Been Banned",
                "content": """<p><strong>{{ user.first_name|default:"User" }}</strong></p><p>Your account has been banned for the following reason:</p><p><strong>{{ reason }}</strong></p><p>If you have any questions, please contact support.</p><p>Best wishes<br>Forsa Team</p><p>&nbsp;</p><p><br>&nbsp;</p>""",
            },
            {
                "name": "user_ban_notification_low_attendance",
                "language": "ar",
                "subject": "تم حظر الحساب مؤقتاً بسبب قلة الحضور",
                "content": """<p><strong>{{ user.first_name|default:"المستخدم" }}</strong></p><p>تم حظر حسابك مؤقتاً بسبب عدم الحضور إلى</p><p>&nbsp;<strong>{{ non_attended_count }}</strong></p>><p>&nbsp;فرص&nbsp;</p><p style="margin-left:0;"><strong>تفاصيل الحظر</strong></p><p style="margin-left:0;">{{ user.email }}<strong> :البريد الإلكتروني&nbsp;</strong></p><p style="margin-left:0;">&nbsp;{{ non_attended_count }} <strong>:الفرص المفوتة</strong></p><p style="margin-left:0;"><strong>الحالة:</strong> محظور مؤقتاً</p><p style="margin-left:0;"><strong>المدة: </sstrong>سيتم رفع الحظر عن حسابك تلقائياً بعد 1 شهر</p><p>نحن نقدر مشاركتك ونتطلع إلى عودتك بعد  فترة الحظر</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "user_ban_notification_low_attendance",
                "language": "en",
                "subject": "Account Temporarily Banned Due to Low Attendance",
                "content": """<p><strong>{{ user.first_name|default:"User" }}</strong></p><p>Your account has been temporarily banned due to non-attendance at <strong>{{ non_attended_count }}</strong> opportunities.</p><p style="margin-left:0;"><strong>Ban Details:</strong></p><ul><li><p style="margin-left:0;">Email: {{ user.email }}</p></li><li><p style="margin-left:0;">Missed Opportunities: {{ non_attended_count }}</p></li><li><p style="margin-left:0;">Status: Temporarily Banned</p></li><li><p style="margin-left:0;">Duration: Your account will be automatically unbanned after 1 month</p></li></ul><p>We value your participation and look forward to your return after the ban period.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "user_unban_email",
                "language": "ar",
                "subject": "تم رفع الحظر عن حسابك",
                "content": """<p><strong>{{ user.first_name|default:"المستخدم" }}</strong></p><p>تم رفع الحظر عن حسابك</p><p>يمكنك الآن المشاركة في المنصة مرة أخرى</p><p>نتطلع إلى استمرارك&nbsp;</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "user_unban_email",
                "language": "en",
                "subject": "Your Account Has Been Unbanned",
                "content": """<p><strong>{{ user.first_name|default:"User" }}</strong></p><p>Your account has been unbanned. You can now access the platform again.</p><p>We look forward to your continued participation.</p><p>Best wishes<br>Forsa Team</p><p>&nbsp;</p>""",
            },
            {
                "name": "volunteer_bulk_registration_notification",
                "language": "ar",
                "subject": "تسجيل متطوع من قبل المنظم",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>لقد تم تسجيلك لفرصة التطوع التالية من قبل منظم الفرصة</p><p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:الفرصة</strong></p><p style="margin-left:0;"><strong>المنظم</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.created_by.get_full_name }}</p><p style="margin-left:0;">&nbsp;{{ registered_at }} <strong>:تم التسجيل في</strong></p><p style="margin-left:0;">{% if opportunity.link %}</p><p style="margin-left:0;"><strong>رابط الفرصة</strong></p><p style="margin-left:0;">&nbsp;<a href="{{ opportunity.link }}">{{ opportunity.link }}</a></p><p style="margin-left:0;">{% endif %}</p><p>يمكنك العثور على المزيد من التفاصيل حول هذه الفرصة في لوحة التحكم الخاصة بك</p><p>إذا كانت لديك أي أسئلة، يرجى التواصل مع منظم الفرصة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "volunteer_bulk_registration_notification",
                "language": "en",
                "subject": "Volunteer Registration",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>You have been registered for the following volunteer opportunity by the opportunity Organizer:</p><p style="margin-left:0;"><strong>Opportunity:</strong> {{ opportunity.title_en }}</p><p style="margin-left:0;"><strong>Organizer:</strong> {{ opportunity.created_by.get_full_name }}</p><p style="margin-left:0;"><strong>Registered on:</strong> {{ registered_at }}</p><p style="margin-left:0;">{% if opportunity.link %}</p><p style="margin-left:0;"><strong>Opportunity Link:</strong> <a href="{{ opportunity.link }}">{{ opportunity.link }}</a></p><p style="margin-left:0;">{% endif %}</p><p>You can find more details about this opportunity in your dashboard. If you have any questions, please contact the opportunity organizer.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "volunteer_bulk_unregistration_notification",
                "language": "ar",
                "subject": "إلغاء تسجيل متطوع",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>لقد تم إلغاء تسجيلك بفرصة التطوع التالية من قبل منظم الفرصة</p><p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:الفرصة</strong></p><p style="margin-left:0;"><strong>المنظم</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.created_by.get_full_name }}&nbsp;</p><p style="margin-left:0;">&nbsp;{{ unregistered_at }} <strong>:تم الإلغاء في</strong></p><p>إذا كانت لديك أي أسئلة، يرجى التواصل مع منظم الفرصة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "volunteer_bulk_unregistration_notification",
                "language": "en",
                "subject": "Volunteer Unregistration",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>You have been unregistered from the following volunteer opportunity by the opportunity Organizer:</p><p style="margin-left:0;"><strong>Opportunity:</strong> {{ opportunity.title_en }}</p><p style="margin-left:0;"><strong>Organizer:</strong> {{ opportunity.created_by.get_full_name }}</p><p style="margin-left:0;"><strong>Unregistered on:</strong> {{ unregistered_at }}</p><p>If you have any questions, please contact the opportunity organizer.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "volunteer_completion_notification",
                "language": "ar",
                "subject": "شكرًا لك: تم الانتهاء الفرصة التطوعية",
                "content": """<p><strong>{{ user_name }}</strong></p><p>شكرًا لمشاركتك في الفرصة التطوعية</p><p>&nbsp;<strong>{{ opportunity_title }}</strong></p><p>&nbsp;التي انتهت في</p><p>&nbsp;{{ end_date }}</p><p>مع أطيب التحيات<br>فريق فرصة</p>""",
            },
            {
                "name": "volunteer_completion_notification",
                "language": "en",
                "subject": "Thank You: Volunteer Opportunity Completed",
                "content": """<p><strong>{{ user_name }}</strong></p><p>Thank you for participating in the volunteer opportunity</p><p>&nbsp;<strong>{{ opportunity_title }}</strong></p><p>which completed on {{ end_date }}</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "volunteer_day_of_notification",
                "language": "ar",
                "subject": "اليوم هو موعد الفرصة التطوعية الخاصة بك",
                "content": """<p><strong>{{ user_name }}</strong></p><p>الفرصة التطوعية الخاصة بك</p><p>&nbsp;<strong>{{ opportunity_title }}</strong></p><p>تبدأ اليوم</p><p>&nbsp;({{ start_date }})</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "volunteer_day_of_notification",
                "language": "en",
                "subject": "Today is Your Volunteer Opportunity!",
                "content": """<p><strong>{{ user_name }}</strong></p><p>Your volunteer opportunity&nbsp;</p><p><strong>{{ opportunity_title }}</strong>&nbsp;</p><p>starts today ({{ start_date }})</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "volunteer_registration_confirmation",
                "language": "ar",
                "subject": "تأكيد تسجيل المتطوع",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>شكراً لك على التسجيلل بفرصة التطوع</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل الفرصة</strong></p><p style="margin-left:0;"><strong>التاريخ</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} إلى {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if opportunity.start_time and opportunity.end_time %}</p><p style="margin-left:0;"><strong>الوقت</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>الموقع</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>{% if link %}</p><p>يمكنك الانضمام عبر WhatsApp باستخدام الرابط أدناه</p><p><a href="{{ link }}">{{ link }}</a></p><p>{% endif %}</p><p>يسعدنا انضمامك إلينا. يرجى التواصل معنا إذا كانت لديك أي أسئلة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "volunteer_registration_confirmation",
                "language": "en",
                "subject": "Volunteer Registration Confirmation",
                "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>Thank you for registering for the volunteer opportunity: <strong>{{ opportunity.title_en }}</strong>.</p><h4 style="margin-left:0;">Opportunity Details:</h4><p style="margin-left:0;"><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} to {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if opportunity.start_time and opportunity.end_time %}</p><p style="margin-left:0;"><strong>Time:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>Location:</strong> {{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>{% if link %}</p><p>You can join via WhatsApp using the link below:</p><p><a href="{{ link }}">{{ link }}</a></p><p>{% endif %}</p><p>We are excited to have you on board. Please feel free to reach out if you have any questions.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "volunteer_registration_creator_notification",
                "language": "ar",
                "subject": "تسجيل متطوع جديد",
                "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>قام متطوع جديد بالتسجيل بفرصتك</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل المتطوع</strong></p><p style="margin-left:0;">&nbsp;{{ volunteer.get_full_name }}<strong> :الاسم</strong></p><p style="margin-left:0;">&nbsp;{{ volunteer.email }} <strong>:البريد الإلكتروني</strong></p><p style="margin-left:0;">&nbsp;{{ registration_time }} <strong>:وقت التسجيل</strong></p><p>يمكنك عرض جميع المسجلين لهذه الفرصة في لوحة التحكم الخاصة بك</p><p>شكراً لك على إنشاء الفرص مع فرصة</p>""",
            },
            {
                "name": "volunteer_registration_creator_notification",
                "language": "en",
                "subject": "New Volunteer Registration",
                "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>A new volunteer has registered for your opportunity:</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>Volunteer details:</strong></p><ul><li><p style="margin-left:0;">Name: {{ volunteer.get_full_name }}</p></li><li><p style="margin-left:0;">Email: {{ volunteer.email }}</p></li><li><p style="margin-left:0;">Registration time: {{ registration_time }}</p></li></ul><p>You can view all registrations for this opportunity in your dashboard.</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "volunteer_three_day_reminder",
                "language": "ar",
                "subject": "تذكير: الفرصة التطوعية بعد 3 أيام",
                "content": """<p><strong>{{ user_name }}</strong></p><p>تذكير بأن الفرصة التطوعية</p><p>&nbsp;<strong>{{ opportunity_title }}</strong></p><p>&nbsp;ستبدأ بعد 3 أيام</p><p>&nbsp;({{ start_date }})</p><p>نتطلع لمشاركتك</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "volunteer_three_day_reminder",
                "language": "en",
                "subject": "Reminder: Volunteer Opportunity in 3 Days",
                "content": """<p><strong>{{ user_name }}</strong></p><p>This is a reminder that the volunteer opportunity</p><p>&nbsp;<strong>{{ opportunity_title }}</strong></p><p>&nbsp;starts in 3 days ({{ start_date }}).</p><p>We look forward to your participation!</p><p>Best wishes<br>Forsa Team</p>""",
            },
            {
                "name": "volunteer_unregistration_creator_notification",
                "language": "ar",
                "subject": "قام متطوع بإلغاء التسجيل بفرصتك",
                "content": """<p><strong>{{ opportunity.created_by.get_full_name }}</strong></p><p>قام متطوع بإلغاء التسجيل بفرصتك</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;">{{ user.get_full_name }} <strong>:اسم المتطوع</strong>&nbsp;</p><p style="margin-left:0;">&nbsp;{{ user.email }} <strong>:البريد الإلكتروني</strong></p><p style="margin-left:0;">&nbsp;{{ unregistered_at }} <strong>:تم الإلغاء في</strong></p><p>يمكنك عرض جميع المسجلين لهذه الفرصة في لوحة التحكم الخاصة بك</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
            },
            {
                "name": "volunteer_unregistration_creator_notification",
                "language": "en",
                "subject": "Volunteer Unregistered",
                "content": """<p><strong>{{ opportunity.created_by.get_full_name }}</strong></p><p>A volunteer has unregistered from your opportunity:&nbsp;</p><p><strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>Volunteer Name:</strong> {{ user.get_full_name }}</p><p style="margin-left:0;"><strong>Email:</strong> {{ user.email }}</p><p style="margin-left:0;"><strong>Unregistered on:</strong> {{ unregistered_at }}</p><p>You can review this and other registrations in your dashboard.</p><p>Best wishes<br>Forsa Team</p>""",
            },
        ]

        for template in templates:
            EmailTemplate.objects.update_or_create(
                name=template["name"],
                language=template["language"],  # Include language in the lookup
                defaults={
                    "subject": template["subject"],
                    "content": template["content"].strip(),
                },
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Template '{template['name']}' ({template['language']}) created/updated successfully."
                )
            )
