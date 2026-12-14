"""FB-35: tests for admin oversight and donation reporting."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing, FoodRequest
from core.reports import donation_statistics


class AdminOversightTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_superuser(
            username="fb35_admin",
            email="fb35_admin@example.com",
            password="TestPassword123!",
        )
        cls.donor = User.objects.create_user(
            username="fb35_donor",
            email="fb35_donor@example.com",
            password="TestPassword123!",
            role=User.Role.DONOR,
        )
        cls.recipient = User.objects.create_user(
            username="fb35_recipient",
            email="fb35_recipient@example.com",
            password="TestPassword123!",
            role=User.Role.RECIPIENT,
        )

    def make_listing(self, title, status=FoodListing.Status.AVAILABLE, days=2):
        return FoodListing.objects.create(
            donor=self.donor,
            title=title,
            category="Bakery",
            quantity=2,
            location="Harrow, London",
            collection_deadline=timezone.now() + timedelta(days=days),
            status=status,
        )

    def make_one_of_each(self):
        self.make_listing("FB35 Available")
        self.make_listing("FB35 Reserved", status=FoodListing.Status.UNAVAILABLE)
        self.make_listing("FB35 Collected", status=FoodListing.Status.COMPLETED)
        self.make_listing("FB35 Expired", status=FoodListing.Status.EXPIRED, days=-1)

    # ---------- access control (AC1, AC10) ----------

    def test_logged_out_user_is_sent_to_admin_login(self):
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("admin:login"), response.url)

    def test_donor_and_recipient_cannot_open_admin(self):
        for user in (self.donor, self.recipient):
            self.client.force_login(user)
            for name in ("admin:index", "admin:core_foodlisting_changelist"):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 302, name)
                self.assertIn(reverse("admin:login"), response.url, name)

    def test_superuser_can_open_admin_pages(self):
        self.client.force_login(self.admin_user)
        for name in (
            "admin:index",
            "admin:accounts_user_changelist",
            "admin:core_foodlisting_changelist",
            "admin:core_foodrequest_changelist",
        ):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)

    # ---------- viewing records (AC2, AC3, AC4) ----------

    def test_user_list_shows_roles(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("admin:accounts_user_changelist"))
        self.assertContains(response, "fb35_donor")
        self.assertContains(response, "Donor")
        self.assertContains(response, "Recipient")

    def test_listing_list_shows_donor_location_and_status(self):
        self.make_listing("FB35 Bread")
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("admin:core_foodlisting_changelist"))
        self.assertContains(response, "FB35 Bread")
        self.assertContains(response, "fb35_donor")
        self.assertContains(response, "Harrow, London")
        self.assertContains(response, "Available")

    def test_request_list_shows_recipient_listing_and_status(self):
        listing = self.make_listing("FB35 Soup")
        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.PENDING,
        )
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("admin:core_foodrequest_changelist"))
        self.assertContains(response, "FB35 Soup")
        self.assertContains(response, "fb35_recipient")
        self.assertContains(response, "Pending")

    # ---------- search and filters (AC5, AC6) ----------

    def test_listings_can_be_searched_and_filtered(self):
        self.make_one_of_each()
        self.client.force_login(self.admin_user)
        url = reverse("admin:core_foodlisting_changelist")

        response = self.client.get(url, {"q": "Reserved"})
        titles = [l.title for l in response.context["cl"].result_list]
        self.assertEqual(titles, ["FB35 Reserved"])

        response = self.client.get(url, {"status__exact": "completed"})
        titles = [l.title for l in response.context["cl"].result_list]
        self.assertEqual(titles, ["FB35 Collected"])

    def test_requests_can_be_filtered_by_status(self):
        first = self.make_listing("FB35 One")
        second = self.make_listing("FB35 Two")
        FoodRequest.objects.create(
            recipient=self.recipient, food_listing=first,
            status=FoodRequest.Status.PENDING,
        )
        FoodRequest.objects.create(
            recipient=self.recipient, food_listing=second,
            status=FoodRequest.Status.REJECTED,
        )
        self.client.force_login(self.admin_user)
        response = self.client.get(
            reverse("admin:core_foodrequest_changelist"),
            {"status__exact": "rejected"},
        )
        listings = [r.food_listing.title for r in response.context["cl"].result_list]
        self.assertEqual(listings, ["FB35 Two"])

    # ---------- reporting (AC7, AC8, AC9) ----------

    def test_statistics_count_each_status(self):
        self.make_one_of_each()
        self.assertEqual(
            donation_statistics(),
            {"total": 4, "available": 1, "reserved": 1,
             "collected": 1, "expired": 1},
        )

    def test_available_listing_past_deadline_counts_as_expired(self):
        self.make_listing("FB35 Late", days=-1)
        stats = donation_statistics()
        self.assertEqual(stats["available"], 0)
        self.assertEqual(stats["expired"], 1)

    def test_statistics_follow_current_records(self):
        listing = self.make_listing("FB35 Changing")
        self.assertEqual(donation_statistics()["available"], 1)
        listing.status = FoodListing.Status.COMPLETED
        listing.save()
        stats = donation_statistics()
        self.assertEqual(stats["available"], 0)
        self.assertEqual(stats["collected"], 1)

    def test_report_is_shown_on_admin_listing_page(self):
        self.make_one_of_each()
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("admin:core_foodlisting_changelist"))
        self.assertContains(response, "Donation report")
        self.assertEqual(response.context["donation_stats"]["total"], 4)


class AdminProtectsHistoryTests(TestCase):
    """Admins can monitor completed donations but not change them (FB-38)."""

    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_superuser(
            username="fb35_admin2",
            email="fb35_admin2@example.com",
            password="TestPassword123!",
        )
        cls.donor = User.objects.create_user(
            username="fb35_donor2",
            email="fb35_donor2@example.com",
            password="TestPassword123!",
            role=User.Role.DONOR,
        )
        cls.recipient = User.objects.create_user(
            username="fb35_recipient2",
            email="fb35_recipient2@example.com",
            password="TestPassword123!",
            role=User.Role.RECIPIENT,
        )

    def setUp(self):
        deadline = timezone.now() + timedelta(days=2)
        self.completed = FoodListing.objects.create(
            donor=self.donor, title="FB35 Done", category="Bakery",
            quantity=2, location="Harrow, London",
            collection_deadline=deadline,
            status=FoodListing.Status.COMPLETED,
        )
        self.active = FoodListing.objects.create(
            donor=self.donor, title="FB35 Active", category="Bakery",
            quantity=2, location="Harrow, London",
            collection_deadline=deadline,
        )
        self.food_request = FoodRequest.objects.create(
            recipient=self.recipient, food_listing=self.completed,
            status=FoodRequest.Status.ACCEPTED,
            collected_at=timezone.now(),
        )
        self.client.force_login(self.admin_user)

    def test_admin_cannot_edit_completed_donation(self):
        url = reverse("admin:core_foodlisting_change", args=[self.completed.pk])
        self.assertEqual(self.client.get(url).status_code, 200)  # view only
        response = self.client.post(url, {"title": "Changed"})
        self.assertEqual(response.status_code, 403)
        self.completed.refresh_from_db()
        self.assertEqual(self.completed.title, "FB35 Done")

    def test_admin_cannot_delete_completed_donation(self):
        url = reverse("admin:core_foodlisting_delete", args=[self.completed.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.post(url, {"post": "yes"})
        self.assertTrue(FoodListing.objects.filter(pk=self.completed.pk).exists())

    def test_admin_can_still_delete_active_listing(self):
        url = reverse("admin:core_foodlisting_delete", args=[self.active.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_bulk_delete_is_not_available(self):
        self.client.post(
            reverse("admin:core_foodlisting_changelist"),
            {
                "action": "delete_selected",
                "_selected_action": [self.completed.pk],
                "post": "yes",
            },
        )
        self.assertTrue(FoodListing.objects.filter(pk=self.completed.pk).exists())

    def test_food_requests_are_view_only(self):
        change_url = reverse(
            "admin:core_foodrequest_change", args=[self.food_request.pk]
        )
        delete_url = reverse(
            "admin:core_foodrequest_delete", args=[self.food_request.pk]
        )
        self.assertEqual(self.client.get(change_url).status_code, 200)
        self.assertEqual(self.client.post(change_url, {}).status_code, 403)
        self.assertEqual(self.client.get(delete_url).status_code, 403)
        self.assertTrue(
            FoodRequest.objects.filter(pk=self.food_request.pk).exists()
        )
