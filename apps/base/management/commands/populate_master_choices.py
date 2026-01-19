from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.base.models import ChoiceType
from apps.base.models import MasterChoice


class Command(BaseCommand):
    help = "Populates MasterChoice and ChoiceType models with initial data"

    def handle(self, *args, **options):
        data = {
            "gender": [
                {"value_en": "Male", "value_ar": "ذكر"},
                {"value_en": "Female", "value_ar": "أنثى"},
            ],
            "learning_type": [
                {"value_en": "Course", "value_ar": "دورة"},
                {"value_en": "Class", "value_ar": "درس"},
                {"value_en": "Consultation", "value_ar": "استشارة"},
                {"value_en": "Internship", "value_ar": "تدريب عملي"},
            ],
            "learn_serve_format": [
                {"value_en": "ONLINE", "value_ar": "عن بعد"},
                {"value_en": "IN PERSON", "value_ar": "حضوري"},
            ],
            "learn_serve_certificate_type": [
                {"value_en": "Forsa Certificate", "value_ar": "شهادة فرصة"},
                {"value_en": "Organizer’s Certificate", "value_ar": "شهادة المنظم"},
            ],
            "org_type": [
                {"value_en": "Volunteer Team", "value_ar": "فريق تطوعي"},
                {"value_en": "Private", "value_ar": "خاص"},
                {"value_en": "Public", "value_ar": "عام"},
            ],
            "sponsor_type": [
                {"value_en": "Financial sponsor", "value_ar": "رعاية مالية"},
                {"value_en": "Supporting Partner", "value_ar": "شريك داعم"},
                {"value_en": "Media sponsor", "value_ar": "رعاية إعلامية"},
            ],
            "type_of_support": [
                {"value_en": "Logistical Support", "value_ar": "الدعم اللوجستي"},
                {"value_en": "Gold", "value_ar": "ذهبي"},
                {"value_en": "Silver", "value_ar": "فضي"},
                {"value_en": "Bronze", "value_ar": "برونزي"},
                {"value_en": "Incentive Gifts", "value_ar": "هدية تحفيزية"},
                {"value_en": "Equipment and Tools", "value_ar": "معدات وأدوات"},
                {"value_en": "Services", "value_ar": "خدمات"},
                {"value_en": "Media", "value_ar": "إعلامي"},
                {"value_en": "Other", "value_ar": "آخر"},
            ],
            "sector": [
                {"value_en": "Government Sector", "value_ar": "الحكومي"},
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
                {"value_en": "Shopping Mall / Commercial Complex", "value_ar": "مجمع تجاري"},
                {"value_en": "Food & Nutrition", "value_ar": "التغذيه"},
                {"value_en": "Energy", "value_ar": "الطاقه"},
                {"value_en": "Services", "value_ar": "الخدمات"},
                {"value_en": "Legal / Law", "value_ar": "القانون"},
                {"value_en": "Technology", "value_ar": "التكنولوجيا"},
                {"value_en": "Media & Communication", "value_ar": "الاعلام"},
                {"value_en": "Logistics", "value_ar": "اللوجستي"},
                {"value_en": "Cooperative Society", "value_ar": "جمعية تعاونية"},
                {"value_en": "Volunteer Team", "value_ar": "فريق تطوعي"},
                {"value_en": "Association", "value_ar": "جمعية"},
                {"value_en": "Non-Profit", "value_ar": "غير ربحي"},
            ],
            "opportunity_gender": [
                {"value_en": "Male", "value_ar": "ذكر"},
                {"value_en": "Female", "value_ar": "أنثى"},
                {"value_en": "Both", "value_ar": "كلاهما"},
            ],
            "event_type": [
                {"value_en": "Expo & Carnival", "value_ar": "معارض ومهرجانات"},
                {"value_en": "Camps", "value_ar": "المعسكرات"},
                {"value_en": "Hub", "value_ar": "مساحة"},
                {"value_en": "Sport Activity", "value_ar": "أنشطة رياضية"},
                {"value_en": "Entertainment", "value_ar": "ترفيه"},
                {"value_en": "Workshop", "value_ar": "ورش عمل"},
                {"value_en": "Competitions", "value_ar": "مسابقات"},
                {"value_en": "Program", "value_ar": "برنامج"},
                {"value_en": "Scholarship", "value_ar": "منحة"},
                {"value_en": "Training", "value_ar": "تدريب"},
                {"value_en": "Show", "value_ar": "عرض"},
            ],
            "payment_status": [
                {"value_en": "Pending", "value_ar": "قيد الانتظار"},
                {"value_en": "Paid", "value_ar": "مدفوع"},
                {"value_en": "Refunded", "value_ar": "مسترد"},
                {"value_en": "Failed", "value_ar": "فشل الدفع"},
            ],
            "volunteer_opportunity_interest": [
                {"value_en": "Community Service", "value_ar": "خدمة مجتمعية"},
                {"value_en": "Arts & Creativity", "value_ar": "الفنون والابداع"},
                {"value_en": "Local Emergencies", "value_ar": "طوارئ محليه"},
                {
                    "value_en": "Event Management & Organization",
                    "value_ar": "تنظيم واداره الفعاليات",
                },
                {"value_en": "Professional", "value_ar": "مهني"},
                {"value_en": "Ramadan Activities", "value_ar": "رمضانيات"},
                {"value_en": "Charity Work", "value_ar": "أعمال خيرية"},
                {"value_en": "Kids", "value_ar": "أطفال"},
                {"value_en": "Health", "value_ar": "الصحة"},
                {"value_en": "Environment", "value_ar": "البيئة"},
                {"value_en": "Relief", "value_ar": "إغاثي"},
                {"value_en": "Retirees", "value_ar": "متقاعدين"},
                {"value_en": "Sports", "value_ar": "رياضي"},
                {"value_en": "Animal Care", "value_ar": "حيوانات"},
                {"value_en": "Safety and Security", "value_ar": "الأمن والسلامة"},
                {"value_en": "General", "value_ar": "عام"},
                {"value_en": "Technology", "value_ar": "تقني"},
                {"value_en": "Religious", "value_ar": "ديني"},
            ],
            "learnserve_opportunity_interest": [
                {"value_en": "Kids", "value_ar": "أطفال"},
                {
                    "value_en": "Marketing & Content Creation",
                    "value_ar": "التسويق وصناعة المحتوى",
                },
                {"value_en": "Business & Finance", "value_ar": "الأعمال والمال"},
                {"value_en": "Other", "value_ar": "اخري"},
                {"value_en": "Nutrition & Culinary Arts", "value_ar": "التغذية وفنون الطهي"},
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
                {"value_en": "Self Development", "value_ar": "التنمية الذاتية"},
                {"value_en": "Law & Regulations", "value_ar": "القانون والأنظمة"},
                {"value_en": "Environment & Sustainability", "value_ar": "البيئة والاستدامة"},
                {"value_en": "Sports", "value_ar": "الرياضة"},
                {"value_en": "Family & Parenting", "value_ar": "الأسرة والتربية"},
                {"value_en": "Health", "value_ar": "الصحة"},
                {"value_en": "Practical Training", "value_ar": "التدريب العملي"},
                {"value_en": "Theater & Acting", "value_ar": "المسرح والتمثيل"},
                {"value_en": "Writing", "value_ar": "الكتابة"},
            ],
            "event_interest": [
                {"value_en": "Arts & Culture", "value_ar": "فني وثقافي"},
                {"value_en": "Kids", "value_ar": "أطفال"},
                {"value_en": "Food / Nutrition", "value_ar": "طعام/تغذية"},
                {"value_en": "Furniture", "value_ar": "اثاث"},
                {"value_en": "Books", "value_ar": "كتب"},
                {"value_en": "Trips / Travel", "value_ar": "رحلات"},
                {"value_en": "General", "value_ar": "عام"},
                {"value_en": "Sports", "value_ar": "رياضي"},
                {"value_en": "Cultural", "value_ar": "ثقافي"},
                {"value_en": "Religious", "value_ar": "ديني"},
                {"value_en": "Cars", "value_ar": "سيارات"},
                {"value_en": "Perfumes", "value_ar": "عطور"},
                {"value_en": "Health", "value_ar": "صحي"},
                {"value_en": "Economic", "value_ar": "اقتصادي"},
                {"value_en": "Employment", "value_ar": "وظيفي"},
                {"value_en": "Anime", "value_ar": "أنمي"},
                {"value_en": "Handicrafts", "value_ar": "حرفي"},
                {"value_en": "Environmental", "value_ar": "بيئي"},
                {"value_en": "Technological", "value_ar": "تقني"},
                {"value_en": "Entertainment", "value_ar": "ترفيهي"},
                {"value_en": "Real Estate", "value_ar": "عقاري"},
                {"value_en": "Sea & Desert", "value_ar": "بحر/ بر"},
                {"value_en": "Academic", "value_ar": "أكاديمي"},
                {"value_en": "Scientific", "value_ar": "علمي"},
            ],
            "user_interest": [
                {"value_en": "Kids", "value_ar": "أطفال"},
                {"value_en": "Arts and Culture", "value_ar": "الثقافة والفنون"},
                {"value_en": "Sports & Health", "value_ar": "الرياضة والصحة"},
                {"value_en": "Education & Learning", "value_ar": "التعليم والمعرفة"},
                {"value_en": "Business & Economy", "value_ar": "الأعمال والاقتصاد"},
                {"value_en": "Design", "value_ar": "التصميم"},
                {"value_en": "Environment & Sustainability", "value_ar": "البيئة والاستدامة"},
                {"value_en": "Technology", "value_ar": "التقنية"},
                {"value_en": "Animals", "value_ar": "الحيوانات"},
                {"value_en": "Volunteer", "value_ar": "تطوع"},
            ],
            "event_attendance_type": [
                {"value_en": "Subscription", "value_ar": "الاشتراك"},
                {"value_en": "Fixed Date Entry", "value_ar": "إدخال تاريخ ثابت"},
                {"value_en": "Flexible One-Day Entry", "value_ar": "دخول مرن ليوم واحد"},
            ],
            "filter-type": [
                {"value_en": "Volunteer", "value_ar": "تطوع"},
                {"value_en": "Course", "value_ar": "دورة"},
                {"value_en": "Class", "value_ar": "درس"},
                {"value_en": "Internship", "value_ar": "تدريب عملي"},
                {"value_en": "Consultation", "value_ar": "استشارة"},
            ],
            "event_participation_type": [
                {"value_en": "Paid Event", "value_ar": "فعالية مدفوعة"},
                {"value_en": "Free Event", "value_ar": "فعالية مجانية"},
                {
                    "value_en": "Free Event (Registration Required)",
                    "value_ar": "فعالية مجانية(التسجيل مطلوب)",
                },
            ],
            "emergency_contact_relationship": [
                {"value_en": "Mother", "value_ar": "الأم"},
                {"value_en": "Grandfather", "value_ar": "الجد"},
                {"value_en": "Father", "value_ar": "الأب"},
                {"value_en": "Grandmother", "value_ar": "الجدة"},
                {"value_en": "Brother", "value_ar": "الأخ"},
                {"value_en": "Sister", "value_ar": "الأخت"},
                {"value_en": "Uncle", "value_ar": "العم"},
                {"value_en": "Aunt", "value_ar": "العمة"},
                {"value_en": "Maternal Uncle", "value_ar": "الخال"},
                {"value_en": "Maternal Aunt", "value_ar": "الخالة"},
            ],
        }

        for choice_type_name, choices in data.items():
            choice_type, created = ChoiceType.objects.get_or_create(name=choice_type_name)
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f"Created ChoiceType: {choice_type_name}")
                )
            else:
                self.stdout.write(f"ChoiceType already exists: {choice_type_name}")

            for choice_data in choices:
                master_choice, created = MasterChoice.objects.get_or_create(
                    choice_type=choice_type,
                    value_en=choice_data["value_en"],
                    defaults={"value_ar": choice_data["value_ar"]},
                )
                if created:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'  Created MasterChoice: {choice_data["value_en"]}'
                        )
                    )
                else:
                    # Update value_ar if it's different? The user said "don't create the same data (duplicacy)",
                    # but usually updating existing records to match the desired state is good practice.
                    # However, the user specifically said "if the db already having the data then don't create the same data".
                    # get_or_create handles this.
                    if master_choice.value_ar != choice_data["value_ar"]:
                        master_choice.value_ar = choice_data["value_ar"]
                        master_choice.save()
                        self.stdout.write(
                            self.style.WARNING(
                                f'  Updated MasterChoice: {choice_data["value_en"]}'
                            )
                        )
                    else:
                        self.stdout.write(
                            f'  MasterChoice already exists: {choice_data["value_en"]}'
                        )

        self.stdout.write(
            self.style.SUCCESS("Successfully populated MasterChoice and ChoiceType")
        )
