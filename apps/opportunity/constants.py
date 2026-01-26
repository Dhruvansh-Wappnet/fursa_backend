from __future__ import annotations

from django.db import models


class LanguageChoices(models.TextChoices):
    ENGLISH = "en", "English"
    ARABIC = "ar", "Arabic"


class OpportunityStatusChoices(models.TextChoices):
    UPCOMING = "upcoming", "Upcoming"
    INPROGRESS = "inprogress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class AttendanceStatusChoices(models.TextChoices):
    PENDING = "PENDING", "Pending"
    ENTRY = "ENTRY", "Entry Recorded"
    EXIT = "EXIT", "Exit Recorded"
    COMPLETED = "COMPLETED", "Completed"


class NationalityChoices(models.TextChoices):
    KUWAITIS = "kuwaitis", "Kuwaitis"
    ALL = "all", "All"
    OTHER = "other", "Other"


class DeletionStatusChoices(models.TextChoices):
    NOT_REQUESTED = "not_requested", "Not Requested"
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


# Interest mapping for different opportunity types
# INTEREST_MAPPING = {
#     "Volunteering": {
#         "Volunteer": [
#             "General",
#             "Relief",
#             "Local Emergency",
#             "Environmental",
#             "Religious",
#             "Ramadan Activities",
#             "Charity work",
#             "Community service",
#             "Event Management & Organization",
#         ],
#         "Learn & Share": [],
#         "Events": [],
#     },
#     "Animals": {
#         "Volunteer": ["General", "Animal care", "Environmental", "Local Emergency", "Relief"],
#         "Learn & Share": ["Environment & sustainability"],
#         "Events": ["General", "Environmental"],
#     },
#     "Technology": {
#         "Volunteer": ["General", "Technical", "Professional"],
#         "Learn & Share": [
#             "Technology & Programming",
#             "Ai & digital transformation",
#             "Marketing & content creation",
#         ],
#         "Events": ["General", "Technology", "Professional"],
#     },
#     "Environment & Sustainability": {
#         "Volunteer": [
#             "General",
#             "Environmental",
#             "Animal care",
#             "Emergency",
#             "Local",
#             "Relief",
#         ],
#         "Learn & Share": ["Environment & sustainability", "Self-development"],
#         "Events": [
#             "General",
#             "Environmental",
#             "Sea & desert",
#             "Trips/Travel",
#             "Food/Nutrition",
#         ],
#     },
#     "Design": {
#         "Volunteer": ["General", "Arts & Creativity", "Event Management & Organization"],
#         "Learn & Share": ["Design", "Arts & handicrafts", "Marketing & content creation"],
#         "Events": [
#             "General",
#             "Arts & culture",
#             "Handicrafts",
#             "Perfumes",
#             "Furniture",
#             "Entertainment",
#             "Anime",
#         ],
#     },
#     "Business & Economy": {
#         "Volunteer": ["Professional", "Technical", "Event organization & management"],
#         "Learn & Share": [
#             "Marketing & content creation",
#             "Business & finance",
#             "Laws and regulations",
#         ],
#         "Events": ["Economic", "Professional", "Real estate", "Cars", "Perfumes"],
#     },
#     "Education & Learning": {
#         "Volunteer": [
#             "General",
#             "General",
#             "Community service",
#             "Event Management & Organization",
#         ],
#         "Learn & Share": [
#             "Religious",
#             "Tutoring",
#             "Family & parenting",
#             "Languages",
#             "Self-development",
#             "Nutrition & culinary arts",
#             "Laws and regulations",
#             "Other",
#         ],
#         "Events": ["General", "Academic", "Books", "Technology", "Professional"],
#     },
#     "Sports & Health": {
#         "Volunteer": ["General", "Sports", "Health", "Local Emergency", "Relief"],
#         "Learn & Share": ["Sports", "Health", "Nutrition & culinary arts", "Self-development"],
#         "Events": ["General", "Sports", "Health", "Trips/Travel", "Sea & desert"],
#     },
#     "Arts & Culture": {
#         "Volunteer": [
#             "General",
#             "Arts & Creativity",
#             "Event Management & Organization",
#             "Religious",
#             "Ramadan activities",
#         ],
#         "Learn & Share": [
#             "Arts & handicrafts",
#             "Writing",
#             "Design",
#             "Family & parenting",
#             "Theater & acting",
#             "Writing",
#             "Marketing & Content Creation",
#         ],
#         "Events": [
#             "General",
#             "Arts & culture",
#             "Handicrafts",
#             "Anime",
#             "Entertainment",
#             "Religious",
#         ],
#     },
#     "Kids": {
#         "Volunteer": ["General", "Kids"],
#         "Learn & Share": ["Kids"],
#         "Events": ["General", "Kids"],
#     },
# }
