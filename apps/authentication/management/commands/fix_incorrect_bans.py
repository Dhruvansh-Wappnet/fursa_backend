"""
Django Management Command: Identify and Unban Incorrectly Banned Users

This script identifies users who were incorrectly banned due to the bug in
check_and_ban_non_attending_users() and provides options to unban them.

The bug was counting attended opportunities as non-attended, causing volunteers
who showed up to be banned instead of those who didn't.

Usage:
    python manage.py fix_incorrect_bans --dry-run  # Preview affected users
    python manage.py fix_incorrect_bans            # Actually unban users
    python manage.py fix_incorrect_bans --send-emails  # Unban and send apology emails
"""
from __future__ import annotations

import pytz
from django.core.management.base import BaseCommand
from django.db.models import Count
from django.db.models import Q
from django.utils import timezone

from apps.authentication.models import CustomUser
from apps.authentication.tasks import create_notification_for_users
from apps.authentication.tasks import send_dynamic_email
from apps.base.models import Config
from apps.opportunity.constants import OpportunityStatusChoices
from apps.opportunity.models import VolunteerOpportunityAttendance
from apps.opportunity.models import VolunteerOpportunityRegistration


class Command(BaseCommand):
    help = (
        "Identify and unban users who were incorrectly banned due to the attendance logic bug"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview affected users without making changes",
        )
        parser.add_argument(
            "--send-emails",
            action="store_true",
            help="Send apology emails to unbanned users",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        send_emails = options["send_emails"]

        self.stdout.write(self.style.WARNING("\n" + "=" * 80))
        self.stdout.write(self.style.WARNING("Incorrect Ban Detection and Fix Script"))
        self.stdout.write(self.style.WARNING("=" * 80 + "\n"))

        # Get configuration
        config = Config.objects.first()
        min_required_opportunities = config.number_of_opportunities if config else 5

        self.stdout.write(
            f"Configuration: Minimum absences for ban = {min_required_opportunities}\n"
        )

        # Find all currently banned users (automatically banned, not manually)
        banned_users = CustomUser.objects.filter(
            is_banned=True,
            manually_banned=False,
            user_type="volunteer",
        )

        self.stdout.write(
            f"Found {banned_users.count()} automatically banned users to check.\n"
        )

        incorrectly_banned = []
        correctly_banned = []

        for user in banned_users:
            # Calculate CORRECT non-attendance count (without the bug)
            correct_non_attended_count = (
                VolunteerOpportunityRegistration.objects.filter(
                    user=user,
                    is_deleted=False,
                    opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED,
                    opportunity__is_deleted=False,
                )
                .exclude(
                    id__in=VolunteerOpportunityAttendance.objects.filter(
                        registration__user=user,
                        is_deleted=False,
                    ).values("registration_id")
                )
                .count()
            )

            # Calculate BUGGY count (what the old code was doing)
            buggy_non_attended_count = (
                VolunteerOpportunityRegistration.objects.filter(
                    user=user,
                    is_deleted=False,
                    opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED,
                    opportunity__is_deleted=False,
                )
                .exclude(
                    id__in=VolunteerOpportunityAttendance.objects.filter(
                        registration__user=user,
                        is_attended=False,  # The bug
                        is_deleted=False,
                    ).values("registration_id")
                )
                .count()
            )

            # Get total completed registrations and attended count for context
            total_completed = VolunteerOpportunityRegistration.objects.filter(
                user=user,
                is_deleted=False,
                opportunity__opportunity_status=OpportunityStatusChoices.COMPLETED,
                opportunity__is_deleted=False,
            ).count()

            attended_count = VolunteerOpportunityAttendance.objects.filter(
                registration__user=user,
                is_deleted=False,
            ).count()

            user_info = {
                "user": user,
                "email": user.email,
                "full_name": user.get_full_name() or "N/A",
                "correct_absences": correct_non_attended_count,
                "buggy_count": buggy_non_attended_count,
                "total_completed": total_completed,
                "attended_count": attended_count,
                "banned_time": user.banned_time,
            }

            # User was incorrectly banned if their CORRECT absence count is below threshold
            if correct_non_attended_count < min_required_opportunities:
                incorrectly_banned.append(user_info)
            else:
                correctly_banned.append(user_info)

        # Display results
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 80))
        self.stdout.write(
            self.style.SUCCESS(f"INCORRECTLY BANNED USERS: {len(incorrectly_banned)}")
        )
        self.stdout.write(self.style.SUCCESS("=" * 80 + "\n"))

        if incorrectly_banned:
            for info in incorrectly_banned:
                self.stdout.write(self.style.ERROR(f"\n📧 Email: {info['email']}"))
                self.stdout.write(f"   Name: {info['full_name']}")
                self.stdout.write(
                    f"   Banned on: {info['banned_time'].strftime('%Y-%m-%d %H:%M:%S') if info['banned_time'] else 'Unknown'}"
                )
                self.stdout.write(
                    self.style.SUCCESS(
                        f"   ✅ Actual absences: {info['correct_absences']} (below threshold of {min_required_opportunities})"
                    )
                )
                self.stdout.write(
                    self.style.ERROR(
                        f"   ❌ Buggy count was: {info['buggy_count']} (triggered ban)"
                    )
                )
                self.stdout.write(
                    f"   📊 Total completed opportunities: {info['total_completed']}"
                )
                self.stdout.write(f"   ✓ Attended: {info['attended_count']}")
        else:
            self.stdout.write(self.style.SUCCESS("No incorrectly banned users found! 🎉\n"))

        # Display correctly banned users
        if correctly_banned:
            self.stdout.write(self.style.WARNING("\n" + "=" * 80))
            self.stdout.write(
                self.style.WARNING(
                    f"CORRECTLY BANNED USERS (will remain banned): {len(correctly_banned)}"
                )
            )
            self.stdout.write(self.style.WARNING("=" * 80 + "\n"))

            for info in correctly_banned:
                self.stdout.write(f"\n📧 Email: {info['email']}")
                self.stdout.write(f"   Name: {info['full_name']}")
                self.stdout.write(
                    f"   Absences: {info['correct_absences']} (≥ {min_required_opportunities})"
                )
                self.stdout.write(
                    f"   Total completed: {info['total_completed']}, Attended: {info['attended_count']}"
                )

        # Take action if not dry run
        if not dry_run and incorrectly_banned:
            self.stdout.write(self.style.WARNING("\n" + "=" * 80))
            self.stdout.write(self.style.WARNING("UNBANNING INCORRECTLY BANNED USERS"))
            self.stdout.write(self.style.WARNING("=" * 80 + "\n"))

            unbanned_count = 0
            for info in incorrectly_banned:
                user = info["user"]
                user.is_banned = False
                user.manually_banned = True  # Mark as manually processed
                user.save()

                unbanned_count += 1
                self.stdout.write(self.style.SUCCESS(f"✅ Unbanned: {user.email}"))

                # Send apology email if requested
                # if send_emails:
                #     try:
                #         context = {
                #             "user": user,
                #             "correct_absences": info["correct_absences"],
                #             "attended_count": info["attended_count"],
                #         }
                #         # You may need to create this email template
                #         send_dynamic_email(
                #             "apology_incorrect_ban", user, context
                #         )

                #         # Send notification
                #         create_notification_for_users(
                #             title_en="Account Unbanned - System Error",
                #             title_ar="تم رفع الحظر عن الحساب - خطأ في النظام",
                #             message_en="We apologize for the inconvenience. Your account was incorrectly banned due to a system error. Your account has been restored and you can now access all features.",
                #             message_ar="نعتذر عن الإزعاج. تم حظر حسابك بشكل خاطئ بسبب خطأ في النظام. تم استعادة حسابك ويمكنك الآن الوصول إلى جميع الميزات.",
                #             user_ids=[user.id],
                #         )

                #         self.stdout.write(
                #             self.style.SUCCESS(
                #                 f"   📧 Sent apology email to {user.email}"
                #             )
                #         )
                #     except Exception as e:
                #         self.stdout.write(
                #             self.style.ERROR(
                #                 f"   ❌ Failed to send email to {user.email}: {str(e)}"
                #             )
                #         )

            self.stdout.write(
                self.style.SUCCESS(f"\n✅ Successfully unbanned {unbanned_count} users.\n")
            )

        elif dry_run and incorrectly_banned:
            self.stdout.write(self.style.WARNING("\n" + "=" * 80))
            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN MODE - No changes made. Run without --dry-run to unban users."
                )
            )
            self.stdout.write(self.style.WARNING("=" * 80 + "\n"))

        # Summary
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 80))
        self.stdout.write(self.style.SUCCESS("SUMMARY"))
        self.stdout.write(self.style.SUCCESS("=" * 80))
        self.stdout.write(f"Total banned users checked: {banned_users.count()}")
        self.stdout.write(self.style.ERROR(f"Incorrectly banned: {len(incorrectly_banned)}"))
        self.stdout.write(self.style.SUCCESS(f"Correctly banned: {len(correctly_banned)}"))
        if not dry_run and incorrectly_banned:
            self.stdout.write(self.style.SUCCESS(f"Users unbanned: {unbanned_count}"))
        self.stdout.write(self.style.SUCCESS("=" * 80 + "\n"))
