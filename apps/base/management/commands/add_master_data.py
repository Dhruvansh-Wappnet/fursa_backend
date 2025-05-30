from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.base.models import ChoiceType
from apps.base.models import MasterChoice


class Command(BaseCommand):
    help = "Append predefined values to the ChoiceType and MasterChoice tables without checking or removing existing data."

    def handle(self, *args, **kwargs):
        choice_data = {
            "learnserve_opportunity_interest": [
                {"value_en": "Children", "value_ar": "أطفال"},
                {"value_en": "Religious", "value_ar": "دينية"},
                {"value_en": "Tutoring", "value_ar": "دروس تقوية"},
                {"value_en": "Arts & Crafts Skills", "value_ar": "المهارات الفنية والحرفية"},
                {"value_en": "Design", "value_ar": "التصميم"},
                {"value_en": "Languages", "value_ar": "اللغات"},
                {"value_en": "Technology & Programming", "value_ar": "التقنية والبرمجة"},
                {
                    "value_en": "AI & Digital Transformation",
                    "value_ar": "الذكاء الاصطناعي والتحول الرقمي",
                },
                {"value_en": "Marketing & Media", "value_ar": "التسويق والإعلام"},
                {"value_en": "Self Development", "value_ar": "التنمية الذاتية"},
                {"value_en": "Financial Markets", "value_ar": "أسواق المال"},
                {"value_en": "Business Management", "value_ar": "إدارة الأعمال"},
                {"value_en": "Investment", "value_ar": "الاستثمار"},
                {"value_en": "Entrepreneurship", "value_ar": "ريادة الأعمال"},
                {"value_en": "Finance & Accounting", "value_ar": "المالية والمحاسبة"},
                {"value_en": "Law & Regulations", "value_ar": "القانون والأنظمة"},
                {"value_en": "Environment & Sustainability", "value_ar": "البيئة والاستدامة"},
                {"value_en": "Volunteering", "value_ar": "التطوع"},
                {"value_en": "Sports", "value_ar": "الرياضة"},
                {"value_en": "Nutrition", "value_ar": "التغذية"},
                {"value_en": "Educational Teaching", "value_ar": "التعليم التربوي"},
                {"value_en": "Family & Parenting", "value_ar": "الأسرة والتربية"},
                {"value_en": "Health", "value_ar": "الصحة"},
                {"value_en": "Consultations", "value_ar": "الاستشارات"},
                {"value_en": "Practical Training", "value_ar": "التدريب العملي"},
                {"value_en": "Training Camps", "value_ar": "المعسكرات التدريبية"},
                {"value_en": "Professional Development", "value_ar": "التطوير المهني"},
                {"value_en": "Theater & Acting", "value_ar": "المسرح والتمثيل"},
                {"value_en": "Writing", "value_ar": "الكتابة"},
                {"value_en": "Content Creation", "value_ar": "صناعة المحتوى"},
                {"value_en": "Culinary Arts", "value_ar": "فنون الطهي"},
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