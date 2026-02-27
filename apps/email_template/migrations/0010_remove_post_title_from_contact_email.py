# Generated migration to remove post.title_en from contact_post_creator_email templates

from django.db import migrations


def update_contact_post_creator_email(apps, schema_editor):
    """Remove {{ post.title_en }} from contact_post_creator_email templates"""
    EmailTemplate = apps.get_model('email_template', 'EmailTemplate')
    
    # Update contact_post_creator_email - English
    EmailTemplate.objects.update_or_create(
        name="contact_post_creator_email",
        language="en",
        defaults={
            "subject": "Message Regarding Your Post",
            "content": """
                <p>Dear {{ post.user.first_name }},</p>
                <p>You have received a message regarding your post from {{ sender.get_full_name }}.</p>
                <p>Message:</p>
                <p><i>{{ message }}</i></p>
                <p>You can reply to this email to contact the sender directly.</p>
            """,
        }
    )
    
    # Update contact_post_creator_email - Arabic
    EmailTemplate.objects.update_or_create(
        name="contact_post_creator_email",
        language="ar",
        defaults={
            "subject": "رسالة بخصوص منشورك",
            "content": """
                <p>عزيزي {{ post.user.first_name }},</p>
                <p>لقد تلقيت رسالة بخصوص منشورك من {{ sender.get_full_name }}.</p>
                <p>الرسالة:</p>
                <p><i>{{ message }}</i></p>
                <p>يمكنك الرد على هذا البريد الإلكتروني للاتصال بالمرسل مباشرة.</p>
            """,
        }
    )


def reverse_update_contact_post_creator_email(apps, schema_editor):
    """Restore {{ post.title_en }} to contact_post_creator_email templates"""
    EmailTemplate = apps.get_model('email_template', 'EmailTemplate')
    
    # Restore contact_post_creator_email - English
    EmailTemplate.objects.update_or_create(
        name="contact_post_creator_email",
        language="en",
        defaults={
            "subject": "Message Regarding Your Post",
            "content": """
                <p>Dear {{ post.user.first_name }},</p>
                <p>You have received a message regarding your post "<b>{{ post.title_en }}</b>" from {{ sender.get_full_name }}.</p>
                <p>Message:</p>
                <p><i>{{ message }}</i></p>
                <p>You can reply to this email to contact the sender directly.</p>
            """,
        }
    )
    
    # Restore contact_post_creator_email - Arabic
    EmailTemplate.objects.update_or_create(
        name="contact_post_creator_email",
        language="ar",
        defaults={
            "subject": "رسالة بخصوص منشورك",
            "content": """
                <p>عزيزي {{ post.user.first_name }},</p>
                <p>لقد تلقيت رسالة بخصوص منشورك "<b>{{ post.title_en }}</b>" من {{ sender.get_full_name }}.</p>
                <p>الرسالة:</p>
                <p><i>{{ message }}</i></p>
                <p>يمكنك الرد على هذا البريد الإلكتروني للاتصال بالمرسل مباشرة.</p>
            """,
        }
    )


class Migration(migrations.Migration):

    dependencies = [
        ('email_template', '0009_alter_emailtemplate_name'),
    ]

    operations = [
        migrations.RunPython(update_contact_post_creator_email, reverse_update_contact_post_creator_email),
    ]
