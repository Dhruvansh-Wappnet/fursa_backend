# Manually created on 2026-03-18
# Removes the "Request Date" field from the opportunity_deletion_approved
# and opportunity_deletion_rejected email templates (EN + AR).

from django.db import migrations


# ---------------------------------------------------------------------------
# New content (request_date removed)
# ---------------------------------------------------------------------------

APPROVED_EN_NEW = (
    '<p><strong>{{ user.get_full_name }}</strong></p>'
    '<p>Your request to delete the opportunity</p>'
    '<p><strong>{{ opportunity.title_en }}</strong></p>'
    '<p>has been approved and the opportunity has been successfully removed.</p>'
    '<p style="margin-left:0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p>'
    '<p style="margin-left:0;"><strong>Approval Date:</strong> {{ approval_date }}</p>'
    '<p>Thank you for using our platform.</p>'
    '<p>Best wishes<br>Forsa Team</p>'
)

APPROVED_AR_NEW = (
    '<p><strong>{{ user.get_full_name }}</strong></p>'
    '<p>لقد تمت الموافقة على طلبك لحذف الفرصة&nbsp;</p>'
    '<p><strong>{{ opportunity.title_en }}</strong></p>'
    '<p>وتمت إزالتها بنجاح</p>'
    '<p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:عنوان الفرصة</strong></p>'
    '<p style="margin-left:0;">&nbsp;{{ approval_date }} <strong>:تاريخ الموافقة</strong></p>'
    '<p>شكراً لك على استخدام منصتنا</p>'
    '<p>مع اطيب التمنيات<br>فريق فرصة</p>'
)

REJECTED_EN_NEW = (
    '<p><strong>{{ user.get_full_name }}</strong></p>'
    '<p>Your request to delete the opportunity&nbsp;</p>'
    '<p><strong>{{ opportunity.title_en }}</strong> has been rejected.</p>'
    '<p style="margin-left:0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p>'
    '<p style="margin-left:0;"><strong>Rejection Date:</strong> {{ rejection_date }}</p>'
    '<p style="margin-left:0;">{% if rejection_reason %}</p>'
    '<p style="margin-left:0;"><strong>Reason for Rejection:</strong> {{ rejection_reason }}</p>'
    '<p style="margin-left:0;">{% endif %}</p>'
    '<p>If you have any questions or need further clarification, please contact our support team.</p>'
    '<p>Best wishes<br>Forsa Team</p>'
)

REJECTED_AR_NEW = (
    '<p><strong>{{ user.get_full_name }}</strong></p>'
    '<p>&nbsp;لقد تم رفض طلبك لحذف الفرصة&nbsp;</p>'
    '<p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p>'
    '<p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:عنوان الفرصة</strong></p>'
    '<p style="margin-left:0;">&nbsp;{{ rejection_date }} <strong>:تاريخ الرفض</strong></p>'
    '<p style="margin-left:0;">{% if rejection_reason %}</p>'
    '<p style="margin-left:0;">&nbsp;{{ rejection_reason }} <strong>:سبب الرفض</strong></p>'
    '<p style="margin-left:0;">{% endif %}</p>'
    '<p>إذا كانت لديك أي أسئلة أو كنت بحاجة إلى توضيحات إضافية، يرجى التواصل مع فريق الدعم لدينا.</p>'
    '<p>مع اطيب التمنيات<br>فريق فرصة</p>'
)

# ---------------------------------------------------------------------------
# Old content (request_date present) — used for reverse migration
# ---------------------------------------------------------------------------

APPROVED_EN_OLD = (
    '<p><strong>{{ user.get_full_name }}</strong></p>'
    '<p>Your request to delete the opportunity</p>'
    '<p><strong>{{ opportunity.title_en }}</strong></p>'
    '<p>has been approved and the opportunity has been successfully removed.</p>'
    '<p style="margin-left:0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p>'
    '<p style="margin-left:0;"><strong>Request Date:</strong> {{ request_date }}</p>'
    '<p style="margin-left:0;"><strong>Approval Date:</strong> {{ approval_date }}</p>'
    '<p>Thank you for using our platform.</p>'
    '<p>Best wishes<br>Forsa Team</p>'
)

APPROVED_AR_OLD = (
    '<p><strong>{{ user.get_full_name }}</strong></p>'
    '<p>لقد تمت الموافقة على طلبك لحذف الفرصة&nbsp;</p>'
    '<p><strong>{{ opportunity.title_en }}</strong></p>'
    '<p>وتمت إزالتها بنجاح</p>'
    '<p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:عنوان الفرصة</strong></p>'
    '<p style="margin-left:0;">&nbsp;{{ request_date }} <strong>:تاريخ الطلب</strong></p>'
    '<p style="margin-left:0;">&nbsp;{{ approval_date }} <strong>:تاريخ الموافقة</strong></p>'
    '<p>شكراً لك على استخدام منصتنا</p>'
    '<p>مع اطيب التمنيات<br>فريق فرصة</p>'
)

REJECTED_EN_OLD = (
    '<p><strong>{{ user.get_full_name }}</strong></p>'
    '<p>Your request to delete the opportunity&nbsp;</p>'
    '<p><strong>{{ opportunity.title_en }}</strong> has been rejected.</p>'
    '<p style="margin-left:0;"><strong>Opportunity Title:</strong> {{ opportunity.title_en }}</p>'
    '<p style="margin-left:0;"><strong>Request Date:</strong> {{ request_date }}</p>'
    '<p style="margin-left:0;"><strong>Rejection Date:</strong> {{ rejection_date }}</p>'
    '<p style="margin-left:0;">{% if rejection_reason %}</p>'
    '<p style="margin-left:0;"><strong>Reason for Rejection:</strong> {{ rejection_reason }}</p>'
    '<p style="margin-left:0;">{% endif %}</p>'
    '<p>If you have any questions or need further clarification, please contact our support team.</p>'
    '<p>Best wishes<br>Forsa Team</p>'
)

REJECTED_AR_OLD = (
    '<p><strong>{{ user.get_full_name }}</strong></p>'
    '<p>&nbsp;لقد تم رفض طلبك لحذف الفرصة&nbsp;</p>'
    '<p>&nbsp;<strong>{{ opportunity.title_en }}</strong></p>'
    '<p style="margin-left:0;">&nbsp;{{ opportunity.title_en }} <strong>:عنوان الفرصة</strong></p>'
    '<p style="margin-left:0;">&nbsp;{{ request_date }} <strong>:تاريخ الطلب</strong></p>'
    '<p style="margin-left:0;">&nbsp;{{ rejection_date }} <strong>:تاريخ الرفض</strong></p>'
    '<p style="margin-left:0;">{% if rejection_reason %}</p>'
    '<p style="margin-left:0;">&nbsp;{{ rejection_reason }} <strong>:سبب الرفض</strong></p>'
    '<p style="margin-left:0;">{% endif %}</p>'
    '<p>إذا كانت لديك أي أسئلة أو كنت بحاجة إلى توضيحات إضافية، يرجى التواصل مع فريق الدعم لدينا.</p>'
    '<p>مع اطيب التمنيات<br>فريق فرصة</p>'
)


def remove_request_date(apps, schema_editor):
    EmailTemplate = apps.get_model('email_template', 'EmailTemplate')

    updates = [
        ('opportunity_deletion_approved', 'en', APPROVED_EN_NEW),
        ('opportunity_deletion_approved', 'ar', APPROVED_AR_NEW),
        ('opportunity_deletion_rejected', 'en', REJECTED_EN_NEW),
        ('opportunity_deletion_rejected', 'ar', REJECTED_AR_NEW),
    ]

    for name, language, new_content in updates:
        updated = EmailTemplate.objects.filter(name=name, language=language).update(
            content=new_content
        )
        status = "updated" if updated else "not found — skipped"
        print(f"[{name}] [{language}]: {status}")


def restore_request_date(apps, schema_editor):
    EmailTemplate = apps.get_model('email_template', 'EmailTemplate')

    updates = [
        ('opportunity_deletion_approved', 'en', APPROVED_EN_OLD),
        ('opportunity_deletion_approved', 'ar', APPROVED_AR_OLD),
        ('opportunity_deletion_rejected', 'en', REJECTED_EN_OLD),
        ('opportunity_deletion_rejected', 'ar', REJECTED_AR_OLD),
    ]

    for name, language, old_content in updates:
        updated = EmailTemplate.objects.filter(name=name, language=language).update(
            content=old_content
        )
        status = "restored" if updated else "not found — skipped"
        print(f"[{name}] [{language}]: {status}")


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0033_update_learn_serve_format_class_value'),
        ('email_template', '0012_alter_emailtemplate_name'),
    ]

    operations = [
        migrations.RunPython(
            remove_request_date,
            restore_request_date,
        ),
    ]
