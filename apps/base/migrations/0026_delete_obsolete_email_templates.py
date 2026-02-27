# Generated migration to delete obsolete email templates

from django.db import migrations


def delete_obsolete_email_templates(apps, schema_editor):
    """Delete obsolete email templates from the database"""
    EmailTemplate = apps.get_model('email_template', 'EmailTemplate')
    
    # List of template names to delete (both English and Arabic versions)
    templates_to_delete = [
        'event_completion_notification',
        'event_deleted_notification',
        'event_registration_confirmation',
        'event_registration_creator_notification',
        'event_three_day_reminder',
        'event_unregistration_notification',
        'event_update_notification',
        'opportunity_approval_email',
    ]
    
    # Delete templates for both languages
    deleted_count = 0
    for template_name in templates_to_delete:
        # Delete English version
        deleted_en = EmailTemplate.objects.filter(
            name=template_name,
            language='en'
        ).delete()
        deleted_count += deleted_en[0]
        
        # Delete Arabic version
        deleted_ar = EmailTemplate.objects.filter(
            name=template_name,
            language='ar'
        ).delete()
        deleted_count += deleted_ar[0]
    
    print(f"Deleted {deleted_count} obsolete email templates")


def reverse_delete_obsolete_email_templates(apps, schema_editor):
    """Reverse operation - recreate the deleted templates"""
    # Note: This is a placeholder. In a real scenario, you would need to restore
    # the original content of these templates. Since they're being removed,
    # we'll just pass here.
    print("Warning: Reverse migration for deleting email templates is not fully implemented")
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0025_run_create_email_templates'),
        ('email_template', '0008_update_email_templates_datetime_format'),
    ]

    operations = [
        migrations.RunPython(
            delete_obsolete_email_templates,
            reverse_delete_obsolete_email_templates
        ),
    ]
