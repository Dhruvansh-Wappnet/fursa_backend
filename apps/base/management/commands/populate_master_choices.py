from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.base.models import ChoiceType
from apps.base.models import MasterChoice


class Command(BaseCommand):
    help = "Populate the ChoiceType and MasterChoice tables with predefined values, appending new data and removing outdated data."

    def handle(self, *args, **kwargs):
        choice_data = {
            "gender": [
                {"value_en": "Male", "value_ar": "ذكر"},
                {"value_en": "Female", "value_ar": "أنثى"},
                {"value_en": "Other", "value_ar": "آخر"},
            ],
            "learning_type": [
                {"value_en": "Workshops", "value_ar": "ورش العمل"},
                {"value_en": "Internship", "value_ar": "التدريب الداخلي"},
                {"value_en": "Tutoring Classes", "value_ar": "دروس خصوصية"},
                {"value_en": "Sports Training", "value_ar": "التدريب الرياضي"},
                {"value_en": "Lectures", "value_ar": "محاضرات"},
                {"value_en": "Consultation Hours", "value_ar": "ساعات التشاور"},
            ],
            "learn_serve_format": [
                {"value_en": "Online", "value_ar": "متصل"},
                {"value_en": "In-person", "value_ar": "شخصيًا"},
            ],
            "learn_serve_certificate_type": [
                {"value_en": "Forsa Certificate", "value_ar": "شهادة فورسا"},
                {"value_en": "Organization Certificate", "value_ar": "شهادة المنظمة"},
            ],
            "org_type": [
                {"value_en": "Volunteering Team", "value_ar": "فريق التطوع"},
                {"value_en": "Private", "value_ar": "خاص"},
                {"value_en": "Public", "value_ar": "عام"},
            ],
            "sponsor_type": [
                {"value_en": "Financial Support", "value_ar": "الدعم المالي"},
                {"value_en": "In-Kind Support", "value_ar": "الدعم العيني"},
                {"value_en": "Media Support", "value_ar": "الدعم الإعلامي"},
            ],
            "type_of_support": [
                {"value_en": "Technical  Media Support", "value_ar": "الدعم الفني للوسائط"},
                {"value_en": "Logistical Support", "value_ar": "الدعم اللوجستي"},
                {"value_en": "Incentive Support", "value_ar": "دعم الحوافز"},
                {"value_en": "Legal Support", "value_ar": "الدعم القانوني"},
                {"value_en": "Gold", "value_ar": "ذهب"},
                {"value_en": "Silver", "value_ar": "فضي"},
                {"value_en": "Bronze", "value_ar": "برونزية"},
                {"value_en": "Media", "value_ar": "إعلامي"},
            ],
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
            ],
            "event_type": [
                {"value_en": "Exhibition and Carnivals", "value_ar": "المعرض والكرنفالات"},
                {"value_en": "Camps", "value_ar": "المعسكرات"},
                {"value_en": "Seminar", "value_ar": "ندوة"},
                {"value_en": "Sports Activities", "value_ar": "الأنشطة الرياضية"},
            ],
            "payment_status": [
                {"value_en": "Pending", "value_ar": "قيد الانتظار"},
                {"value_en": "Paid", "value_ar": "مدفوع"},
                {"value_en": "Refunded", "value_ar": "مسترد"},
                {"value_en": "Failed", "value_ar": "فشل الدفع"},
            ],
            "opportunity_gender": [
                {"value_en": "Male", "value_ar": "ذكر"},
                {"value_en": "Female", "value_ar": "أنثى"},
                {"value_en": "Both", "value_ar": "كلاهما"},
            ],
            "volunteer_opportunity_interest": [
                {"value_en": "Health", "value_ar": "الصحة"},
                {"value_en": "Community Care", "value_ar": "رعاية مجتمعية"},
                {"value_en": "Environment", "value_ar": "البيئة"},
                {"value_en": "Relief", "value_ar": "إغاثي"},
                {"value_en": "Child and Orphan Support", "value_ar": "دعم الأطفال والأيتام"},
                {"value_en": "Service", "value_ar": "خدمي"},
                {"value_en": "Retirees", "value_ar": "متقاعدين"},
                {"value_en": "Arts and Culture", "value_ar": "فن وثقافة"},
                {"value_en": "Legal", "value_ar": "قانوني"},
                {"value_en": "Financial", "value_ar": "مالي"},
                {"value_en": "Sports", "value_ar": "رياضي"},
                {"value_en": "Animal Care", "value_ar": "حيوانات"},
                {"value_en": "Safety and Security", "value_ar": "الأمن والسلامة"},
                {"value_en": "General", "value_ar": "عام"},
                {"value_en": "Technology", "value_ar": "تقني"},
                {"value_en": "Social", "value_ar": "اجتماعي"},
                {"value_en": "Psychological", "value_ar": "نفسي"},
                {"value_en": "Religious", "value_ar": "ديني"},
                {"value_en": "Organizational", "value_ar": "تنظيمي"},
            ],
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
            ],
            "event_interest": [
                {"value_en": "General", "value_ar": "عام"},
                {"value_en": "Artistic", "value_ar": "فني"},
                {"value_en": "Sports", "value_ar": "رياضي"},
                {"value_en": "Children", "value_ar": "أطفال"},
                {"value_en": "Food", "value_ar": "طعام"},
                {"value_en": "Cultural", "value_ar": "ثقافي"},
                {"value_en": "Religious", "value_ar": "ديني"},
                {"value_en": "Cars", "value_ar": "سيارات"},
                {"value_en": "Real Estate", "value_ar": "عقارات"},
                {"value_en": "Perfumes", "value_ar": "عطور"},
                {"value_en": "Health", "value_ar": "صحي"},
                {"value_en": "Economic", "value_ar": "اقتصادي"},
                {"value_en": "Employment", "value_ar": "وظيفي"},
                {"value_en": "Anime", "value_ar": "أنمي"},
                {"value_en": "Interior Design", "value_ar": "تصميم داخلي"},
                {"value_en": "Handicrafts", "value_ar": "حرفي"},
                {"value_en": "Universities", "value_ar": "جامعات"},
                {"value_en": "Environmental", "value_ar": "بيئي"},
                {"value_en": "Technological", "value_ar": "تقني"},
                {"value_en": "Entertainment", "value_ar": "ترفيهي"},
            ],
            "user_interest": [
                {"value_en": "Arts", "value_ar": "الفنون"},
                {"value_en": "Culture", "value_ar": "الثقافة"},
                {"value_en": "Sports & Health", "value_ar": "الرياضة والصحة"},
                {"value_en": "Education & Learning", "value_ar": "التعليم والمعرفة"},
                {"value_en": "Business & Economy", "value_ar": "الأعمال والاقتصاد"},
                {"value_en": "Design", "value_ar": "التصميم"},
                {"value_en": "Environment & Sustainability", "value_ar": "البيئة والاستدامة"},
                {"value_en": "Technology", "value_ar": "التقنية"},
                {"value_en": "Animals", "value_ar": "الحيوانات"},
                {"value_en": "Entrepreneurship", "value_ar": "ريادة الأعمال"},
                {"value_en": "Volunteer", "value_ar": "تطوع"},
            ],
        }

        # Track all choice types in the script
        script_choice_types = set(choice_data.keys())

        # Process each choice type and its master choices
        for choice_type_name, master_choices in choice_data.items():
            choice_type, created = ChoiceType.objects.get_or_create(name=choice_type_name)
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f"Created ChoiceType: {choice_type_name}")
                )

            # Get all existing MasterChoice entries for this ChoiceType
            existing_choices = MasterChoice.objects.filter(choice_type=choice_type)
            script_choices = {
                (choice["value_en"], choice["value_ar"]) for choice in master_choices
            }

            # Delete MasterChoice entries not in the script
            for existing_choice in existing_choices:
                if (existing_choice.value_en, existing_choice.value_ar) not in script_choices:
                    self.stdout.write(
                        self.style.WARNING(f"Deleting outdated: {existing_choice}")
                    )
                    existing_choice.delete()

            # Add or skip MasterChoice entries from the script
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

        # Delete ChoiceType entries not in the script
        outdated_choice_types = ChoiceType.objects.exclude(name__in=script_choice_types)
        for choice_type in outdated_choice_types:
            self.stdout.write(
                self.style.WARNING(f"Deleting outdated ChoiceType: {choice_type.name}")
            )
            choice_type.delete()

        self.stdout.write(self.style.SUCCESS("MasterChoice data populated successfully!"))
