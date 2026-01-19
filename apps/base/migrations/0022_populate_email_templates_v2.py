# Generated manually for email templates v2

from django.db import migrations
from django.core.management import call_command


def populate_email_templates_v2(apps, schema_editor):
    """
    Populate email templates with v2 data by calling the management command.
    """
    call_command('create_email_templates_v2')


def reverse_populate_email_templates_v2(apps, schema_editor):
    """
    Reverse migration: no action needed as templates are updated, not deleted.
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0021_update_event_participation_type_ar_fix'),
    ]

    operations = [
        migrations.RunPython(
            populate_email_templates_v2,
            reverse_populate_email_templates_v2,
        ),
    ]
