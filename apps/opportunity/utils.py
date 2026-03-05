from __future__ import annotations

import os
import openpyxl
from io import BytesIO
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage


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


def generate_excel_download_url(
    queryset,
    serializer_instance,
    opportunity_id,
    headers,
    column_widths,
    filename,
    storage_folder,
    export_row_kwargs=None,
):
    export_row_kwargs = export_row_kwargs or {}
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = "Volunteers"

    worksheet.append(headers)

    for col, width in column_widths.items():
        worksheet.column_dimensions[col].width = width

    for item in queryset:
        row = serializer_instance.get_export_row(item, **export_row_kwargs)
        worksheet.append(row)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    file_path = os.path.join(
        settings.STORAGE_PATH,
        storage_folder,
        str(opportunity_id),
        filename,
    )

    if default_storage.exists(file_path):
        default_storage.delete(file_path)
    default_storage.save(file_path, ContentFile(buffer.getvalue()))
    return default_storage.url(file_path)
