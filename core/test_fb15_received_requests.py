from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing, FoodRequest


class DonorReceivedRequestsTests(TestCase):
    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb15_donor",
            email="fb15_donor@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        self.other_donor = User.objects.create_user(
            username="fb15_other",
            email="fb15_other@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        self.recipient = User.objects.create_user(
            username="fb15_recipient",
            email="fb15_recipient@example.com",
            role="RECIPIENT",
            password="StrongPass123!",
        )
        self.listing = self.make_listing(self.donor, "Fresh bread")
        self.other_listing = self.make_listing(self.other_donor, "Secret soup")
        self.url = reverse("received_food_requests")

    def make_listing(self, donor, title):
        return FoodListing.objects.create(
            donor=donor,
            title=title,
            category="Bakery",
            quantity=3,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=1),
        )

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_recipient_is_forbidden(self):
        self.client.force_login(self.recipient)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_donor_sees_request_details_for_own_listing(self):
        FoodRequest.objects.create(
            recipient=self.recipient, food_listing=self.listing
        )
        self.client.force_login(self.donor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fresh bread")
        self.assertContains(response, "fb15_recipient")
        self.assertContains(response, "Pending")

    def test_donor_does_not_see_other_donors_requests(self):
        FoodRequest.objects.create(
            recipient=self.recipient, food_listing=self.other_listing
        )
        self.client.force_login(self.donor)
        response = self.client.get(self.url)
        self.assertNotContains(response, "Secret soup")

    def test_empty_message_when_no_requests(self):
        self.client.force_login(self.donor)
        response = self.client.get(self.url)
        self.assertContains(
            response, "You have not received any food requests yet."
        )

    def test_requests_are_newest_first(self):
        second_listing = self.make_listing(self.donor, "Apples")
        older = FoodRequest.objects.create(
            recipient=self.recipient, food_listing=self.listing
        )
        newer = FoodRequest.objects.create(
            recipient=self.recipient, food_listing=second_listing
        )
        FoodRequest.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(hours=2)
        )
        self.client.force_login(self.donor)
        response = self.client.get(self.url)
        self.assertEqual(
            list(response.context["food_requests"]), [newer, older]
        )