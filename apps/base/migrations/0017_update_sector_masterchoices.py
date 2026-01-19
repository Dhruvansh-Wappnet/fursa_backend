from django.db import migrations


def forwards(apps, schema_editor):
    ChoiceType = apps.get_model("base", "ChoiceType")
    MasterChoice = apps.get_model("base", "MasterChoice")

    ct, _ = ChoiceType.objects.get_or_create(name="sector")

    # Update Arabic value for Shopping Mall / Commercial Complex
    mc = MasterChoice.objects.filter(
        choice_type=ct, value_en="Shopping Mall / Commercial Complex"
    ).first()
    if mc:
        mc.value_ar = "مجمع تجاري"
        mc.save()

    # Add new sector master choices if not present
    new_choices = [
        ("Cooperative Society", "جمعية تعاونية"),
        ("Volunteer Team", "فريق تطوعي"),
        ("Association", "جمعية"),
        ("Non-Profit", "غير ربحي"),
    ]
    for value_en, value_ar in new_choices:
        MasterChoice.objects.get_or_create(
            choice_type=ct, value_en=value_en, defaults={"value_ar": value_ar}
        )


def backwards(apps, schema_editor):
    ChoiceType = apps.get_model("base", "ChoiceType")
    MasterChoice = apps.get_model("base", "MasterChoice")

    try:
        ct = ChoiceType.objects.get(name="sector")
    except ChoiceType.DoesNotExist:
        return

    # Revert Arabic value back to previous value (as it existed before this migration)
    mc = MasterChoice.objects.filter(
        choice_type=ct, value_en="Shopping Mall / Commercial Complex"
    ).first()
    if mc:
        mc.value_ar = "مجمغ تجاري"
        mc.save()

    # Remove the added choices
    for value_en in [
        "Cooperative Society",
        "Volunteer Team",
        "Association",
        "Non-Profit",
    ]:
        MasterChoice.objects.filter(choice_type=ct, value_en=value_en).delete()


class Migration(migrations.Migration):

    dependencies = [("base", "0016_populate_org_user_names")]

    operations = [migrations.RunPython(forwards, backwards)]
