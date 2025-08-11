# core/management/commands/load_faq_data.py
from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.faq.models import FAQ


class Command(BaseCommand):
    help = "Load predefined FAQ entries into the database"

    def handle(self, *args, **kwargs):
        faq_data = [
            {
                "question_en": 'What is "Forsa"?',
                "question_ar": 'ما هي منصة "فرصة"؟',
                "answer_en": (
                    '"Forsa" is an innovative platform aimed at promoting a culture of volunteering and '
                    "empowering individuals to find volunteer opportunities that match their interests and aspirations. "
                    "It acts as a bridge connecting volunteers with organizations and volunteer teams in need of support across various fields."
                ),
                "answer_ar": (
                    ' "فرصة" هي منصة مبتكرة تهدف إلى تعزيز ثقافة التطوع وتمكين الأفراد من إيجاد فرص تطوعية تتناسب مع اهتماماتهم وتطلعاتهم. '
                    "تعمل كجسر يربط المتطوعين بالمنظمات والفرق التطوعية التي تحتاج للدعم في مختلف المجالات."
                ),
            },
            {
                "question_en": 'What can you do as a volunteer on "Forsa"?',
                "question_ar": 'ما الذي يمكنك فعله كمتطوع فرد عبر منصة "فرصة"؟',
                "answer_en": (
                    "<ol>"
                    "<li>Join volunteer opportunities based on your interests, with your volunteer hours recorded in your profile.</li>"
                    "<li>Volunteer using your personal or professional skills; your time will be counted as an organizer.</li>"
                    "<li>Launch your own initiatives (for those 21 and above) after obtaining official approvals.</li>"
                    "<li>Participate in free workshops and training courses and receive accredited certificates.</li>"
                    "<li>Benefit from free services (consultations, education, sports...) provided by expert volunteers.</li>"
                    "<li>Evaluate activities and help improve volunteering experience.</li>"
                    "<li>Share your ideas on the “Forsa Community” page to gain support from sponsoring entities.</li>"
                    "<li>Document achievements: hours, certificates, and initiatives in your profile.</li>"
                    "<li>Display accredited courses from the platform or partner entities in your personal profile.</li>"
                    "<li>Compete among the top 10 volunteers on the “Achievements” page and earn a badge.</li>"
                    "</ol>"
                ),
                "answer_ar": (
                    "<ol>"
                    "<li>الانضمام إلى الفرص التطوعية حسب اهتماماتك، مع احتساب ساعات التطوع في ملفك الشخصي.</li>"
                    "<li>التطوع بمهاراتك الشخصية أو المهنية، وسيُحسب وقتك كمنظّم.</li>"
                    "<li>إنشاء مبادراتك الخاصة (لمن هم فوق 21 عامًا) بعد الحصول على الموافقات الرسمية.</li>"
                    "<li>المشاركة في ورش عمل ودورات تدريبية مجانية والحصول على شهادات معتمدة.</li>"
                    "<li>الاستفادة من خدمات مجانية (استشارات، تعليم، رياضة...) مقدمة من خبراء متطوعين.</li>"
                    "<li>تقييم الأنشطة والمساهمة في تحسين تجربة التطوع.</li>"
                    '<li>مشاركة أفكارك في صفحة "مجتمع فرصة" للحصول على دعم الجهات الراعية.</li>'
                    "<li>توثيق الإنجازات: الساعات، الشهادات، والمبادرات في ملفك الشخصي.</li>"
                    "<li>عرض الدورات المعتمدة من المنصة أو الجهات المقدمة داخل الملف الخاص بك.</li>"
                    '<li>التنافس ضمن أفضل 10 متطوعين في صفحة "الإنجازات" والحصول على شارة.</li>'
                    "</ol>"
                ),
            },
            {
                "question_en": 'What Volunteer Teams can do via "Forsa"?',
                "question_ar": 'ما الذي يمكن للفرق التطوعية فعله عبر منصة "فرصة"؟',
                "answer_en": (
                    "<ol>"
                    "<li>Launch initiatives and recruit qualified volunteers.</li>"
                    "<li>Organize courses that serve the community.</li>"
                    '<li>Display events and activities in the "Events" section of the platform, whether they are free or paid.'
                    "<br>• Note: For paid events, a symbolic commission of 0.500 KWD per participant is charged to support the platform's sustainability."
                    "<br>• If the event requires an official license, a copy of the approved license must be attached when submitting the event.</li>"
                    "<li>Compete in the 'Achievements' section and earn badges based on the number of opportunities you've organized.</li>"
                    "<li>Document performance through a dedicated profile with detailed statistics.</li>"
                    "</ol>"
                ),
                "answer_ar": (
                    "<ol>"
                    "<li>إطلاق مبادرات واستقطاب متطوعين مؤهلين.</li>"
                    "<li>تنظيم ورش وفعاليات تعليمية مجتمعية.</li>"
                    "<li>عرض الفعاليات المتنوعة من خلال قسم الفعاليات داخل المنصة، سواء كانت الفعالية مجانية أو مدفوعة."
                    "<br>• ملاحظة: في الفعاليات المدفوعة، تُحتسب عمولة رمزية قدرها 0.500 دينار كويتي عن كل مشارك، دعمًا لاستدامة المنصة."
                    "<br>• عند إدراج فعالية تتطلب ترخيصًا رسميًا، يجب إرفاق نسخة من الترخيص المعتمد.</li>"
                    "<li>التنافس ضمن أفضل 10 فرق تطوعية، مع شارات مميزة.</li>"
                    "<li>توثيق الأداء من خلال ملف خاص يعرض الإحصائيات.</li>"
                    "</ol>"
                ),
            },
            {
                "question_en": 'What organization can do via "Forsa"?',
                "question_ar": 'ما الذي يمكن للمنظمات والشركات فعله عبر منصة "فرصة"؟',
                "answer_en": (
                    "<ol>"
                    "<li>Launch initiatives and recruit qualified volunteers.</li>"
                    "<li>Organize courses that serve the community.</li>"
                    '<li>Display events and activities in the "Events" section of the platform, whether they are free or paid.'
                    "<br>• Note: For paid events, a symbolic commission of 0.500 KWD per participant is charged to support the platform's sustainability."
                    "<br>• If the event requires an official license, a copy of the approved license must be attached when submitting the event.</li>"
                    '<li>Support and help implement volunteer ideas from the "Forsa Community."</li>'
                    "<li>Access volunteer profiles to select the most suitable candidates.</li>"
                    "<li>Compete in the 'Achievements' section and earn badges based on the number of opportunities you've organized or sponsored.</li>"
                    "<li>Document performance through a profile showcasing key statistics (opportunities, hours, partnerships, etc.).</li>"
                    "</ol>"
                ),
                "answer_ar": (
                    "<ol>"
                    "<li>إطلاق المبادرات واستقطاب المتطوعين المؤهلين حسب المهارات.</li>"
                    "<li>تنظيم ورش وبرامج تدريبية تخدم المجتمع.</li>"
                    "<li>عرض فعاليات وأنشطه في قسم الفعاليات داخل المنصة، سواء كانت الفعالية مجانية أو مدفوعة."
                    "<br>• ملاحظة: في الفعاليات المدفوعة، تُحتسب عمولة رمزية قدرها 0.500 دينار كويتي عن كل مشارك، دعمًا لاستدامة المنصة."
                    "<br>• عند إدراج فعالية تتطلب ترخيصًا رسميًا، يجب إرفاق نسخة من الترخيص المعتمد.</li>"
                    '<li>تبني ودعم أفكار المتطوعين من "مجتمع فرصة" وتحويلها لمشاريع واقعية.</li>'
                    "<li>الوصول إلى ملفات المتطوعين لاختيار الأنسب.</li>"
                    '<li>التنافس في صفحة "الإنجازات" والحصول على شارات للمبادرات النشطة.</li>'
                    "<li>توثيق الأداء عبر ملف تعريفي يعرض إحصائيات دقيقة (فرص، ساعات، شراكات...).</li>"
                    "</ol>"
                ),
            },
            {
                "question_en": "What are the available volunteering fields?",
                "question_ar": "ما هي مجالات التطوع المتاحة؟",
                "answer_en": (
                    "<ol>"
                    "<li>Charitable (e.g., aid distribution)</li>"
                    "<li>Emergency response (e.g., disaster relief)</li>"
                    "<li>Organizational (e.g., event coordination)</li>"
                    "<li>Professional (e.g., specialized services)</li>"
                    "<li>Consultations, courses, and experiences in various fields</li>"
                    "</ol>"
                ),
                "answer_ar": (
                    "• المجالات تشمل:"
                    "<ul>"
                    "<li>خيرية (مثل توزيع المساعدات).</li>"
                    "<li>إغاثية (الاستجابة للكوارث).</li>"
                    "<li>تنظيمية (تنظيم فعاليات ومبادرات).</li>"
                    "<li>مهنية (تقديم خدمات تخصصية).</li>"
                    "<li>استشارات، دورات، وخبرات في مختلف المجالات.</li>"
                    "</ul>"
                ),
            },
            {
                "question_en": "What are the registration requirements?",
                "question_ar": "ما هي معايير التسجيل في المنصة؟",
                "answer_en": "Registration is open to everyone Kuwaiti citizens and residents aged 7 years and above.",
                "answer_ar": "• التسجيل متاح للجميع كويتي أو مقيم ولكل من بلغ 7 سنوات فأكثر.",
            },
            {
                "question_en": "Can children participate?",
                "question_ar": "هل يمكن للأطفال المشاركة؟",
                "answer_en": "Yes, children can join with parental attendance, and only in age-appropriate opportunities (clearly stated with each opportunity).",
                "answer_ar": "• نعم، يمكن للأطفال المشاركة بشرط حضور ولي الأمر، وذلك في الفرص المخصصة لفئتهم العمرية، حيث يتم توضيح العمر المناسب لكل فرصة عند عرضها.",
            },
            {
                "question_en": "What are the conditions for launching personal initiatives?",
                "question_ar": "ما هي شروط إطلاق المبادرات للأفراد؟",
                "answer_en": (
                    "• Conditions include:"
                    "<ul>"
                    "<li>Age must be over 21.</li>"
                    "<li>Must obtain necessary approvals, licenses, and sponsorships.</li>"
                    "<li>The idea will be reviewed and approved by the platform team, then published.</li>"
                    "</ul>"
                ),
                "answer_ar": (
                    "• يُمكن للمتطوعين اقتراح مبادرات بشرط:"
                    "<ul>"
                    "<li>أن يكون العمر فوق 21 عامًا.</li>"
                    "<li>الحصول على الموافقات والتراخيص والرعاية اللازمة.</li>"
                    "<li>تمر الفكرة بتقييم وموافقة من فريق المنصة.</li>"
                    "</ul>"
                ),
            },
            {
                "question_en": "Can people with disabilities participate?",
                "question_ar": "هل يمكن للأشخاص ذوي الهمم المشاركة؟",
                "answer_en": "Yes, provided the activities are compatible with their needs and an inclusive environment is available to ensure full participation.",
                "answer_ar": "• نعم، بشرط توافق الأنشطة مع احتياجاتهم وتتوفر بيئة شاملة لضمان مشاركتهم الفعالة.",
            },
            {
                "question_en": "Can non-Arabic speakers join?",
                "question_ar": "هل يمكن للأشخاص الناطقين بلغات أخرى المشاركة؟",
                "answer_en": "Yes, participation is open to everyone, though some opportunities may require Arabic proficiency depending on the activity.",
                "answer_ar": "نعم، المشاركة متاحة للجميع، لكن بعض الفرص قد تتطلب إتقان اللغة العربية حسب طبيعة النشاط.",
            },
            {
                "question_en": "Can I cancel my registration after signing up?",
                "question_ar": "هل يمكن الاعتذار عن المشاركة بعد التسجيل؟",
                "answer_en": 'Yes, you can cancel by clicking "Unregister." It\'s preferred to notify the organizer in advance to ensure continuity.',
                "answer_ar": "نعم، من خلال الضغط على إلغاء التسجيل ويفضل إبلاغ المنظم مسبقًا بوقت كافٍ لضمان الاستمرارية.",
            },
            {
                "question_en": "What is expected from volunteers, companies, and teams?",
                "question_ar": "ما المتوقع من المتطوعين، الشركات، والفرق التطوعية؟",
                "answer_en": (
                    "• <strong>Volunteers:</strong> Commitment, effectiveness, and respect."
                    "<br>• <strong>Companies:</strong> Provide sponsorship or resources for initiatives."
                    "<br>• <strong>Teams:</strong> Share initiatives and coordinate with the platform."
                ),
                "answer_ar": (
                    "• <strong>المتطوعون:</strong> الالتزام، الفعالية، الاحترام."
                    "<br>• <strong>الشركات:</strong> تقديم رعاية أو موارد للمبادرات."
                    "<br>• <strong>الفرق:</strong> مشاركة المبادرات والتنسيق مع المنصة."
                ),
            },
            {
                "question_en": "How can I propose a volunteer idea?",
                "question_ar": "كيف يمكنني طرح فكرة تطوعية؟",
                "answer_en": 'Via the "Forsa Community" page, click "Share" then choose "Idea or Idea needs fund."',
                "answer_ar": 'من خلال صفحة "مجتمع فرصة"، عبر الضغط على "شارك" واختيار "فكرة أو فكرة تحتاج دعم".',
            },
            {
                "question_en": "Can a volunteer be removed or replaced?",
                "question_ar": "هل يمكن الاستغناء عن متطوع أو إضافة متطوع آخر؟",
                "answer_en": "Yes, based on actual needs or performance evaluation.",
                "answer_ar": "نعم، حسب الاحتياج الفعلي أو تقييم الأداء.",
            },
            {
                "question_en": "How are achievements calculated?",
                "question_ar": "كيف تُحسب إنجازات التطوع؟",
                "answer_en": (
                    "• After participation, the opportunity organizer will record your attendance either manually or by scanning your unique code, and your hours will be added automatically."
                    "<br>• For organizers and trainers: organizing hours are counted as volunteer hours."
                ),
                "answer_ar": (
                    '• بعد المشاركة، يقوم منظم الفرصة بتسجيل حضورك يدوياً أو من خلال "مسح" لرمزك الخاص، وتُضاف ساعاتك تلقائياً.'
                    "<br>• للمنظمين والمدربين: تُحسب ساعات التنظيم كساعات تطوع."
                ),
            },
            {
                "question_en": "About certificates?",
                "question_ar": "بخصوص الشهادات؟",
                "answer_en": "After completing a course and confirming attendance, your certificate will appear digitally in your profile.",
                "answer_ar": "بعد إتمام الدورة وتأكيد الحضور من المنظم، تُعرض الشهادة إلكترونياً في ملفك الشخصي.",
            },
            {
                "question_en": "How can organizations support us?",
                "question_ar": "كيف يمكن للمنظمات دعمنا؟",
                "answer_en": 'Organizations can submit a sponsorship offer through the "Sponsors" page on the platform (Join Our Partners), where you can choose the type of support that suits you. The dedicated team will contact you after reviewing the request.',
                "answer_ar": 'من خلال تقديم عرض الرعاية عبر صفحة "الرعاة" على المنصة (انضم لشركائنا)، حيث يمكنكم اختيار نوع الدعم المناسب وسيتم التواصل معكم من قبل الفريق المختص بعد مراجعة الطلب.',
            },
        ]

        created_count = 0
        for faq in faq_data:
            obj, created = FAQ.objects.get_or_create(
                question_en=faq["question_en"],
                defaults={
                    "question_ar": faq["question_ar"],
                    "answer_en": faq["answer_en"],
                    "answer_ar": faq["answer_ar"],
                },
            )
            if created:
                created_count += 1

        self.stdout.write(self.style.SUCCESS(f"{created_count} FAQ(s) created successfully."))
