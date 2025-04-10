from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.base.models import ChoiceType
from apps.base.models import MasterChoice


class Command(BaseCommand):
    help = "Populate the ChoiceType and MasterChoice tables with predefined values."

    def handle(self, *args, **kwargs):
        # Delete all existing entries before adding new ones
        self.stdout.write(
            self.style.WARNING("Deleting all existing ChoiceType and MasterChoice entries...")
        )
        MasterChoice.objects.all().delete()
        ChoiceType.objects.all().delete()
        self.stdout.write(self.style.SUCCESS("All existing entries deleted successfully."))

        choice_data = {
            "gender": [
                {"value_en": "Male", "value_ar": "ذكر"},
                {"value_en": "Female", "value_ar": "أنثى"},
                {"value_en": "Other", "value_ar": "آخر"},
            ],
            "learning_type": [
                {"value_en": "Workshops", "value_ar": "ورش العمل"},
                {"value_en": "Tutoring Classes", "value_ar": "دروس خصوصية"},
                {"value_en": "Sports Training", "value_ar": "التدريب الرياضي"},
                {"value_en": "Lectures", "value_ar": "محاضرات"},
                {"value_en": "Consultation Hours", "value_ar": "ساعات التشاور"},
            ],
            "learn_serve_format": [
                {"value_en": "Online", "value_ar": "متصل"},
                {"value_en": "In-person", "value_ar": "شخصيًا"},
                {"value_en": "Hybrid", "value_ar": "هجين"},
            ],
            "learn_serve_certificate_type": [
                {"value_en": "Forsa Certificate", "value_ar": "شهادة فورسا"},
                {"value_en": "Organizer Certificate", "value_ar": "شهادة المنظم"},
            ],
            "org_type": [
                {"value_en": "Volunteering Team", "value_ar": "فريق التطوع"},
                {"value_en": "Private", "value_ar": "خاص"},
                {"value_en": "Public", "value_ar": "عام"},
            ],
            "sponsor_type": [
                {"value_en": "Media", "value_ar": "وسائط"},
                {"value_en": "Official", "value_ar": "رسمي"},
                {"value_en": "Gold", "value_ar": "ذهب"},
                {"value_en": "Silver", "value_ar": "فضي"},
            ],
            "type_of_support": [
                {"value_en": "Volunteer", "value_ar": "متطوع"},
                {"value_en": "Logistics", "value_ar": "اللوجستية"},
                {"value_en": "Financial", "value_ar": "مالي"},
            ],
            "sector": [
                {"value_en": "Education", "value_ar": "تعليم"},
                {"value_en": "Health", "value_ar": "صحة"},
                {"value_en": "Environment", "value_ar": "بيئة"},
                {"value_en": "Community Service", "value_ar": "خدمة المجتمع"},
                {"value_en": "Social Development", "value_ar": "تنمية اجتماعية"},
            ],
            "event_type": [
                {"value_en": "Exhibition", "value_ar": "معرض"},
                {"value_en": "Carnivals", "value_ar": "كرنفال"},
                {"value_en": "Seminar", "value_ar": "ندوة"},
                {"value_en": "Sports Events", "value_ar": "الأحداث الرياضية"},
            ],
            "payment_status": [
                {"value_en": "Pending", "value_ar": "قيد الانتظار"},
                {"value_en": "Paid", "value_ar": "مدفوع"},
                {"value_en": "Refunded", "value_ar": "مسترد"},
                {"value_en": "Failed", "value_ar": "فشل الدفع"},
            ],
        }

        for choice_type_name, master_choices in choice_data.items():
            choice_type, created = ChoiceType.objects.get_or_create(name=choice_type_name)
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f"Created ChoiceType: {choice_type_name}")
                )

            for choice in master_choices:
                obj, created = MasterChoice.objects.get_or_create(
                    choice_type=choice_type,
                    value_en=choice["value_en"],
                    value_ar=choice["value_ar"],
                )
                if created:
                    self.stdout.write(self.style.SUCCESS(f"Added: {obj}"))
                else:
                    self.stdout.write(self.style.WARNING(f"Already exists: {obj}"))

        self.stdout.write(self.style.SUCCESS("MasterChoice data populated successfully!"))
