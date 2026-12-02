
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing


class FoodListingSuccessMessageTests(TestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb29donor",
            password="TestPassword123!",
            role=User.Role.DONOR,
        )

        self.client.force_login(self.donor)

        self.url = reverse("create_food_listing")

        self.valid_data = {
            "title": "Fresh Bread",
            "category": "Bakery",
            "quantity": 10,
            "location": "London",
            "collection_deadline": (
                timezone.now() + timedelta(days=5)
            ).strftime("%Y-%m-%dT%H:%M"),
            "description": "Fresh bread for collection.",
        }

    def test_success_message_displayed_after_creation(self):
        response = self.client.post(
            self.url,
            self.valid_data,
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse("food_listings"),
        )

        self.assertContains(
            response,
            "Food listing created successfully!",
        )

        self.assertEqual(
            FoodListing.objects.count(),
            1,
        )

    def test_success_message_not_displayed_on_failure(self):
        invalid_data = self.valid_data.copy()
        invalid_data["quantity"] = 0

        response = self.client.post(
            self.url,
            invalid_data,
            follow=True,
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotContains(
            response,
            "Food listing created successfully!",
        )

        self.assertEqual(
            FoodListing.objects.count(),
            0,
        )
