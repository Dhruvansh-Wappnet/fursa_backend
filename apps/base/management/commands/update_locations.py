from django.core.management.base import BaseCommand
from apps.opportunity.models import VolunteerOpportunity, LearnServeOpportunity
from apps.opportunity.serializers import fetch_location_from_google_api


class Command(BaseCommand):
    help = "Update location_en and location_ar fields for all opportunities using their latitude and longitude."

    def handle(self, *args, **kwargs):
        self.stdout.write(self.style.WARNING("Starting location update for all opportunities..."))

        # Update Volunteer Opportunities
        volunteer_opportunities = VolunteerOpportunity.objects.filter(
            latitude__isnull=False, longitude__isnull=False
        )
        for opportunity in volunteer_opportunities:
            if not opportunity.location_en or not opportunity.location_ar:
                location_en, location_ar = fetch_location_from_google_api(
                    opportunity.latitude, opportunity.longitude
                )
                opportunity.location_en = location_en
                opportunity.location_ar = location_ar
                opportunity.save()
                self.stdout.write(
                    self.style.SUCCESS(f"Updated VolunteerOpportunity ID {opportunity.id}")
                )

        # Update Learn & Serve Opportunities
        learn_serve_opportunities = LearnServeOpportunity.objects.filter(
            latitude__isnull=False, longitude__isnull=False
        )
        for opportunity in learn_serve_opportunities:
            if not opportunity.location_en or not opportunity.location_ar:
                location_en, location_ar = fetch_location_from_google_api(
                    opportunity.latitude, opportunity.longitude
                )
                opportunity.location_en = location_en
                opportunity.location_ar = location_ar
                opportunity.save()
                self.stdout.write(
                    self.style.SUCCESS(f"Updated LearnServeOpportunity ID {opportunity.id}")
                )

        self.stdout.write(self.style.SUCCESS("Location update completed successfully!"))
