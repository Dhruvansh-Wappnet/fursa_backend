from __future__ import annotations


def get_volunteer_emergency_contact_row(user, registration):
    """
    Helper function to calculate age at registration and return emergency contact fields
    for Excel downloads. Returns a list of strings.
    """
    is_minor = False
    if user and user.dob and registration and registration.registration_date:
        reg_date = registration.registration_date.date()
        age_at_reg = (
            reg_date.year
            - user.dob.year
            - ((reg_date.month, reg_date.day) < (user.dob.month, user.dob.day))
        )
        is_minor = age_at_reg < 18

    return [
        user.civil_id or "-" if user else "-",
        user.emergency_contact_name or "-" if is_minor else "-",
        (
            (user.emergency_contact_country_code or "")
            + " "
            + (user.emergency_contact_phone or "")
            if user and user.emergency_contact_phone
            else "-"
        )
        if is_minor
        else "-",
        user.emergency_contact_civil_id or "-" if is_minor else "-",
        (
            user.emergency_contact_relationship.value_en
            if user and user.emergency_contact_relationship
            else "-"
        )
        if is_minor
        else "-",
    ]
