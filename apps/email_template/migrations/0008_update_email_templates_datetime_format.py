# Generated migration to update email templates with proper Arabic AM/PM format

from django.db import migrations


def update_email_templates(apps, schema_editor):
    """Update email templates to use properly formatted datetime variables with Arabic AM/PM (ص/م)"""
    EmailTemplate = apps.get_model('email_template', 'EmailTemplate')
    
    # Update volunteer_registration_creator_notification - Arabic
    EmailTemplate.objects.update_or_create(
        name="volunteer_registration_creator_notification",
        language="ar",
        defaults={
            "subject": "تسجيل متطوع جديد",
            "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>قام متطوع جديد بالتسجيل بفرصتك</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل المتطوع</strong></p><p style="margin-left:0;">&nbsp;{{ volunteer.get_full_name }}<strong> :الاسم</strong></p><p style="margin-left:0;">&nbsp;{{ volunteer.email }} <strong>:البريد الإلكتروني</strong></p><p style="margin-left:0;">&nbsp;{{ registration_time_ar }} <strong>:وقت التسجيل</strong></p><p>يمكنك عرض جميع المسجلين لهذه الفرصة في لوحة التحكم الخاصة بك</p><p>شكراً لك على إنشاء الفرص مع فرصة</p>""",
        }
    )
    
    # Update volunteer_registration_creator_notification - English
    EmailTemplate.objects.update_or_create(
        name="volunteer_registration_creator_notification",
        language="en",
        defaults={
            "subject": "New Volunteer Registration",
            "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>A new volunteer has registered for your opportunity:</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>Volunteer details:</strong></p><ul><li><p style="margin-left:0;">Name: {{ volunteer.get_full_name }}</p></li><li><p style="margin-left:0;">Email: {{ volunteer.email }}</p></li><li><p style="margin-left:0;">Registration time: {{ registration_time_en }}</p></li></ul><p>You can view all registrations for this opportunity in your dashboard.</p><p>Best wishes<br>Forsa Team</p>""",
        }
    )
    
    # Update learn_serve_registration_creator_notification - Arabic
    EmailTemplate.objects.update_or_create(
        name="learn_serve_registration_creator_notification",
        language="ar",
        defaults={
            "subject": "تسجيل مشارك جديد في فرصة تعلم و شارك",
            "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>قام مشارك جديد بالتسجيل بفرصتك</p><p><strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل المشارك</strong></p><p style="margin-left:0;">&nbsp;{{ attendee.get_full_name }} <strong>:الاسم</strong></p><p style="margin-left:0;">&nbsp;{{ attendee.email }} <strong>:البريد الإلكتروني</strong></p><p style="margin-left:0;">{{ registration_time_ar }} <strong>:وقت التسجيل</strong></p><p>يمكنك عرض جميع المسجلين لهذه الفرصة في لوحة التحكم الخاصة بك</p><p>شكراً لك على إنشاء الفرص مع فرصة</p>""",
        }
    )
    
    # Update learn_serve_registration_creator_notification - English
    EmailTemplate.objects.update_or_create(
        name="learn_serve_registration_creator_notification",
        language="en",
        defaults={
            "subject": "New Learn & Share Registration",
            "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>A new attendee has registered for your Learn &amp; Share opportunity: <strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>Attendee details:</strong></p><ul><li><p style="margin-left:0;">Name: {{ attendee.get_full_name }}</p></li><li><p style="margin-left:0;">Email: {{ attendee.email }}</p></li><li><p style="margin-left:0;">Registration time: {{ registration_time_en }}</p></li></ul><p>You can view all registrations for this opportunity in your dashboard.</p><p>Best wishes<br>Forsa Team</p>""",
        }
    )
    
    # Update event_unregistration_notification - Arabic
    EmailTemplate.objects.update_or_create(
        name="event_unregistration_notification",
        language="ar",
        defaults={
            "subject": "إلغاء تسجيل الحدث",
            "content": """<p>عزيزي منشئ الحدث,</p>
                            <p>قام مشارك بإلغاء التسجيل من حدثك: <strong>{{ event_title }}</strong></p>                                                                                                              <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">                                                                                <p style="margin-top: 0;"><strong>اسم المشارك:</strong> {{ user_name }}</p>                                                                                                              <p><strong>البريد الإلكتروني:</strong> {{ user_email }}</p>
                                <p style="margin-bottom: 0;"><strong>تم الإلغاء في:</strong> {{ unregistration_time_ar }}</p>                                                                                           </div>
                            <p>يمكنك مراجعة هذا التسجيل والتسجيلات الأخرى في لوحة التحكم الخاصة بك.</p>                                                                                                              <p>أطيب التحيات,<br>فريق Forsa</p>""",
        }
    )
    
    # Update event_unregistration_notification - English
    EmailTemplate.objects.update_or_create(
        name="event_unregistration_notification",
        language="en",
        defaults={
            "subject": "Event Unregistration",
            "content": """<p>Dear Event Creator,</p>
                            <p>A participant has unregistered from your event: <strong>{{ event_title }}</strong></p>                                                                                                <div style="background-color: #f9f9f9; padding: 15px; border-radius: 8px; margin: 15px 0; text-align: left;">                                                                                <p style="margin-top: 0;"><strong>Participant Name:</strong> {{ user_name }}</p>                                                                                                         <p><strong>Email:</strong> {{ user_email }}</p>
                                <p style="margin-bottom: 0;"><strong>Unregistered on:</strong> {{ unregistration_time_en }}</p>                                                                                         </div>
                            <p>You can review this and other registrations in your dashboard.</p>
                            <p>Best regards,<br>The Forsa Team</p>""",
        }
    )
    
    # Update volunteer_registration_confirmation - Arabic (uses start_time_ar and end_time_ar)
    EmailTemplate.objects.update_or_create(
        name="volunteer_registration_confirmation",
        language="ar",
        defaults={
            "subject": "تأكيد تسجيل المتطوع",
            "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>شكراً لك على التسجيلل بفرصة التطوع</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل الفرصة</strong></p><p style="margin-left:0;"><strong>التاريخ</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} إلى {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if start_time_ar and end_time_ar %}</p><p style="margin-left:0;"><strong>الوقت</strong></p><p style="margin-left:0;">&nbsp;{{ start_time_ar }} - {{ end_time_ar }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>الموقع</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>{% if link %}</p><p>يمكنك الانضمام عبر WhatsApp باستخدام الرابط أدناه</p><p><a href="{{ link }}">{{ link }}</a></p><p>{% endif %}</p><p>يسعدنا انضمامك إلينا. يرجى التواصل معنا إذا كانت لديك أي أسئلة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
        }
    )
    
    # Update learn_serve_registration_confirmation - Arabic (uses start_time_ar and end_time_ar)
    EmailTemplate.objects.update_or_create(
        name="learn_serve_registration_confirmation",
        language="ar",
        defaults={
            "subject": "تأكيد تسجيل مشارك في فرصة تعلم و شارك",
            "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>"شكراً لك على التسجيل بفرصة "تعلم وشارك</p><p><strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل الفرصة</strong></p><p style="margin-left:0;"><strong>التاريخ</strong></p><p style="margin-left:0;">{{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} إلى {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if start_time_ar and end_time_ar %}</p><p style="margin-left:0;"><strong>الوقت</strong></p><p style="margin-left:0;">&nbsp;{{ start_time_ar }} - {{ end_time_ar }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>الموقع</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>{% if link %}</p><p>يمكنك الانضمام إلى الاجتماع باستخدام الرابط أدناه</p><p><a href="{{ link }}">{{ link }}</a></p><p>{% endif %}</p><p>يسعدنا انضمامك إلينا يرجى التواصل معنا إذا كانت لديك أي أسئلة</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
        }
    )
    
    # Update fursa_friend_backup_notification - Arabic (uses start_time_ar and end_time_ar)
    EmailTemplate.objects.update_or_create(
        name="fursa_friend_backup_notification",
        language="ar",
        defaults={
            "subject": "مطلوب دعم طوارئ من أصدقاء فرصة",
            "content": """<p>{{ friend.user.get_full_name }},</p><p><strong>طارئ:</strong> فرصة التطوع</p><p>&nbsp;'<strong>{{ opportunity.title_en }}</strong>'&nbsp;</p><p>تحتاج إلى متطوعين إضافيين</p><h4 style="margin-left:0;">مطلوب دعم طوارئ</h4><p style="margin-left:0;">كصديق مميز في فرصة ، مساعدتك مطلوبة عاجلاً لدعم فرصة التطوع هذه بغض النظر عن المهارات أو الاهتمامات<//p><p style="margin-left:0;">&nbsp;{{ volunteers_needed }} <strong>:المتطوعين المطلوبين</strong></p><h4 style="margin-left:0;">تفاصيل الفرصة</h4><p style="margin-left:0;"><strong>:التاريخ</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} إلى {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if start_time_ar and end_time_ar %}</p><p style="margin-left:0;"><strong>:الوقت</strong></p><p style="margin-left:0;">&nbsp;{{ start_time_ar }} - {{ end_time_ar }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>:الموقع</strong></p><p style="margin-left:0;">&nbsp;{{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>يرجى تسجيل الدخول إلى منصة فرصة للتسجيل لهذه الفرصة في أقرب وقت ممكن.</p><p>شكراً لك على التفاني كصديق في فرصة&nbsp;</p><p>مع اطيب التمنيات<br>فريق فرصة</p>""",
        }
    )
    
    # Update volunteer_registration_confirmation - English (uses start_time_en and end_time_en)
    EmailTemplate.objects.update_or_create(
        name="volunteer_registration_confirmation",
        language="en",
        defaults={
            "subject": "Volunteer Registration Confirmation",
            "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>Thank you for registering for the volunteer opportunity: <strong>{{ opportunity.title_en }}</strong>.</p><h4 style="margin-left:0;">Opportunity Details:</h4><p style="margin-left:0;"><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} to {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if start_time_en and end_time_en %}</p><p style="margin-left:0;"><strong>Time:</strong> {{ start_time_en }} - {{ end_time_en }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>Location:</strong> {{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>{% if link %}</p><p>You can join via WhatsApp using the link below:</p><p><a href="{{ link }}">{{ link }}</a></p><p>{% endif %}</p><p>We are excited to have you on board. Please feel free to reach out if you have any questions.</p><p>Best wishes<br>Forsa Team</p>""",
        }
    )
    
    # Update learn_serve_registration_confirmation - English (uses start_time_en and end_time_en)
    EmailTemplate.objects.update_or_create(
        name="learn_serve_registration_confirmation",
        language="en",
        defaults={
            "subject": "Learn & Share Registration Confirmation",
            "content": """<p><strong>{{ user.get_full_name }}</strong></p><p>Thank you for registering for the Learn &amp; Share opportunity:</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong>.</p><h4 style="margin-left:0;">Opportunity Details:</h4><p style="margin-left:0;"><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} to {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if start_time_en and end_time_en %}</p><p style="margin-left:0;"><strong>Time:</strong> {{ start_time_en }} - {{ end_time_en }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>Location:</strong> {{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>{% if link %}</p><p>You can join the meeting using the link below:</p><p><a href="{{ link }}">{{ link }}</a></p><p>{% endif %}</p><p>We are excited to have you join us. Please feel free to reach out if you have any questions.</p><p>Best wishes<br>Forsa Team</p>""",
        }
    )
    
    # Update fursa_friend_backup_notification - English (uses start_time_en and end_time_en)
    EmailTemplate.objects.update_or_create(
        name="fursa_friend_backup_notification",
        language="en",
        defaults={
            "subject": "Forsa Friend Backup Needed",
            "content": """<p>{{ friend.user.get_full_name }}</p><p><strong>URGENT:</strong> Volunteer opportunity '<strong>{{ opportunity.title_en }}</strong>' needs additional volunteers.</p><h4 style="margin-left:0;">Backup Support Needed</h4><p style="margin-left:0;">As a valued Forsa Friend, your help is urgently needed to support this volunteer opportunity regardless of skills or interests.</p><p style="margin-left:0;"><strong>Volunteers needed:</strong> {{ volunteers_needed }} more</p><h4 style="margin-left:0;">Opportunity Details:</h4><p style="margin-left:0;"><strong>Date:</strong> {{ opportunity.start_date|date:"F j, Y" }} {% if opportunity.end_date and opportunity.end_date != opportunity.start_date %} to {{ opportunity.end_date|date:"F j, Y" }} {% endif %}</p><p style="margin-left:0;">{% if start_time_en and end_time_en %}</p><p style="margin-left:0;"><strong>Time:</strong> {{ start_time_en }} - {{ end_time_en }}</p><p style="margin-left:0;">{% endif %} {% if opportunity.location_en %}</p><p style="margin-left:0;"><strong>Location:</strong> {{ opportunity.location_en }}</p><p style="margin-left:0;">{% endif %}</p><p>Please log in to the Forsa platform to register for this opportunity as soon as possible.</p><p>Thank you for your dedication as a Forsa Friend!</p><p>Best wishes<br>Forsa Team</p>""",
        }
    )


def reverse_update_email_templates(apps, schema_editor):
    """Reverse migration - restore old templates with English AM/PM"""
    EmailTemplate = apps.get_model('email_template', 'EmailTemplate')
    
    # Restore volunteer_registration_creator_notification - Arabic
    EmailTemplate.objects.update_or_create(
        name="volunteer_registration_creator_notification",
        language="ar",
        defaults={
            "subject": "تسجيل متطوع جديد",
            "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>قام متطوع جديد بالتسجيل بفرصتك</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>تفاصيل المتطوع</strong></p><p style="margin-left:0;">&nbsp;{{ volunteer.get_full_name }}<strong> :الاسم</strong></p><p style="margin-left:0;">&nbsp;{{ volunteer.email }} <strong>:البريد الإلكتروني</strong></p><p style="margin-left:0;">&nbsp;{{ registration_time }} <strong>:وقت التسجيل</strong></p><p>يمكنك عرض جميع المسجلين لهذه الفرصة في لوحة التحكم الخاصة بك</p><p>شكراً لك على إنشاء الفرص مع فرصة</p>""",
        }
    )
    
    # Restore volunteer_registration_creator_notification - English
    EmailTemplate.objects.update_or_create(
        name="volunteer_registration_creator_notification",
        language="en",
        defaults={
            "subject": "New Volunteer Registration",
            "content": """<p><strong>{{ opportunity.created_by.first_name }}</strong></p><p>A new volunteer has registered for your opportunity:</p><p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p><p style="margin-left:0;"><strong>Volunteer details:</strong></p><ul><li><p style="margin-left:0;">Name: {{ volunteer.get_full_name }}</p></li><li><p style="margin-left:0;">Email: {{ volunteer.email }}</p></li><li><p style="margin-left:0;">Registration time: {{ registration_time }}</p></li></ul><p>You can view all registrations for this opportunity in your dashboard.</p><p>Best wishes<br>Forsa Team</p>""",
        }
    )


class Migration(migrations.Migration):

    dependencies = [
        ('email_template', '0007_alter_emailtemplate_name'),
    ]

    operations = [
        migrations.RunPython(update_email_templates, reverse_update_email_templates),
    ]
