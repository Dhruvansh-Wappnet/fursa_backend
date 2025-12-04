from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.base.models import ChoiceType
from apps.base.models import MasterChoice


class Command(BaseCommand):
    help = "Append predefined values to the ChoiceType and MasterChoice tables without checking or removing existing data."

    def handle(self, *args, **kwargs):
        choice_data = {
            "sector": [
                {"value_en": "Banks", "value_ar": "البنوك"},
                {"value_en": "Insurance", "value_ar": "التأمين"},
                {"value_en": "Investment Companies", "value_ar": "شركات الاستثمار"},
                {"value_en": "Financing Companies", "value_ar": "شركات التمويل"},
                {
                    "value_en": "Financial Technology (FinTech)",
                    "value_ar": "التقنية المالية (FinTech)",
                },
                {"value_en": "Trade / Commerce", "value_ar": "التجارة"},
                {"value_en": "Healthcare", "value_ar": "الصحه"},
                {"value_en": "Education", "value_ar": "التعليم"},
                {"value_en": "Agriculture", "value_ar": "الزراعه"},
                {
                    "value_en": "Construction & Real Estate",
                    "value_ar": "قطاع البناء والعقارات",
                },
                {"value_en": "Industry / Manufacturing", "value_ar": "قطاع الصناعه"},
                {"value_en": "Furniture", "value_ar": "الأثاث"},
                {"value_en": "Shopping Mall / Commercial Complex", "value_ar": "مجمغ تجاري"},
                {"value_en": "Food & Nutrition", "value_ar": "التغذيه"},
                {"value_en": "Energy", "value_ar": "الطاقه"},
                {"value_en": "Services", "value_ar": "الخدمات"},
                {"value_en": "Legal / Law", "value_ar": "القانون"},
                {"value_en": "Technology", "value_ar": "التكنولوجيا"},
                {"value_en": "Media & Communication", "value_ar": "الاعلام"},
                {"value_en": "Logistics", "value_ar": "اللوجستي"},
                {"value_en": "Government Sector", "value_ar": "الحكومي"},
            ]
        }

        # Process each choice type and its master choices
        for choice_type_name, master_choices in choice_data.items():
            choice_type, created = ChoiceType.objects.get_or_create(name=choice_type_name)
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f"Created ChoiceType: {choice_type_name}")
                )

            # Add MasterChoice entries from the script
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

        self.stdout.write(self.style.SUCCESS("MasterChoice data appended successfully!"))
