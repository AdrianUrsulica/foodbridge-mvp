from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing, FoodRequest


class CompleteDonationTests(TestCase):
    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb20_donor",
            email="fb20_donor@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        self.other_donor = User.objects.create_user(
            username="fb20_other",
            email="fb20_other@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        self.recipient = User.objects.create_user(
            username="fb20_recipient",
            email="fb20_recipient@example.com",
            role="RECIPIENT",
            password="StrongPass123!",
        )
        self.listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh bread",
            category="Bakery",
            quantity=3,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=1),
        )
        self.food_request = FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=self.listing,
            status=FoodRequest.Status.ACCEPTED,
            collected_at=timezone.now(),
        )
        self.url = reverse("complete_donation", args=[self.listing.pk])

    def test_donor_can_complete_collected_donation(self):
        self.client.force_login(self.donor)
        response = self.client.post(self.url, follow=True)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.COMPLETED)
        self.assertIsNotNone(self.listing.completed_at)
        self.assertContains(response, "Donation marked as completed.")

    def test_cannot_complete_without_confirmed_collection(self):
        self.food_request.collected_at = None
        self.food_request.save()
        self.client.force_login(self.donor)
        response = self.client.post(self.url, follow=True)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.AVAILABLE)
        self.assertContains(
            response, "This donation has no confirmed collection yet."
        )

    def test_cannot_complete_twice(self):
        self.client.force_login(self.donor)
        self.client.post(self.url)
        response = self.client.post(self.url, follow=True)
        self.assertContains(
            response, "This donation is already completed."
        )

    def test_other_donor_cannot_complete(self):
        self.client.force_login(self.other_donor)
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 404)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, FoodListing.Status.AVAILABLE)

    def test_recipient_is_forbidden(self):
        self.client.force_login(self.recipient)
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 403)

    def test_get_is_not_allowed(self):
        self.client.force_login(self.donor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)

    def test_completed_donation_cannot_be_requested(self):
        self.client.force_login(self.donor)
        self.client.post(self.url)
        new_recipient = User.objects.create_user(
            username="fb20_new",
            email="fb20_new@example.com",
            role="RECIPIENT",
            password="StrongPass123!",
        )
        self.client.force_login(new_recipient)
        self.client.post(
            reverse("request_food_listing", args=[self.listing.pk])
        )
        self.assertFalse(
            FoodRequest.objects.filter(recipient=new_recipient).exists()
        )

    def test_completed_donation_stays_in_my_listings(self):
        self.client.force_login(self.donor)
        self.client.post(self.url)
        response = self.client.get(reverse("my_food_listings"))
        self.assertContains(response, "Fresh bread")
        self.assertContains(response, "Completed")