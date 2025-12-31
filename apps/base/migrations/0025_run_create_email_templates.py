# Generated migration to create email templates

from django.core.management import call_command
from django.db import migrations


def create_email_templates(apps, schema_editor):
    """Run the create_email_templates management command"""
    call_command('create_email_templates')


def reverse_create_email_templates(apps, schema_editor):
    """Reverse operation - do nothing as we don't want to delete templates on rollback"""
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0024_config_cycle_index_config_cycle_scope_and_more'),
        ('email_template', '0008_update_email_templates_datetime_format'),
    ]

    operations = [
        migrations.RunPython(create_email_templates, reverse_create_email_templates),
    ]
