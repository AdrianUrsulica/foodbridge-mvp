
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import FoodListing


class ExpiredFoodListingsTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.donor = User.objects.create_user(
            username="donor_fb34",
            email="donor_fb34@example.com",
            password="TestPassword123!",
            role="DONOR",
        )

        self.recipient = User.objects.create_user(
            username="recipient_fb34",
            email="recipient_fb34@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

    def make_listing(self, title, days_left, status=FoodListing.Status.AVAILABLE):
        return FoodListing.objects.create(
            donor=self.donor,
            title=title,
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=days_left),
            status=status,
        )

    def test_expired_listing_status_is_updated(self):
        listing = self.make_listing(
            "Expired Bread",
            days_left=-1,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("food_listings"))

        listing.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            listing.status,
            FoodListing.Status.EXPIRED,
        )
        self.assertNotContains(response, "Expired Bread")


    def test_donor_sees_expired_listing_with_updated_status(self):
        listing = self.make_listing(
            "Expired Vegetables",
            days_left=-2,
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("my_food_listings"))

        listing.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            listing.status,
            FoodListing.Status.EXPIRED,
        )
        self.assertContains(response, "Expired Vegetables")

        
    
    def test_expired_listing_can_be_reactivated_with_new_deadline(self):
        listing = self.make_listing(
            "Expired Milk",
            days_left=-1,
        )

        self.client.force_login(self.donor)

        new_deadline = timezone.now() + timedelta(days=3)

        response = self.client.post(
            reverse("edit_food_listing", args=[listing.pk]),
            {
                "title": "Expired Milk",
                "category": "Bakery",
                "quantity": 10,
                "location": "London",
                "collection_deadline": new_deadline.strftime(
                    "%Y-%m-%dT%H:%M"
                ),
                "description": "",
            },
        )

        listing.refresh_from_db()

        self.assertRedirects(
            response,
            reverse("my_food_listings"),
        )
        self.assertEqual(
            listing.status,
            FoodListing.Status.AVAILABLE,
        )
        self.assertGreater(
            listing.collection_deadline,
            timezone.now(),
        )



    def test_active_listing_remains_available(self):
        listing = self.make_listing(
            "Fresh Apples",
            days_left=2,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("food_listings"))

        listing.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            listing.status,
            FoodListing.Status.AVAILABLE,
        )
        self.assertContains(response, "Fresh Apples")


    def test_unavailable_listing_status_is_preserved(self):
        listing = self.make_listing(
            "Reserved Soup",
            days_left=-1,
            status=FoodListing.Status.UNAVAILABLE,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("food_listings"))

        listing.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            listing.status,
            FoodListing.Status.UNAVAILABLE,
        )
        self.assertNotContains(response, "Reserved Soup")


    def test_invalid_deadline_does_not_reactivate_expired_listing(self):
        listing = self.make_listing(
            "Expired Cheese",
            days_left=-1,
            status=FoodListing.Status.EXPIRED,
        )

        self.client.force_login(self.donor)

        response = self.client.post(
            reverse("edit_food_listing", args=[listing.pk]),
            {
                "title": "Expired Cheese",
                "category": "Dairy",
                "quantity": 10,
                "location": "London",
                "collection_deadline": (
                    timezone.now() - timedelta(days=2)
                ).strftime("%Y-%m-%dT%H:%M"),
                "description": "",
            },
        )

        listing.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            listing.status,
            FoodListing.Status.EXPIRED,
        )
        self.assertContains(
            response,
            "Collection deadline must be in the future.",
        )

