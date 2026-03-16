# Generated manually on 2026-03-16

from django.db import migrations


def update_class_to_class_workshop(apps, schema_editor):
    """
    Update MasterChoice entries where value_en='Class' to value_en='Class/Workshop'
    and value_ar='درس/ورشة' for both learning_type and filter-type choice types.
    """
    MasterChoice = apps.get_model('base', 'MasterChoice')

    for choice_type_name in ("learning_type", "filter-type"):
        try:
            choice = MasterChoice.objects.get(
                choice_type__name=choice_type_name,
                value_en="Class"
            )
            choice.value_en = "Class/Workshop"
            choice.value_ar = "درس/ورشة"
            choice.save()
            print(f"Updated [{choice_type_name}]: Class -> Class/Workshop (AR: درس/ورشة)")
        except MasterChoice.DoesNotExist:
            print(f"Warning: Could not find {choice_type_name} with value_en='Class'")


def reverse_update_class_to_class_workshop(apps, schema_editor):
    """
    Reverse the update - restore original values if migration is rolled back.
    """
    MasterChoice = apps.get_model('base', 'MasterChoice')

    for choice_type_name in ("learning_type", "filter-type"):
        try:
            choice = MasterChoice.objects.get(
                choice_type__name=choice_type_name,
                value_en="Class/Workshop"
            )
            choice.value_en = "Class"
            choice.value_ar = "درس"
            choice.save()
            print(f"Reversed [{choice_type_name}]: Class/Workshop -> Class (AR: درس)")
        except MasterChoice.DoesNotExist:
            print(f"Warning: Could not find {choice_type_name} with value_en='Class/Workshop'")


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0032_ensure_symmetry'),
    ]

    operations = [
        migrations.RunPython(
            update_class_to_class_workshop,
            reverse_update_class_to_class_workshop,
        ),
    ]
