"""
Test script for emergency contact fields functionality
Run with: python manage.py shell < test_emergency_contact.py
"""

from datetime import date, timedelta
from django.test import TestCase
from apps.authentication.models import CustomUser as User
from apps.authentication.serializers import UserSerializer
from apps.authentication.constants import UserType
from apps.base.models import ChoiceType, MasterChoice

# Test 1: Verify emergency_contact_relationship choices exist
print("\n=== Test 1: Checking emergency contact relationship choices ===")
try:
    choice_type = ChoiceType.objects.get(name='emergency_contact_relationship')
    relationships = MasterChoice.objects.filter(choice_type=choice_type)
    print(f"✓ Found {relationships.count()} relationship choices:")
    for rel in relationships:
        print(f"  - {rel.value_en} / {rel.value_ar}")
except ChoiceType.DoesNotExist:
    print("✗ ERROR: emergency_contact_relationship ChoiceType not found!")

# Test 2: Test validation for under-18 volunteer WITHOUT emergency contact
print("\n=== Test 2: Testing under-18 volunteer without emergency contact (should fail) ===")
dob_under_18 = date.today() - timedelta(days=365*15)  # 15 years old
data_under_18_no_emergency = {
    'first_name': 'Minor',
    'last_name': 'Volunteer',
    'email': 'minor_test@example.com',
    'password': 'Test@123',
    'user_type': UserType.VOLUNTEERS,
    'dob': dob_under_18.isoformat(),
}
serializer = UserSerializer(data=data_under_18_no_emergency)
if not serializer.is_valid():
    print("✓ Validation failed as expected:")
    for field, errors in serializer.errors.items():
        print(f"  - {field}: {errors}")
else:
    print("✗ ERROR: Validation should have failed!")

# Test 3: Test validation for under-18 volunteer WITH all emergency contact fields
print("\n=== Test 3: Testing under-18 volunteer with complete emergency contact (should pass) ===")
try:
    # Get a valid relationship choice
    choice_type = ChoiceType.objects.get(name='emergency_contact_relationship')
    relationship = MasterChoice.objects.filter(choice_type=choice_type).first()
    
    data_under_18_with_emergency = {
        'first_name': 'Minor',
        'last_name': 'Volunteer',
        'email': 'minor_complete@example.com',
        'password': 'Test@123',
        'user_type': UserType.VOLUNTEERS,
        'dob': dob_under_18.isoformat(),
        'emergency_contact_name': 'Parent Name',
        'emergency_contact_phone': '12345678',
        'emergency_contact_country_code': '+965',
        'emergency_contact_civil_id': '234567890123',  # Valid: 12 digits starting with 2
        'emergency_contact_relationship': relationship.id,
    }
    serializer = UserSerializer(data=data_under_18_with_emergency)
    if serializer.is_valid():
        print("✓ Validation passed as expected")
        # Note: Not creating the user to avoid cluttering the database
    else:
        print("✗ ERROR: Validation should have passed!")
        for field, errors in serializer.errors.items():
            print(f"  - {field}: {errors}")
except Exception as e:
    print(f"✗ ERROR: {e}")

# Test 4: Test validation for over-18 volunteer WITHOUT emergency contact (should pass)
print("\n=== Test 4: Testing over-18 volunteer without emergency contact (should pass) ===")
dob_over_18 = date.today() - timedelta(days=365*25)  # 25 years old
data_over_18_no_emergency = {
    'first_name': 'Adult',
    'last_name': 'Volunteer',
    'email': 'adult_test@example.com',
    'password': 'Test@123',
    'user_type': UserType.VOLUNTEERS,
    'dob': dob_over_18.isoformat(),
}
serializer = UserSerializer(data=data_over_18_no_emergency)
if serializer.is_valid():
    print("✓ Validation passed as expected")
else:
    print("✗ ERROR: Validation should have passed!")
    for field, errors in serializer.errors.items():
        print(f"  - {field}: {errors}")

# Test 5: Test invalid civil ID format
print("\n=== Test 5: Testing invalid civil ID format (should fail) ===")
try:
    choice_type = ChoiceType.objects.get(name='emergency_contact_relationship')
    relationship = MasterChoice.objects.filter(choice_type=choice_type).first()
    
    data_invalid_civil_id = {
        'first_name': 'Minor',
        'last_name': 'Volunteer',
        'email': 'minor_invalid_civil@example.com',
        'password': 'Test@123',
        'user_type': UserType.VOLUNTEERS,
        'dob': dob_under_18.isoformat(),
        'emergency_contact_name': 'Parent Name',
        'emergency_contact_phone': '12345678',
        'emergency_contact_country_code': '+965',
        'emergency_contact_civil_id': '123456789012',  # Invalid: starts with 1
        'emergency_contact_relationship': relationship.id,
    }
    serializer = UserSerializer(data=data_invalid_civil_id)
    if not serializer.is_valid():
        print("✓ Validation failed as expected:")
        if 'emergency_contact_civil_id' in serializer.errors:
            print(f"  - emergency_contact_civil_id: {serializer.errors['emergency_contact_civil_id']}")
    else:
        print("✗ ERROR: Validation should have failed for invalid civil ID!")
except Exception as e:
    print(f"✗ ERROR: {e}")

# Test 6: Test edge case - exactly 18 years old (should NOT require emergency contact)
print("\n=== Test 6: Testing exactly 18 years old (should NOT require emergency contact) ===")
dob_exactly_18 = date.today() - timedelta(days=365*18)
data_exactly_18 = {
    'first_name': 'Just',
    'last_name': 'Eighteen',
    'email': 'exactly18@example.com',
    'password': 'Test@123',
    'user_type': UserType.VOLUNTEERS,
    'dob': dob_exactly_18.isoformat(),
}
serializer = UserSerializer(data=data_exactly_18)
if serializer.is_valid():
    print("✓ Validation passed as expected (18 is adult, no emergency contact required)")
else:
    print("✗ ERROR: Validation should have passed!")
    for field, errors in serializer.errors.items():
        print(f"  - {field}: {errors}")

print("\n=== All Tests Complete ===")
