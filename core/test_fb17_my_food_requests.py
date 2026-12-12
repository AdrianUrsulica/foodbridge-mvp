
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import FoodListing, FoodRequest


User = get_user_model()


class FB17MyFoodRequestsTests(TestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb17_donor",
            email="fb17donor@example.com",
            password="TestPassword123!",
            role="DONOR",
        )

        self.recipient = User.objects.create_user(
            username="fb17_recipient",
            email="fb17recipient@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

        self.other_recipient = User.objects.create_user(
            username="fb17_other",
            email="fb17other@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

        self.listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=5,
            location="London",
            collection_deadline=timezone.now()
            + timedelta(days=2),
            status=FoodListing.Status.AVAILABLE,
        )

        self.url = reverse("my_food_requests")

    def create_request(self, recipient=None, status="pending"):
        return FoodRequest.objects.create(
            recipient=recipient or self.recipient,
            food_listing=self.listing,
            status=status,
        )

    def test_ac1_anonymous_user_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_ac1_donor_cannot_access_page(self):
        self.client.force_login(self.donor)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_ac2_recipient_can_view_own_requests(self):
        self.create_request()

        self.client.force_login(self.recipient)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fresh Bread")
        self.assertEqual(
            len(response.context["food_requests"]),
            1,
        )

    def test_ac3_request_displays_required_information(self):
        self.create_request()

        self.client.force_login(self.recipient)
        response = self.client.get(self.url)

        self.assertContains(response, "Fresh Bread")
        self.assertContains(response, "fb17_donor")
        self.assertContains(response, "Submitted:")
        self.assertContains(response, "Status:")

    def test_ac4_request_statuses_display_correctly(self):
        self.client.force_login(self.recipient)

        for status, expected_label in [
            ("pending", "Pending"),
            ("accepted", "Accepted"),
            ("rejected", "Rejected"),
        ]:
            with self.subTest(status=status):
                FoodRequest.objects.all().delete()
                self.create_request(status=status)

                response = self.client.get(self.url)

                self.assertContains(
                    response,
                    expected_label,
                )

    def test_ac5_recipient_cannot_view_other_requests(self):
        self.create_request(
            recipient=self.other_recipient
        )

        self.client.force_login(self.recipient)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            len(response.context["food_requests"]),
            0,
        )
        self.assertNotContains(response, "Fresh Bread")

    def test_ac6_empty_requests_message(self):
        self.client.force_login(self.recipient)

        response = self.client.get(self.url)

        self.assertContains(
            response,
            "You haven't submitted any food requests yet.",
        )

    def test_ac7_newest_requests_displayed_first(self):
        first_listing = self.listing

        second_listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Vegetables",
            category="Vegetables",
            quantity=3,
            location="London",
            collection_deadline=timezone.now()
            + timedelta(days=2),
            status=FoodListing.Status.AVAILABLE,
        )

        older_request = FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=first_listing,
        )

        newer_request = FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=second_listing,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(self.url)

        requests = list(
            response.context["food_requests"]
        )

        self.assertEqual(requests[0], newer_request)
        self.assertEqual(requests[1], older_request)

    def test_navigation_visible_only_to_recipients(self):
        self.client.force_login(self.recipient)
        response = self.client.get(self.url)

        self.assertContains(response, "My Requests")

        self.client.force_login(self.donor)
        response = self.client.get(
            reverse("food_listings")
        )

        self.assertNotContains(
            response,
            'href="/listings/my-requests/"',
        )
