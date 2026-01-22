from __future__ import annotations

from django.db import migrations


def forwards(apps, schema_editor):
    EmailTemplate = apps.get_model("email_template", "EmailTemplate")

    rename_map = {
        "organization_profile_approval": "entity_profile_approval",
        "organization_profile_rejection": "entity_profile_rejection",
    }

    for old_name, new_name in rename_map.items():
        templates = list(EmailTemplate.objects.filter(name=old_name))
        for tpl in templates:
            # If a template with the target name and same language already exists,
            # remove the old one to avoid unique_together conflicts. Otherwise rename.
            exists = EmailTemplate.objects.filter(name=new_name, language=tpl.language).first()
            if exists:
                tpl.delete()
            else:
                tpl.name = new_name
                tpl.save(update_fields=["name"])


def reverse(apps, schema_editor):
    EmailTemplate = apps.get_model("email_template", "EmailTemplate")

    rename_map = {
        "entity_profile_approval": "organization_profile_approval",
        "entity_profile_rejection": "organization_profile_rejection",
    }

    for old_name, new_name in rename_map.items():
        templates = list(EmailTemplate.objects.filter(name=old_name))
        for tpl in templates:
            exists = EmailTemplate.objects.filter(name=new_name, language=tpl.language).first()
            if exists:
                tpl.delete()
            else:
                tpl.name = new_name
                tpl.save(update_fields=["name"])


class Migration(migrations.Migration):

    dependencies = [("email_template", "0012_alter_emailtemplate_name")]

    operations = [migrations.RunPython(forwards, reverse)]
