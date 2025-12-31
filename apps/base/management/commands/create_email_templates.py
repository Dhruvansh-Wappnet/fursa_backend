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
                "language": "en",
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
            {
                "name": "contact_us_notification",
                "language": "ar",
                "subject": "إشعار اتصل بنا",
                "content": """
                    <p>عزيزي المشرف,</p>
                    <p>لقد تلقيت طلب اتصال جديد منا.</p>
                    <p><strong>الاسم:</strong> {{ name_en }}</p>
                    <p><strong>البريد الإلكتروني:</strong> {{ email }}</p>
                    <p><strong>الرسالة:</strong> {{ message_en }}</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Authentication Templates
            {
                "name": "account_activation_email",
                "language": "en",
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
                "name": "account_activation_email",
                "language": "ar",
                "subject": "تفعيل حسابك",
                "content": """
                    <p>عزيزي {{ user.first_name }},</p>
                    <p>شكراً لك على التسجيل في Forsa.</p>
                    <p>استخدم رمز OTP أدناه لإكمال عملية التحقق:</p>
                    <p>{{ otp_code }}</p>
                    <p>هذا {{method|lower}} صالح لمدة {{ expiry_time }} دقائق.</p>
                    <p>إذا لم تقم بالتسجيل، يرجى تجاهل هذا البريد الإلكتروني.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "forgot_password",
                "language": "en",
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
            {
                "name": "forgot_password",
                "language": "ar",
                "subject": "إعادة تعيين كلمة المرور",
                "content": """
                    <p>مرحباً {{ user.first_name }},</p>
                    <p>لقد طلبت إعادة تعيين كلمة المرور الخاصة بك.</p>
                    <p>استخدم رمز OTP أدناه لإعادة تعيين كلمة المرور:</p>
                    <p>{{ otp_code }}</p>
                    <p>هذا {{method|lower}} صالح لمدة {{ expiry_time }} دقائق.</p>
                    <p>إذا لم تطلب إعادة تعيين كلمة المرور، يرجى تجاهل هذا البريد الإلكتروني.</p>
                """,
            },
            # Community Templates
            {
                "name": "forbidden_words_user_email",
                "language": "en",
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
                "name": "forbidden_words_user_email",
                "language": "ar",
                "subject": "تم اكتشاف كلمات محظورة في منشورك",
                "content": """
                    <p>مرحباً {{ user.first_name }},</p>
                    <p>تم اكتشاف الكلمات المحظورة التالية في منشورك "<strong>{{ post_title }}</strong>":</p>
                    <ul>
                        {% for word in detected_words %}
                        <li>{{ word }}</li>
                        {% endfor %}
                    </ul>
                    <p>نتيجة لذلك، لن يتم عرض منشورك على المنصة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "forbidden_words_reply_user_email",
                "language": "en",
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
                "name": "forbidden_words_reply_user_email",
                "language": "ar",
                "subject": "تم اكتشاف كلمات محظورة في ردك",
                "content": """
                    <p style="text-align: center; font-size: 18px; font-weight: bold; color: #333;">مرحباً {{ user.first_name|default:"مستخدم" }},</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">تم اكتشاف الكلمات المحظورة التالية في ردك:</p>
                    <div style="display: flex; justify-content: center; align-items: center; flex-direction: column; margin: 20px 0;">
                        <ul style="list-style: none; padding: 0; margin: 0; text-align: center; width: 100%; max-width: 400px;">
                            {% for word in detected_words %}
                            <li style="padding: 5px; border-bottom: 0px solid #ddd; font-size: 16px; color: #333;">{{ word }}</li>
                            {% endfor %}
                        </ul>
                    </div>
                    <p style="text-align: center; font-size: 16px; color: #555;">نتيجة لذلك، لن يتم عرض ردك على المنصة.</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">إذا كانت لديك أي أسئلة، يرجى الاتصال بالدعم.</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">أطيب التحيات,<br><strong>فريق المتطوعين</strong></p>
                """,
            },
            {
                "name": "forbidden_words_reply_admin_email",
                "language": "en",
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
                "name": "forbidden_words_reply_admin_email",
                "language": "ar",
                "subject": "تم اكتشاف كلمات محظورة في رد",
                "content": """
                    <p style="text-align: center; font-size: 18px; font-weight: bold; color: #333;">مرحباً المشرف,</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">تم اكتشاف الكلمات المحظورة التالية في رد أنشأه {{ user.get_full_name }} ({{ user.email }}):</p>
                    <div style="display: flex; justify-content: center; align-items: center; flex-direction: column; margin: 20px 0;">
                        <ul style="list-style: none; padding: 0; margin: 0; text-align: center; width: 100%; max-width: 400px;">
                            {% for word in detected_words %}
                            <li style="padding: 5px; border-bottom: 0px solid #ddd; font-size: 16px; color: #333;">{{ word }}</li>
                            {% endfor %}
                        </ul>
                    </div>
                    <p style="text-align: center; font-size: 16px; color: #555;">نتيجة لذلك، لن يتم عرض الرد على المنصة.</p>
                    <p style="text-align: center; font-size: 16px; color: #555;">أطيب التحيات,<br><strong>فريق المتطوعين</strong></p>
                """,
            },
            {
                "name": "forbidden_words_admin_email",
                "language": "en",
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
            {
                "name": "forbidden_words_admin_email",
                "language": "ar",
                "subject": "تم اكتشاف كلمات محظورة في منشور",
                "content": """
                    <p>مرحباً المشرف,</p>
                    <p>تم اكتشاف الكلمات المحظورة التالية في منشور بعنوان "<strong>{{ post_title }}</strong>" أنشأه {{ user.get_full_name }}:</p>
                    <ul>
                        {% for word in detected_words %}
                        <li>{{ word }}</li>
                        {% endfor %}
                    </ul>
                    <p>نتيجة لذلك، لن يتم عرض المنشور على المنصة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # contact_post_creator_email: Contact Post Creator Email
            {
                "name": "contact_post_creator_email",
                "language": "en",
                "subject": "Message Regarding Your Post",
                "content": """
                    <p>Dear {{ post.user.first_name }},</p>
                    <p>You have received a message regarding your post "<b>{{ post.title_en }}</b>" from {{ sender.get_full_name }}.</p>
                    <p>Message:</p>
                    <p><i>{{ message }}</i></p>
                    <p>You can reply to this email to contact the sender directly.</p>
                """,
            },
            {
                "name": "contact_post_creator_email",
                "language": "ar",
                "subject": "رسالة بخصوص منشورك",
                "content": """
                    <p>عزيزي {{ post.user.first_name }},</p>
                    <p>لقد تلقيت رسالة بخصوص منشورك "<b>{{ post.title_en }}</b>" من {{ sender.get_full_name }}.</p>
                    <p>الرسالة:</p>
                    <p><i>{{ message }}</i></p>
                    <p>يمكنك الرد على هذا البريد الإلكتروني للاتصال بالمرسل مباشرة.</p>
                """,
            },
            # Sponsor Templates
            {
                "name": "sponsor_approval_email",
                "language": "en",
                "subject": "Sponsorship Application Approved",
                "content": """
                    <p>Dear {{ sponsor.person_name }},</p>
                    <p>We are delighted to inform you that your sponsorship application has been approved.</p>
                    <p>Thank you for your support and contribution to our platform. We look forward to working with you.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "sponsor_approval_email",
                "language": "ar",
                "subject": "تمت الموافقة على طلب الرعاية",
                "content": """
                    <p>عزيزي {{ sponsor.person_name }},</p>
                    <p>يسعدنا إعلامك بأنه تم الموافقة على طلب رعايتك.</p>
                    <p>شكراً لك على دعمك ومساهمتك في منصتنا. نتطلع إلى العمل معك.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "sponsor_rejection_email",
                "language": "en",
                "subject": "Sponsorship Application Rejected",
                "content": """
                    <p>Dear {{ sponsor.person_name }},</p>
                    <p>We regret to inform you that your sponsorship application has been rejected.</p>
                    <p><b>Reason:</b> {{ rejection_reason }}</p>
                    <p>If you have any questions, please feel free to contact us.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "sponsor_rejection_email",
                "language": "ar",
                "subject": "تم رفض طلب الرعاية",
                "content": """
                    <p>عزيزي {{ sponsor.person_name }},</p>
                    <p>نأسف لإعلامك بأنه تم رفض طلب رعايتك.</p>
                    <p><b>السبب:</b> {{ rejection_reason }}</p>
                    <p>إذا كانت لديك أي أسئلة، يرجى التواصل معنا.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # new_sponsor_admin_notification: New Sponsor Admin Notification
            {
                "name": "new_sponsor_admin_notification",
                "language": "en",
                "subject": "New Sponsor Added",
                "content": """
                    <p>Dear Admin,</p>
                    <p>A new sponsor has been added to the Forsa platform.</p>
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
                    <p>Please click the link below to view details and take action:</p>
                    <p><a href="{{ deep_link }}">View Details</a></p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "new_sponsor_admin_notification",
                "language": "ar",
                "subject": "تمت إضافة راعٍ جديد",
                "content": """
                    <p>عزيزي المشرف,</p>
                    <p>تمت إضافة راعٍ جديد إلى منصة Forsa.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <h3 style="margin-top: 0;">تفاصيل الراعي:</h3>
                        <p><strong>اسم المنظمة:</strong> {{ sponsor.name_en }}</p>
                        {% if sponsor.email %}
                        <p><strong>البريد الإلكتروني:</strong> {{ sponsor.email }}</p>
                        {% endif %}
                        {% if sponsor.phone_number %}
                        <p><strong>الهاتف:</strong> {{ sponsor.phone_number }}</p>
                        {% endif %}
                        {% if sponsor.sponsor_type_name %}
                        <p><strong>نوع الرعاية:</strong> {{ sponsor.sponsor_type_name }}</p>
                        {% endif %}
                    </div>
                    <p>يرجى النقر على الرابط أدناه لعرض التفاصيل واتخاذ الإجراء:</p>
                    <p><a href="{{ deep_link }}">عرض التفاصيل</a></p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Organization Profile Templates
            {
                "name": "organization_profile_approval",
                "language": "en",
                "subject": "Organization Profile Approved",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We are delighted to inform you that your organization profile "<b>{{ organization_name }}</b>" has been successfully approved.</p>
                    <p>Thank you for your efforts and contribution to our platform. We look forward to your continued engagement.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "organization_profile_approval",
                "language": "ar",
                "subject": "تمت الموافقة على ملف المنظمة",
                "content": """
                    <p>عزيزي {{ user.first_name }},</p>
                    <p>يسعدنا إعلامك بأنه تم الموافقة على ملف منظمتك "<b>{{ organization_name }}</b>" بنجاح.</p>
                    <p>شكراً لك على جهودك ومساهمتك في منصتنا. نتطلع إلى استمرار مشاركتك.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "organization_profile_rejection",
                "language": "en",
                "subject": "Organization Profile Rejected",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We regret to inform you that your organization profile "<b>{{ organization_name }}</b>" has been rejected.</p>
                    <p><b>Reason:</b> {{ rejection_reason }}</p>
                    <p>If you have any questions, please feel free to contact us.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "organization_profile_rejection",
                "language": "ar",
                "subject": "تم رفض ملف المنظمة",
                "content": """
                    <p>عزيزي {{ user.first_name }},</p>
                    <p>نأسف لإعلامك بأنه تم رفض ملف منظمتك "<b>{{ organization_name }}</b>".</p>
                    <p><b>السبب:</b> {{ rejection_reason }}</p>
                    <p>إذا كانت لديك أي أسئلة، يرجى التواصل معنا.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Opportunity Templates
            # Volunteer Opportunity Approval
            {
                "name": "volunteer_opportunity_approval_email",
                "language": "en",
                "subject": "Volunteer Opportunity Approved",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We are pleased to inform you that your volunteer opportunity "<b>{{ opportunity_title }}</b>" has been approved.</p>
                    <p>Thank you for your contribution!</p>
                """,
            },
            {
                "name": "volunteer_opportunity_approval_email",
                "language": "ar",
                "subject": "تمت الموافقة على فرصة التطوع",
                "content": """
                    <p>عزيزي {{ user.first_name }},</p>
                    <p>يسعدنا إعلامك بأنه تم الموافقة على فرصة التطوع الخاصة بك "<b>{{ opportunity_title }}</b>".</p>
                    <p>شكراً لك على مساهمتك!</p>
                """,
            },
            # Learn & Share Opportunity Approval
            {
                "name": "learn_share_opportunity_approval_email",
                "language": "en",
                "subject": "Learn & Share Opportunity Approved",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We are pleased to inform you that your Learn & Share opportunity "<b>{{ opportunity_title }}</b>" has been approved.</p>
                    <p>Thank you for your contribution!</p>
                """,
            },
            {
                "name": "learn_share_opportunity_approval_email",
                "language": "ar",
                "subject": "تمت الموافقة على فرصة التعلم والمشاركة",
                "content": """
                    <p>عزيزي {{ user.first_name }},</p>
                    <p>يسعدنا إعلامك بأنه تم الموافقة على فرصة التعلم والمشاركة الخاصة بك "<b>{{ opportunity_title }}</b>".</p>
                    <p>شكراً لك على مساهمتك!</p>
                """,
            },
            {
                "name": "opportunity_rejection_email",
                "language": "en",
                "subject": "Opportunity Rejected",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We regret to inform you that your opportunity "<b>{{ opportunity_title }}</b>" has been rejected.</p>
                    <p><b>Reason:</b> {{ rejection_reason }}</p>
                    <p>If you have any questions, please feel free to contact us.</p>
                """,
            },
            {
                "name": "opportunity_rejection_email",
                "language": "ar",
                "subject": "تم رفض الفرصة",
                "content": """
                    <p>عزيزي {{ user.first_name }},</p>
                    <p>نأسف لإعلامك بأنه تم رفض فرصتك "<b>{{ opportunity_title }}</b>".</p>
                    <p><b>السبب:</b> {{ rejection_reason }}</p>
                    <p>إذا كانت لديك أي أسئلة، يرجى التواصل معنا.</p>
                """,
            },
            # opportunity_update_notification: Opportunity Update Notification
            {
                "name": "opportunity_update_notification",
                "language": "en",
                "subject": "Opportunity Updated",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your registered opportunity "<b>{{ opportunity.title_en }}</b>" has been updated.</p>
                    <p>Please log in to your account to view the complete details.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "opportunity_update_notification",
                "language": "ar",
                "subject": "تم تحديث الفرصة",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>تم تحديث فرصتك المسجلة "<b>{{ opportunity.title_en }}</b>".</p>
                    <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # learn_serve_update_notification: Learn & Serve Update Notification
            {
                "name": "learn_serve_update_notification",
                "language": "en",
                "subject": "Learn & Share Opportunity Updated",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your registered Learn & Share opportunity "<b>{{ opportunity.title_en }}</b>" has been updated.</p>
                    <p>Please log in to your account to view the complete details.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "learn_serve_update_notification",
                "language": "ar",
                "subject": "تم تحديث فرصة التعلم والخدمة",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>تم تحديث فرصتك المسجلة في التعلم والخدمة "<b>{{ opportunity.title_en }}</b>".</p>
                    <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Event Templates
            {
                "name": "event_approval_email",
                "language": "en",
                "subject": "Event Approved",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We are pleased to inform you that your event "<b>{{ event_title }}</b>" has been approved.</p>
                    <p>Thank you for your contribution!</p>
                """,
            },
            {
                "name": "event_approval_email",
                "language": "ar",
                "subject": "تمت الموافقة على الحدث",
                "content": """
                    <p>عزيزي {{ user.first_name }},</p>
                    <p>يسعدنا إعلامك بأنه تم الموافقة على حدثك "<b>{{ event_title }}</b>".</p>
                    <p>شكراً لك على مساهمتك!</p>
                """,
            },
            {
                "name": "event_rejection_email",
                "language": "en",
                "subject": "Event Rejected",
                "content": """
                    <p>Dear {{ user.first_name }},</p>
                    <p>We regret to inform you that your event "<b>{{ event_title }}</b>" has been rejected.</p>
                    <p>Reason: <b>{{ rejection_reason }}</b></p>
                    <p>If you have any questions, please feel free to contact us.</p>
                """,
            },
            {
                "name": "event_rejection_email",
                "language": "ar",
                "subject": "تم رفض الحدث",
                "content": """
                    <p>عزيزي {{ user.first_name }},</p>
                    <p>نأسف لإعلامك بأنه تم رفض حدثك "<b>{{ event_title }}</b>".</p>
                    <p>السبب: <b>{{ rejection_reason }}</b></p>
                    <p>إذا كانت لديك أي أسئلة، يرجى التواصل معنا.</p>
                """,
            },
            # Opportunity Registration Related Templates
            # volunteer_registration_creator_notification: Volunteer Registration Creator Notification
            {
                "name": "volunteer_registration_creator_notification",
                "language": "en",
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
                    <p>Thank you for creating opportunities with Forsa!</p>
                """,
            },
            {
                "name": "volunteer_registration_creator_notification",
                "language": "ar",
                "subject": "تسجيل متطوع جديد",
                "content": """
                    <p>مرحباً {{ opportunity.created_by.first_name }},</p>
                    <p>قام متطوع جديد بالتسجيل لفرصتك: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>تفاصيل المتطوع:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>الاسم: {{ volunteer.get_full_name }}</li>
                            <li>البريد الإلكتروني: {{ volunteer.email }}</li>
                            <li>وقت التسجيل: {{ registration_time }}</li>
                        </ul>
                    </div>
                    <p>يمكنك عرض جميع التسجيلات لهذه الفرصة في لوحة التحكم الخاصة بك.</p>
                    <p>شكراً لك على إنشاء الفرص مع Forsa!</p>
                """,
            },
            # volunteer_registration_confirmation: Volunteer Registration Confirmation
            {
                "name": "volunteer_registration_confirmation",
                "language": "en",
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
            {
                "name": "volunteer_registration_confirmation",
                "language": "ar",
                "subject": "تأكيد تسجيل المتطوع",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>شكراً لك على التسجيل لفرصة التطوع: <strong>{{ opportunity.title_en }}</strong>.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <h3 style="margin-top: 0;">تفاصيل الفرصة:</h3>
                        <p><strong>التاريخ:</strong> {{ opportunity.start_date|date:"F j, Y" }}
                            {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %}
                            إلى {{ opportunity.end_date|date:"F j, Y" }}
                            {% endif %}
                        </p>
                        {% if opportunity.start_time and opportunity.end_time %}
                        <p><strong>الوقت:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p>
                        {% endif %}
                        {% if opportunity.location_en %}
                        <p><strong>الموقع:</strong> {{ opportunity.location_en }}</p>
                        {% endif %}
                    </div>
                    {% if link %}
                    <p>يمكنك الانضمام عبر WhatsApp باستخدام الرابط أدناه:</p>
                    <p><a href="{{ link }}">{{ link }}</a></p>
                    {% endif %}
                    <p>يسعدنا انضمامك إلينا. يرجى التواصل معنا إذا كانت لديك أي أسئلة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # volunteer_unregistration_creator_notification: Volunteer Unregistration Creator Notification
            {
                "name": "volunteer_unregistration_creator_notification",
                "language": "en",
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
            {
                "name": "volunteer_unregistration_creator_notification",
                "language": "ar",
                "subject": "إلغاء تسجيل متطوع",
                "content": """
                    <p>عزيزي {{ opportunity.created_by.get_full_name }},</p>
                    <p>قام متطوع بإلغاء التسجيل لفرصتك: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>اسم المتطوع:</strong> {{ user.get_full_name }}</p>
                        <p><strong>البريد الإلكتروني:</strong> {{ user.email }}</p>
                        <p style="margin-bottom: 0;"><strong>تم الإلغاء في:</strong> {{ unregistered_at }}</p>
                    </div>
                    <p>يمكنك مراجعة هذا التسجيل والتسجيلات الأخرى في لوحة التحكم الخاصة بك.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # volunteer_bulk_registration_notification: Volunteer Bulk Registration Notification
            {
                "name": "volunteer_bulk_registration_notification",
                "language": "en",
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
            {
                "name": "volunteer_bulk_registration_notification",
                "language": "ar",
                "subject": "تسجيل جماعي للمتطوعين",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>لقد تم تسجيلك لفرصة التطوع التالية من قبل مالك الفرصة:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>الفرصة:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>المنظم:</strong> {{ opportunity.created_by.get_full_name }}</p>
                        <p><strong>تم التسجيل في:</strong> {{ registered_at }}</p>
                        {% if opportunity.link %}
                        <p><strong>رابط الحدث:</strong> <a href="{{ opportunity.link }}">{{ opportunity.link }}</a></p>
                        {% endif %}
                    </div>
                    <p>يمكنك العثور على المزيد من التفاصيل حول هذه الفرصة في لوحة التحكم الخاصة بك. إذا كانت لديك أي أسئلة، يرجى التواصل مع منظم الفرصة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # volunteer_bulk_unregistration_notification: Volunteer Bulk Unregistration Notification
            {
                "name": "volunteer_bulk_unregistration_notification",
                "language": "en",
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
            {
                "name": "volunteer_bulk_unregistration_notification",
                "language": "ar",
                "subject": "إلغاء تسجيل جماعي للمتطوعين",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>لقد تم إلغاء تسجيلك من فرصة التطوع التالية من قبل مالك الفرصة:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>الفرصة:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>المنظم:</strong> {{ opportunity.created_by.get_full_name }}</p>
                        <p style="margin-bottom: 0;"><strong>تم الإلغاء في:</strong> {{ unregistered_at }}</p>
                    </div>
                    <p>إذا كانت لديك أي أسئلة، يرجى التواصل مع منظم الفرصة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # learn_serve_unregistration_notification: Learn & Serve Unregistration Notification
            {
                "name": "learn_serve_unregistration_notification",
                "language": "en",
                "subject": "Learn & Share Unregistration",
                "content": """
                    <p>Dear {{ opportunity.created_by.get_full_name }},</p>
                    <p>A participant has unregistered from your Learn & Share opportunity: <strong>{{ opportunity.title_en }}</strong></p>
                        <p style="margin-top: 0;"><strong>Participant Name:</strong> {{ user.get_full_name }}</p>
                        <p><strong>Email:</strong> {{ user.email }}</p>
                        <p style="margin-bottom: 0;"><strong>Unregistered on:</strong> {{ unregistered_at }}</p>
                    </div>
                    <p>You can review this and other registrations in your dashboard.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "learn_serve_unregistration_notification",
                "language": "ar",
                "subject": "إلغاء تسجيل التعلم والخدمة",
                "content": """
                    <p>عزيزي {{ opportunity.created_by.get_full_name }},</p>
                    <p>قام مشارك بإلغاء التسجيل من فرصة التعلم والخدمة الخاصة بك: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>اسم المشارك:</strong> {{ user.get_full_name }}</p>
                        <p><strong>البريد الإلكتروني:</strong> {{ user.email }}</p>
                        <p style="margin-bottom: 0;"><strong>تم الإلغاء في:</strong> {{ unregistered_at }}</p>
                    </div>
                    <p>يمكنك مراجعة هذا التسجيل والتسجيلات الأخرى في لوحة التحكم الخاصة بك.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # learn_serve_registration_creator_notification: Learn & Serve Registration Creator Notification
            {
                "name": "learn_serve_registration_creator_notification",
                "language": "en",
                "subject": "New Learn & Share Registration",
                "content": """
                    <p>Hello {{ opportunity.created_by.first_name }},</p>
                    <p>A new attendee has registered for your Learn & Share opportunity: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>Attendee details:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>Name: {{ attendee.get_full_name }}</li>
                            <li>Email: {{ attendee.email }}</li>
                            <li>Registration time: {{ registration_time }}</li>
                        </ul>
                    </div>
                    <p>You can view all registrations for this opportunity in your dashboard.</p>
                    <p>Thank you for creating opportunities with Forsa!</p>
                """,
            },
            {
                "name": "learn_serve_registration_creator_notification",
                "language": "ar",
                "subject": "تسجيل جديد في التعلم والخدمة",
                "content": """
                    <p>مرحباً {{ opportunity.created_by.first_name }},</p>
                    <p>قام مشارك جديد بالتسجيل لفرصة التعلم والخدمة الخاصة بك: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>تفاصيل المشارك:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>الاسم: {{ attendee.get_full_name }}</li>
                            <li>البريد الإلكتروني: {{ attendee.email }}</li>
                            <li>وقت التسجيل: {{ registration_time }}</li>
                        </ul>
                    </div>
                    <p>يمكنك عرض جميع التسجيلات لهذه الفرصة في لوحة التحكم الخاصة بك.</p>
                    <p>شكراً لك على إنشاء الفرص مع Forsa!</p>
                """,
            },
            # Admin Notification Templates
            {
                "name": "admin_notification_new_entity",
                "language": "en",
                "subject": "New Entity Registered",
                "content": """
                    <p>Dear Admin,</p>
                    <p>A new entity has been registered on the platform.</p>
                    <p><strong>Entity Name:</strong> {{ entity_name }}</p>
                    <p>Please click the link below to view details and take action:</p>
                    <p><a href="{{ deep_link }}">View Details</a></p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "admin_notification_new_entity",
                "language": "ar",
                "subject": "تم تسجيل كيان جديد",
                "content": """
                    <p>عزيزي المشرف,</p>
                    <p>تم تسجيل كيان جديد على المنصة.</p>
                    <p><strong>اسم الكيان:</strong> {{ entity_name }}</p>
                    <p>يرجى النقر على الرابط أدناه لعرض التفاصيل واتخاذ الإجراء:</p>
                    <p><a href="{{ deep_link }}">عرض التفاصيل</a></p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "admin_notification_new_opportunity",
                "language": "en",
                "subject": "New Initiative Submitted",
                "content": """
                    <p>Dear Admin,</p>
                    <p>A new opportunity has been submitted for approval.</p>
                    <p><strong>Opportunity Name:</strong> {{ opportunity_name }}</p>
                    <p>Please click the link below to view details and take action:</p>
                    <p><a href="{{ deep_link }}">View Details</a></p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "admin_notification_new_opportunity",
                "language": "ar",
                "subject": "تم تقديم مبادرة جديدة",
                "content": """
                    <p>عزيزي المشرف,</p>
                    <p>تم تقديم فرصة جديدة للموافقة عليها.</p>
                    <p><strong>اسم الفرصة:</strong> {{ opportunity_name }}</p>
                    <p>يرجى النقر على الرابط أدناه لعرض التفاصيل واتخاذ الإجراء:</p>
                    <p><a href="{{ deep_link }}">عرض التفاصيل</a></p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "admin_notification_new_event",
                "language": "en",
                "subject": "New Initiative Submitted",
                "content": """
                    <p>Dear Admin,</p>
                    <p>A new event has been submitted for approval.</p>
                    <p><strong>Event Name:</strong> {{ event_name }}</p>
                    <p>Please click the link below to view details and take action:</p>
                    <p><a href="{{ deep_link }}">View Details</a></p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "admin_notification_new_event",
                "language": "ar",
                "subject": "تم تقديم مبادرة جديدة",
                "content": """
                    <p>عزيزي المشرف,</p>
                    <p>تم تقديم حدث جديد للموافقة عليه.</p>
                    <p><strong>اسم الحدث:</strong> {{ event_name }}</p>
                    <p>يرجى النقر على الرابط أدناه لعرض التفاصيل واتخاذ الإجراء:</p>
                    <p><a href="{{ deep_link }}">عرض التفاصيل</a></p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # learn_serve_registration_confirmation: Learn & Serve Registration Confirmation
            {
                "name": "learn_serve_registration_confirmation",
                "language": "en",
                "subject": "Learn & Share Registration Confirmation",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Thank you for registering for the Learn & Share opportunity: <strong>{{ opportunity.title_en }}</strong>.</p>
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
            {
                "name": "learn_serve_registration_confirmation",
                "language": "ar",
                "subject": "تأكيد تسجيل التعلم والخدمة",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>شكراً لك على التسجيل لفرصة التعلم والخدمة: <strong>{{ opportunity.title_en }}</strong>.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <h3 style="margin-top: 0;">تفاصيل الفرصة:</h3>
                        <p><strong>التاريخ:</strong> {{ opportunity.start_date|date:"F j, Y" }}
                            {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %}
                            إلى {{ opportunity.end_date|date:"F j, Y" }}
                            {% endif %}
                        </p>
                        {% if opportunity.start_time and opportunity.end_time %}
                        <p><strong>الوقت:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p>
                        {% endif %}
                        {% if opportunity.location_en %}
                        <p><strong>الموقع:</strong> {{ opportunity.location_en }}</p>
                        {% endif %}
                    </div>
                    {% if link %}
                    <p>يمكنك الانضمام إلى الاجتماع باستخدام الرابط أدناه:</p>
                    <p><a href="{{ link }}">{{ link }}</a></p>
                    {% endif %}
                    <p>يسعدنا انضمامك إلينا. يرجى التواصل معنا إذا كانت لديك أي أسئلة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Opportunity Deletion Related Templates
            # opportunity_deletion_request_admin: Opportunity Deletion Request Admin
            {
                "name": "opportunity_deletion_request_admin",
                "language": "en",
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
                    <p>Please click the link below to view details and take action:</p>
                    <p><a href="{{ deep_link }}">View Details</a></p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "opportunity_deletion_request_admin",
                "language": "ar",
                "subject": "طلب حذف الفرصة",
                "content": """
                    <p>عزيزي المشرف,</p>
                    <p>طلب مستخدم حذف فرصة: <strong>{{ opportunity.title_en }}</strong></p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>عنوان الفرصة:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>أنشأها:</strong> {{ opportunity.created_by.get_full_name }}</p>
                        <p><strong>بريد المنشئ:</strong> {{ opportunity.created_by.email }}</p>
                        <p><strong>تاريخ الاستحقاق:</strong> {{ opportunity.due_date }}</p>
                        <p><strong>تاريخ الطلب:</strong> {{ request_date }}</p>
                        <p style="margin-bottom: 0;"><strong>سبب الطلب:</strong> {{ reason|default:"لم يتم تقديم سبب" }}</p>
                    </div>
                    <p>يرجى النقر على الرابط أدناه لعرض التفاصيل واتخاذ الإجراء:</p>
                    <p><a href="{{ deep_link }}">عرض التفاصيل</a></p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # opportunity_deletion_rejected: Opportunity Deletion Rejected
            {
                "name": "opportunity_deletion_rejected",
                "language": "en",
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
            {
                "name": "opportunity_deletion_rejected",
                "language": "ar",
                "subject": "تم رفض حذف الفرصة",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>لقد تم رفض طلبك لحذف الفرصة <strong>{{ opportunity.title_en }}</strong>.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>عنوان الفرصة:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>تاريخ الطلب:</strong> {{ request_date }}</p>
                        <p><strong>تاريخ الرفض:</strong> {{ rejection_date }}</p>
                        {% if rejection_reason %}
                        <p style="margin-bottom: 0;"><strong>سبب الرفض:</strong> {{ rejection_reason }}</p>
                        {% endif %}
                    </div>
                    <p>إذا كانت لديك أي أسئلة أو كنت بحاجة إلى توضيحات إضافية، يرجى التواصل مع فريق الدعم لدينا.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # opportunity_deletion_approved: Opportunity Deletion Approved
            {
                "name": "opportunity_deletion_approved",
                "language": "en",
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
            {
                "name": "opportunity_deletion_approved",
                "language": "ar",
                "subject": "تمت الموافقة على حذف الفرصة",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>لقد تمت الموافقة على طلبك لحذف الفرصة <strong>{{ opportunity.title_en }}</strong> وتمت إزالة الفرصة بنجاح.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>عنوان الفرصة:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>تاريخ الطلب:</strong> {{ request_date }}</p>
                        <p style="margin-bottom: 0;"><strong>تاريخ الموافقة:</strong> {{ approval_date }}</p>
                    </div>
                    <p>شكراً لك على استخدام منصتنا.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # opportunity_deleted_notification: Opportunity Deleted Notification
            {
                "name": "opportunity_deleted_notification",
                "language": "en",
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
            {
                "name": "opportunity_deleted_notification",
                "language": "ar",
                "subject": "تم حذف الفرصة",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>نأسف لإعلامك بأنه تم حذف فرصة قمت بالتسجيل لها من قبل المنظم.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>الفرصة:</strong> {{ opportunity.title_en }}</p>
                        <p><strong>المنظم:</strong> {{ opportunity.created_by.get_full_name }}</p>
                        <p><strong>تم الحذف في:</strong> {{ deletion_date }}</p>
                    </div>
                    <p>إذا كانت لديك أي أسئلة، يرجى التواصل مع منظم الفرصة مباشرة.</p>
                    <p>نعتذر عن أي إزعاج قد يسببه هذا. يرجى التحقق من منصتنا للحصول على فرص أخرى متاحة تتناسب مع اهتماماتك.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Fursa Friend Related Templates
            # fursa_friend_backup_notification: Fursa Friend Backup Notification
            {
                "name": "fursa_friend_backup_notification",
                "language": "en",
                "subject": "Forsa Friend Backup Needed",
                "content": """
                    <p>Dear {{ friend.user.get_full_name }},</p>
                    <p><strong>URGENT:</strong> Volunteer opportunity '<strong>{{ opportunity.title_en }}</strong>' needs additional volunteers.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px; background-color: #fff9f9;">
                        <h3 style="margin-top: 0; color: #e53e3e;">Backup Support Needed</h3>
                        <p>As a valued Forsa Friend, your help is urgently needed to support this volunteer opportunity regardless of skills or interests.</p>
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
                    <p>Please log in to the Forsa platform to register for this opportunity as soon as possible.</p>
                    <p>Thank you for your dedication as a Forsa Friend!</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "fursa_friend_backup_notification",
                "language": "ar",
                "subject": "مطلوب دعم طوارئ من أصدقاء Forsa",
                "content": """
                    <p>عزيزي {{ friend.user.get_full_name }},</p>
                    <p><strong>طارئ:</strong> فرصة التطوع '<strong>{{ opportunity.title_en }}</strong>' تحتاج إلى متطوعين إضافيين.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px; background-color: #fff9f9;">
                        <h3 style="margin-top: 0; color: #e53e3e;">مطلوب دعم طوارئ</h3>
                        <p>كصديق مميز في Forsa، مساعدتك مطلوبة عاجلاً لدعم فرصة التطوع هذه بغض النظر عن المهارات أو الاهتمامات.</p>
                        <p><strong>المتطوعون المطلوبون:</strong> {{ volunteers_needed }} إضافيين</p>
                        <h4 style="margin-top: 15px;">تفاصيل الفرصة:</h4>
                        <p><strong>التاريخ:</strong> {{ opportunity.start_date|date:"F j, Y" }}
                            {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %}
                            إلى {{ opportunity.end_date|date:"F j, Y" }}
                            {% endif %}
                        </p>
                        {% if opportunity.start_time and opportunity.end_time %}
                        <p><strong>الوقت:</strong> {{ opportunity.start_time|time:"g:i A" }} - {{ opportunity.end_time|time:"g:i A" }}</p>
                        {% endif %}
                        {% if opportunity.location_en %}
                        <p><strong>الموقع:</strong> {{ opportunity.location_en }}</p>
                        {% endif %}
                    </div>
                    <p>يرجى تسجيل الدخول إلى منصة Forsa للتسجيل لهذه الفرصة في أقرب وقت ممكن.</p>
                    <p>شكراً لك على التفاني كصديق في Forsa!</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # fursa_friend_added: Fursa Friend Added
            {
                "name": "fursa_friend_added",
                "language": "en",
                "subject": "Welcome to Forsa Friends",
                "content": """
                    <p>Dear {% if user.get_full_name %}{{ user.get_full_name }}{% else %}{{ user.email }}{% endif %},</p>
                    <p>Congratulations! You have been added to the <strong>Forsa Friends</strong> by {% with admin_name=added_by.get_full_name %}{% if admin_name %}{{ admin_name }}{% else %}{{ added_by.email }}{% endif %}{% endwith %}.</p>
                    <p>We're excited to have you as part of our community. We look forward to your participation and contributions!</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "fursa_friend_added",
                "language": "ar",
                "subject": "مرحباً بك في أصدقاء Forsa",
                "content": """
                    <p>عزيزي {% if user.get_full_name %}{{ user.get_full_name }}{% else %}{{ user.email }}{% endif %},</p>
                    <p>تهانينا! لقد تمت إضافتك إلى <strong>أصدقاء Forsa</strong> من قبل {% with admin_name=added_by.get_full_name %}{% if admin_name %}{{ admin_name }}{% else %}{{ added_by.email }}{% endif %}{% endwith %}.</p>
                    <p>يسعدنا انضمامك إلى مجتمعنا. نتطلع إلى مشاركتك ومساهماتك!</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Event Related Templates
            # event_update_notification: Event Update Notification
            {
                "name": "event_update_notification",
                "language": "en",
                "subject": "Event Updated",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>Your registered event <span style="font-weight: bold;">{{ event.title_en }}</span> has been updated.</p>
                    <p>Please log in to your account to view the complete details.</p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "event_update_notification",
                "language": "ar",
                "subject": "تم تحديث الحدث",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>تم تحديث الحدث المسجل <span style="font-weight: bold;">{{ event.title_en }}</span> الذي قمت بالتسجيل له.</p>
                    <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل الكاملة.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # event_unregistration_notification: Event Unregistration Notification
            {
                "name": "event_unregistration_notification",
                "language": "en",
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
            {
                "name": "event_unregistration_notification",
                "language": "ar",
                "subject": "إلغاء تسجيل الحدث",
                "content": """
                    <p>عزيزي منشئ الحدث,</p>
                    <p>قام مشارك بإلغاء التسجيل من حدثك: <strong>{{ event_title }}</strong></p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>اسم المشارك:</strong> {{ user_name }}</p>
                        <p><strong>البريد الإلكتروني:</strong> {{ user_email }}</p>
                        <p style="margin-bottom: 0;"><strong>تم الإلغاء في:</strong> {{ unregistration_time }}</p>
                    </div>
                    <p>يمكنك مراجعة هذا التسجيل والتسجيلات الأخرى في لوحة التحكم الخاصة بك.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Event Registration Related Templates
            # event_registration_creator_notification: Event Registration Creator Notification
            {
                "name": "event_registration_creator_notification",
                "language": "en",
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
                    <p>Thank you for creating events with Forsa!</p>
                """,
            },
            {
                "name": "event_registration_creator_notification",
                "language": "ar",
                "subject": "تسجيل جديد في الحدث",
                "content": """
                    <p>مرحباً {{ event.created_by.first_name }},</p>
                    <p>قام مشارك جديد بالتسجيل لحدثك: <strong>{{ event.title_en }}</strong></p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>تفاصيل المشارك:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>الاسم: {{ user.get_full_name }}</li>
                            <li>البريد الإلكتروني: {{ user.email }}</li>
                            <li>وقت التسجيل: {{ registration_time }}</li>
                        </ul>
                    </div>
                    <p>يمكنك عرض جميع التسجيلات لهذا الحدث في لوحة التحكم الخاصة بك.</p>
                    <p>شكراً لك على إنشاء الأحداث مع Forsa!</p>
                """,
            },
            # event_registration_confirmation: Event Registration Confirmation
            {
                "name": "event_registration_confirmation",
                "language": "en",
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
            {
                "name": "event_registration_confirmation",
                "language": "ar",
                "subject": "تأكيد تسجيل الحدث",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>شكراً لك على التسجيل للحدث: <strong>{{ event.title_en }}</strong>.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <h3 style="margin-top: 0;">تفاصيل الحدث:</h3>
                        <p><strong>التاريخ:</strong> {{ event.start_date|date:"F j, Y" }}
                            {% if event.end_date and event.end_date != event.start_date %}
                            إلى {{ event.end_date|date:"F j, Y" }}
                            {% endif %}
                        </p>
                        {% if event.start_time and event.end_time %}
                        <p><strong>الوقت:</strong> {{ event.start_time|time:"g:i A" }} - {{ event.end_time|time:"g:i A" }}</p>
                        {% endif %}
                        {% if event.location_en %}
                        <p><strong>الموقع:</strong> {{ event.location_en }}</p>
                        {% endif %}
                    </div>
                    <p>نتطلع إلى مشاركتك!</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Event Deletion Related Templates
            # event_deletion_request_admin: Event Deletion Request Admin
            {
                "name": "event_deletion_request_admin",
                "language": "en",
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
                    <p>Please click the link below to view details and take action:</p>
                    <p><a href="{{ deep_link }}">View Details</a></p>
                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "event_deletion_request_admin",
                "language": "ar",
                "subject": "طلب حذف الحدث",
                "content": """
                    <p>عزيزي المشرف,</p>
                    <p>تم تقديم طلب حذف للحدث: <strong>{{ event.title_en }}</strong>.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>عنوان الحدث:</strong> {{ event.title_en }}</p>
                        <p><strong>أنشأه:</strong> {{ event.created_by.user.get_full_name }}</p>
                        <p><strong>بريد المنشئ:</strong> {{ event.created_by.user.email }}</p>
                        <p><strong>تاريخ البدء:</strong> {{ event.start_date }}</p>
                        <p><strong>تاريخ الانتهاء:</strong> {{ event.end_date }}</p>
                        <p><strong>تاريخ الاستحقاق:</strong> {{ event.due_date }}</p>
                        <p><strong>تاريخ الطلب:</strong> {{ request_date }}</p>
                        <p style="margin-bottom: 0;"><strong>سبب الطلب:</strong> {{ reason|default:"لم يتم تقديم سبب" }}</p>
                    </div>
                    <p>يرجى النقر على الرابط أدناه لعرض التفاصيل واتخاذ الإجراء:</p>
                    <p><a href="{{ deep_link }}">عرض التفاصيل</a></p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # event_deletion_rejected: Event Deletion Rejected
            {
                "name": "event_deletion_rejected",
                "language": "en",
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
            {
                "name": "event_deletion_rejected",
                "language": "ar",
                "subject": "تم رفض حذف الحدث",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>لقد تم رفض طلبك لحذف الحدث التالي:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>الحدث:</strong> {{ event.title_en }}</p>
                        <p><strong>تاريخ الطلب:</strong> {{ request_date }}</p>
                        <p><strong>تم الرفض في:</strong> {{ rejection_date }}</p>
                        <p><strong>سبب الرفض:</strong> {{ rejection_reason }}</p>
                    </div>
                    <p>يبقى حدثك نشطاً على منصتنا. إذا كانت لديك أي أسئلة حول هذا القرار أو كنت بحاجة إلى مساعدة إضافية، يرجى التواصل مع فريق الدعم لدينا.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # event_deletion_approved: Event Deletion Approved
            {
                "name": "event_deletion_approved",
                "language": "en",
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
            {
                "name": "event_deletion_approved",
                "language": "ar",
                "subject": "تمت الموافقة على حذف الحدث",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>لقد تمت الموافقة على طلبك لحذف الحدث التالي:</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>الحدث:</strong> {{ event.title_en }}</p>
                        <p><strong>تاريخ الطلب:</strong> {{ request_date }}</p>
                        <p><strong>تمت الموافقة في:</strong> {{ approval_date }}</p>
                    </div>
                    <p>تمت إزالة الحدث من منصتنا ولم يعد ظاهراً للمستخدمين. تم إعلام جميع المشاركين المسجلين بهذا التغيير.</p>
                    <p>شكراً لك على استخدام منصتنا. إذا كانت لديك أي أسئلة، يرجى التواصل مع فريق الدعم لدينا.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # event_deleted_notification: Event Deleted Notification
            {
                "name": "event_deleted_notification",
                "language": "en",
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
            {
                "name": "event_deleted_notification",
                "language": "ar",
                "subject": "تم حذف الحدث",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>نأسف لإعلامك بأنه تم حذف حدث قمت بالتسجيل له من قبل المنظم.</p>
                    <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">
                        <p style="margin-top: 0;"><strong>الحدث:</strong> {{ event.title_en }}</p>
                        <p><strong>المنظم:</strong> {{ event.created_by.user.get_full_name }}</p>
                        <p><strong>تم الحذف في:</strong> {{ deletion_date }}</p>
                    </div>
                    <p>إذا كانت لديك أي أسئلة، يرجى التواصل مع منظم الحدث مباشرة.</p>
                    <p>نعتذر عن أي إزعاج قد يسببه هذا. يرجى التحقق من منصتنا للحصول على أحداث أخرى متاحة تتناسب مع اهتماماتك.</p>
                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            # Ban-Unban Related Templates
            # user_unban_email: User Unban Email
            {
                "name": "user_unban_email",
                "language": "en",
                "subject": "Your Account Has Been Unbanned",
                "content": """
                    <p>Hello {{ user.first_name|default:"User" }},</p>
                    <p>Your account has been unbanned. You can now access the platform again.</p>
                    <p>We look forward to your continued participation.</p>
                    <p>Best regards,<br>The Volunteer Team</p>
                """,
            },
            {
                "name": "user_unban_email",
                "language": "ar",
                "subject": "تم رفع الحظر عن حسابك",
                "content": """
                    <p>مرحباً {{ user.first_name|default:"المستخدم" }},</p>
                    <p>تم رفع الحظر عن حسابك. يمكنك الآن الوصول إلى المنصة مرة أخرى.</p>
                    <p>نتطلع إلى استمرار مشاركتك.</p>
                    <p>أطيب التحيات,<br>فريق المتطوعين</p>
                """,
            },
            # user_ban_notification_low_attendance: User Ban Notification Low Attendance
            {
                "name": "user_ban_notification_low_attendance",
                "language": "en",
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
            {
                "name": "user_ban_notification_low_attendance",
                "language": "ar",
                "subject": "تم حظر الحساب مؤقتاً بسبب قلة الحضور",
                "content": """
                    <p>مرحباً {{ user.first_name|default:"المستخدم" }},</p>
                    <p>تم حظر حسابك مؤقتاً بسبب عدم الحضور إلى <strong>{{ non_attended_count }}</strong> فرص تطوعية.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>تفاصيل الحظر:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>البريد الإلكتروني: {{ user.email }}</li>
                            <li>الفرص المفوتة: {{ non_attended_count }}</li>
                            <li>الحالة: محظور مؤقتاً</li>
                            <li>المدة: سيتم رفع الحظر عن حسابك تلقائياً بعد 1 شهر</li>
                        </ul>
                    </div>
                    <p>نحن نقدر مشاركتك ونتطلع إلى عودتك بعد فترة الحظر.</p>
                    <p>أطيب التحيات,<br>فريق المتطوعين</p>
                """,
            },
            # user_ban_notification_by_admin: User Ban Notification by Admin
            {
                "name": "user_ban_notification_by_admin",
                "language": "en",
                "subject": "Your Account Has Been Banned",
                "content": """
                    <p>Hello {{ user.first_name|default:"User" }},</p>
                    <p>Your account has been banned for the following reason:</p>
                    <p><strong>{{ reason }}</strong></p>
                    <p>If you have any questions, please contact support.</p>
                    <p>Best regards,<br>The Volunteer Team</p>
                """,
            },
            {
                "name": "user_ban_notification_by_admin",
                "language": "ar",
                "subject": "تم حظر حسابك",
                "content": """
                    <p>مرحباً {{ user.first_name|default:"المستخدم" }},</p>
                    <p>تم حظر حسابك للسبب التالي:</p>
                    <p><strong>{{ reason }}</strong></p>
                    <p>إذا كانت لديك أي أسئلة، يرجى التواصل مع الدعم.</p>
                    <p>أطيب التحيات,<br>فريق المتطوعين</p>
                """,
            },
            # admin_user_ban_notification_low_attendance: Admin User Ban Notification Low Attendance
            {
                "name": "admin_user_ban_notification_low_attendance",
                "language": "en",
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
            {
                "name": "admin_user_ban_notification_low_attendance",
                "language": "ar",
                "subject": "تم حظر مستخدم مؤقتاً بسبب قلة الحضور",
                "content": """
                    <p>مرحباً المشرف,</p>
                    <p>تم حظر مستخدم مؤقتاً من المنصة بسبب عدم الحضور.</p>
                    <div style="margin: 20px 0; padding: 15px; border: 1px solid #eee; border-radius: 5px;">
                        <p><strong>تفاصيل المستخدم المحظور:</strong></p>
                        <ul style="text-align: left; padding-left: 20px;">
                            <li>الاسم: {{ banned_user_full_name }}</li>
                            <li>البريد الإلكتروني: {{ banned_user.email }}</li>
                            <li>الفرص المفوتة: {{ non_attended_count }}</li>
                            <li>الحالة: محظور مؤقتاً</li>
                            <li>المدة: سيتم رفع الحظر تلقائياً بعد 1 شهر</li>
                        </ul>
                    </div>
                    <p>يرجى مراجعة حساب المستخدم في لوحة تحكم المشرف لاتخاذ أي إجراء إضافي إذا لزم الأمر.</p>
                    <p>أطيب التحيات,<br>نظام المتطوعين</p>
                """,
            },
            # role update notification template
            {
                "name": "role_update_notification",
                "language": "en",
                "subject": "Update on Your Opportunity Role",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>

                    <p>The role you are registered for in the opportunity
                    <strong>{{ opportunity.title_en }}</strong> has been updated.</p>

                    <p>Please log in to your account to view the updated details.</p>

                    <p>Thank you for your continued contribution and commitment!</p>

                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "role_update_notification",
                "language": "ar",
                "subject": "تحديث على دورك في الفرصة",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>

                    <p>لقد تم تحديث الدور الذي قمت بالتسجيل له في الفرصة
                    <strong>{{ opportunity.title_en }}</strong>.</p>

                    <p>يرجى تسجيل الدخول إلى حسابك لعرض التفاصيل المحدثة.</p>

                    <p>شكراً لك على مساهمتك والتزامك المستمر!</p>

                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "scan_permission_granted",
                "language": "en",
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
                "name": "scan_permission_granted",
                "language": "ar",
                "subject": "تم منح إذن المسح",
                "content": """
                    <p>عزيزي {{ user_name }},</p>

                    <p>لقد تم منح إذن المسح الخاص بك لـ {{ entity_type }}
                    <strong>{{ entity_title }}</strong>.</p>

                    <p>يمكنك الآن مسح المشاركين في هذا {{ entity_type }} باستخدام حسابك.</p>

                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "scan_permission_revoked",
                "language": "en",
                "subject": "Scan Permission Revoked",
                "content": """
                    <p>Dear {{ user_name }},</p>

                    <p>Your scan permission for {{ entity_type }}
                    <strong>{{ entity_title }}</strong> has been revoked.</p>

                    <p>You no longer have access to scan participants for this {{ entity_type }}.</p>

                    <p>Best regards,<br>The Forsa Team</p>
                """,
            },
            {
                "name": "scan_permission_revoked",
                "language": "ar",
                "subject": "تم إلغاء إذن المسح",
                "content": """
                    <p>عزيزي {{ user_name }},</p>

                    <p>لقد تم إلغاء إذن المسح الخاص بك لـ {{ entity_type }}
                    <strong>{{ entity_title }}</strong>.</p>

                    <p>لم يعد لديك حق الوصول لمسح المشاركين في هذا {{ entity_type }}.</p>

                    <p>أطيب التحيات,<br>فريق Forsa</p>
                """,
            },
            {
                "name": "volunteer_three_day_reminder",
                "language": "en",
                "subject": "Reminder: Volunteer Opportunity in 3 Days",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>This is a reminder that the volunteer opportunity <strong>{{ opportunity_title }}</strong> starts in 3 days ({{ start_date }}).</p>
                    <p>We look forward to your participation!</p>
                    <p>Best regards,<br>Forsa Team</p>
                """,
            },
            {
                "name": "volunteer_three_day_reminder",
                "language": "ar",
                "subject": "تذكير: الفرصة التطوعية بعد 3 أيام",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>هذه رسالة تذكير بأن الفرصة التطوعية <strong>{{ opportunity_title }}</strong> ستبدأ بعد 3 أيام ({{ start_date }})،</p>
                    <p>نتطلع إلى مشاركتك!</p>
                    <p>أطيب التحيات,<br>فريق فرصة</p>
                """,
            },
            {
                "name": "volunteer_day_of_notification",
                "language": "en",
                "subject": "Today is Your Volunteer Opportunity!",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>Your volunteer opportunity <strong>{{ opportunity_title }}</strong> is happening today ({{ start_date }}).</p>
                    <p>Thank you for being part of this journey.</p>
                    <p>Best regards,<br>Forsa Team</p>
                """,
            },
            {
                "name": "volunteer_day_of_notification",
                "language": "ar",
                "subject": "اليوم هو موعد الفرصة التطوعية الخاصة بك!",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>الفرصة التطوعية الخاصة بك <strong>{{ opportunity_title }}</strong> تقام اليوم ({{ start_date }}).</p>
                    <p>شكرًا لكونك جزءًا من هذه التجربة.</p>
                    <p>أطيب التحيات,<br>فريق فرصة</p>
                """,
            },
            {
                "name": "volunteer_completion_notification",
                "language": "en",
                "subject": "Thank You: Volunteer Opportunity Completed",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>Thank you for participating in the volunteer opportunity <strong>{{ opportunity_title }}</strong> which completed on {{ end_date }}.</p>
                    <p>We truly appreciate your efforts and contribution!</p>
                    <p>Warm regards,<br>Forsa Team</p>
                """,
            },
            {
                "name": "volunteer_completion_notification",
                "language": "ar",
                "subject": "شكرًا لك: تم الانتهاء من الفرصة التطوعية",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>شكرًا لمشاركتك في الفرصة التطوعية <strong>{{ opportunity_title }}</strong> التي انتهت في {{ end_date }}.</p>
                    <p>نحن نقدر جهودك ومساهمتك!</p>
                    <p>مع أطيب التحيات,<br>فريق فرصة</p>
                """,
            },
            # leanr serve reminder
            {
                "name": "learnserve_three_day_reminder",
                "language": "en",
                "subject": "Reminder: Learn & Share Opportunity in 3 Days",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>Your Learn & Share opportunity <strong>{{ opportunity_title }}</strong> starts in 3 days ({{ start_date }}).</p>
                    <p>We're excited to have you onboard!</p>
                    <p>Regards,<br>Forsa Team</p>
                """,
            },
            {
                "name": "learnserve_three_day_reminder",
                "language": "ar",
                "subject": "تذكير: فرصة التعلم والخدمة بعد 3 أيام",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>فرصة التعلم والخدمة <strong>{{ opportunity_title }}</strong> ستبدأ بعد 3 أيام ({{ start_date }}).</p>
                    <p>نتطلع إلى مشاركتك معنا!</p>
                    <p>أطيب التحيات,<br>فريق فرصة</p>
                """,
            },
            {
                "name": "learnserve_day_of_notification",
                "language": "en",
                "subject": "Today is Your Learn & Share Opportunity!",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>Your Learn & Share opportunity <strong>{{ opportunity_title }}</strong> starts today ({{ start_date }}).</p>
                    <p>We're glad to have you join us.</p>
                    <p>Warm regards,<br>Forsa Team</p>
                """,
            },
            {
                "name": "learnserve_day_of_notification",
                "language": "ar",
                "subject": "اليوم هو موعد فرصة التعلم والخدمة الخاصة بك!",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>فرصة التعلم والخدمة الخاصة بك <strong>{{ opportunity_title }}</strong> تبدأ اليوم ({{ start_date }}).</p>
                    <p>يسعدنا انضمامك إلينا.</p>
                    <p>مع أطيب التحيات,<br>فريق فرصة</p>
                """,
            },
            {
                "name": "learnserve_completion_notification",
                "language": "en",
                "subject": "Thank You: Learn & Share Opportunity Completed",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>Thank you for completing the Learn & Share opportunity <strong>{{ opportunity_title }}</strong> on {{ end_date }}.</p>
                    <p>Your involvement made a difference!</p>
                    <p>Best regards,<br>Forsa Team</p>
                """,
            },
            {
                "name": "learnserve_completion_notification",
                "language": "ar",
                "subject": "شكرًا: تم الانتهاء من فرصة التعلم والخدمة",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>شكرًا لمشاركتك في فرصة التعلم والخدمة <strong>{{ opportunity_title }}</strong> التي انتهت في {{ end_date }}.</p>
                    <p>لقد أحدثت فرقًا بمشاركتك!</p>
                    <p>أطيب التحيات,<br>فريق فرصة</p>
                """,
            },
            # event_reminder_templates
            {
                "name": "event_three_day_reminder",
                "language": "en",
                "subject": "Reminder: Upcoming Event in 3 Days",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>This is a reminder that your event <strong>{{ event_title }}</strong> is scheduled for {{ start_date }} (in 3 days).</p>
                    <p>Looking forward to your participation!</p>
                    <p>Regards,<br>Forsa Team</p>
                """,
            },
            {
                "name": "event_three_day_reminder",
                "language": "ar",
                "subject": "تذكير: الحدث بعد 3 أيام",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>تذكير بأن الحدث <strong>{{ event_title }}</strong> مقرر في {{ start_date }} (بعد 3 أيام).</p>
                    <p>نتطلع إلى مشاركتك!</p>
                    <p>مع التحية,<br>فريق فرصة</p>
                """,
            },
            {
                "name": "event_day_of_notification",
                "language": "en",
                "subject": "Your Event is Today!",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>This is to inform you that your event <strong>{{ event_title }}</strong> is happening today ({{ start_date }}).</p>
                    <p>Thank you for joining us!</p>
                    <p>Sincerely,<br>Forsa Team</p>
                """,
            },
            {
                "name": "event_day_of_notification",
                "language": "ar",
                "subject": "حدثك اليوم!",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>هذا لإبلاغك بأن الحدث الخاص بك <strong>{{ event_title }}</strong> يقام اليوم ({{ start_date }}).</p>
                    <p>شكرًا لانضمامك إلينا!</p>
                    <p>مع أطيب التحيات,<br>فريق فرصة</p>
                """,
            },
            {
                "name": "event_completion_notification",
                "language": "en",
                "subject": "Thank You: Event Completed",
                "content": """
                    <p>Dear {{ user_name }},</p>
                    <p>Thank you for attending the event <strong>{{ event_title }}</strong> on {{ end_date }}.</p>
                    <p>Your presence meant a lot to us!</p>
                    <p>Best wishes,<br>Forsa Team</p>
                """,
            },
            {
                "name": "event_completion_notification",
                "language": "ar",
                "subject": "شكرًا لك: تم الانتهاء من الحدث",
                "content": """
                    <p>عزيزي {{ user_name }},</p>
                    <p>شكرًا لحضورك الحدث <strong>{{ event_title }}</strong> في {{ end_date }}.</p>
                    <p>وجودك كان مهمًا بالنسبة لنا!</p>
                    <p>أطيب الأمنيات,<br>فريق فرصة</p>
                """,
            },
            {
                "name": "learnserve_unregister_notification",
                "language": "en",
                "subject": "You have been removed from an opportunity",
                "content": """
                    <p>Dear {{ user.get_full_name }},</p>
                    <p>You have been unregistered from the Learn & Serve opportunity:</p>
                    <p><strong>{{ opportunity.title_en }}</strong></p>
                    <p>If you believe this was done by mistake or require further assistance, please contact the opportunity organizer.</p>
                    <br>
                    <p>Sincerely,<br>Forsa Team</p>
                """,
            },
            {
                "name": "learnserve_unregister_notification",
                "language": "ar",
                "subject": "تمت إزالتك من الفرصة",
                "content": """
                    <p>عزيزي {{ user.get_full_name }},</p>
                    <p>لقد تم إلغاء تسجيلك من فرصة التعلم والخدمة:</p>
                    <p><strong>{{ opportunity.title_ar }}</strong></p>
                    <p>إذا كنت تعتقد أن هذا حدث عن طريق الخطأ أو تحتاج إلى مساعدة إضافية، يرجى التواصل مع منظم الفرصة.</p>
                    <br>
                    <p>مع أطيب التحيات,<br>فريق فرصة</p>
                """,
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
