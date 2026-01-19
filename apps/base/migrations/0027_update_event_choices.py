# Generated migration to update event-related master choices

from django.db import migrations


def update_event_choices(apps, schema_editor):
    """Add new choices to event_interest and event_type, and update event_participation_type"""
    ChoiceType = apps.get_model('base', 'ChoiceType')
    MasterChoice = apps.get_model('base', 'MasterChoice')
    
    # Add new choice to event_interest
    event_interest_type = ChoiceType.objects.get(name='event_interest')
    MasterChoice.objects.get_or_create(
        choice_type=event_interest_type,
        value_en='Scientific',
        defaults={'value_ar': 'علمي'}
    )
    
    # Add new choices to event_type
    event_type = ChoiceType.objects.get(name='event_type')
    new_event_types = [
        {'value_en': 'Program', 'value_ar': 'برنامج'},
        {'value_en': 'Scholarship', 'value_ar': 'منحة'},
        {'value_en': 'Training', 'value_ar': 'تدريب'},
        {'value_en': 'Show', 'value_ar': 'عرض'},
    ]
    
    for choice_data in new_event_types:
        MasterChoice.objects.get_or_create(
            choice_type=event_type,
            value_en=choice_data['value_en'],
            defaults={'value_ar': choice_data['value_ar']}
        )
    
    # Update event_participation_type value_ar
    event_participation_type = ChoiceType.objects.get(name='event_participation_type')
    try:
        free_event_choice = MasterChoice.objects.get(
            choice_type=event_participation_type,
            value_en='Free Event (Registration Required)'
        )
        free_event_choice.value_ar = 'فعالية مجانية(التسجيل مطلوب)'
        free_event_choice.save()
    except MasterChoice.DoesNotExist:
        # If it doesn't exist, create it with the correct value
        MasterChoice.objects.create(
            choice_type=event_participation_type,
            value_en='Free Event (Registration Required)',
            value_ar='فعالية مجانية(التسجيل مطلوب)'
        )


def reverse_update_event_choices(apps, schema_editor):
    """Reverse the changes made by update_event_choices"""
    ChoiceType = apps.get_model('base', 'ChoiceType')
    MasterChoice = apps.get_model('base', 'MasterChoice')
    
    # Remove the added event_interest choice
    event_interest_type = ChoiceType.objects.get(name='event_interest')
    MasterChoice.objects.filter(
        choice_type=event_interest_type,
        value_en='Scientific'
    ).delete()
    
    # Remove the added event_type choices
    event_type = ChoiceType.objects.get(name='event_type')
    event_types_to_remove = ['Program', 'Scholarship', 'Training', 'Show']
    MasterChoice.objects.filter(
        choice_type=event_type,
        value_en__in=event_types_to_remove
    ).delete()
    
    # Revert event_participation_type value_ar back to original
    event_participation_type = ChoiceType.objects.get(name='event_participation_type')
    try:
        free_event_choice = MasterChoice.objects.get(
            choice_type=event_participation_type,
            value_en='Free Event (Registration Required)'
        )
        free_event_choice.value_ar = 'فعالية مجانية(التجيل مطلوب)'
        free_event_choice.save()
    except MasterChoice.DoesNotExist:
        pass


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0026_delete_obsolete_email_templates'),
    ]

    operations = [
        migrations.RunPython(update_event_choices, reverse_update_event_choices),
    ]
