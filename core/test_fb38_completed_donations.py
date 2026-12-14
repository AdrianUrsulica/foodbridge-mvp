
from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing


class CompletedDonationProtectionTests(TestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb38_donor",
            email="fb38_donor@example.com",
            password="TestPassword123!",
            role=User.Role.DONOR,
        )

        self.listing = FoodListing.objects.create(
            donor=self.donor,
            title="Completed Food Donation",
            category="Bakery",
            quantity=5,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
            status=FoodListing.Status.COMPLETED,
        )

        self.client.force_login(self.donor)

    def test_completed_donation_cannot_be_edited(self):
        response = self.client.post(
            reverse("edit_food_listing", args=[self.listing.pk]),
            {
                "title": "Modified Donation",
                "category": "Bakery",
                "quantity": 10,
                "location": "London",
                "collection_deadline": (
                    timezone.now() + timedelta(days=2)
                ).strftime("%Y-%m-%dT%H:%M"),
                "description": "",
            },
        )

        self.assertEqual(response.status_code, 403)

        self.listing.refresh_from_db()
        self.assertEqual(self.listing.title, "Completed Food Donation")
        self.assertEqual(self.listing.quantity, 5)
        self.assertEqual(
            self.listing.status,
            FoodListing.Status.COMPLETED,
        )

    def test_completed_donation_cannot_be_deleted(self):
        response = self.client.post(
            reverse("delete_food_listing", args=[self.listing.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            FoodListing.objects.filter(pk=self.listing.pk).exists()
        )

    def test_completed_donation_edit_page_is_blocked(self):
        response = self.client.get(
            reverse("edit_food_listing", args=[self.listing.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_completed_donation_delete_page_is_blocked(self):
        response = self.client.get(
            reverse("delete_food_listing", args=[self.listing.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_completed_donation_has_no_edit_delete_links(self):
        response = self.client.get(
            reverse("my_food_listings")
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotContains(
            response,
            reverse("edit_food_listing", args=[self.listing.pk]),
        )

        self.assertNotContains(
            response,
            reverse("delete_food_listing", args=[self.listing.pk]),
        )
