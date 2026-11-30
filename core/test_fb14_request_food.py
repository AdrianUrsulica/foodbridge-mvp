
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import FoodListing, FoodRequest


User = get_user_model()


class FB14RequestFoodTests(TestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb14_donor",
            email="fb14donor@example.com",
            password="TestPassword123!",
            role="DONOR",
        )

        self.recipient = User.objects.create_user(
            username="fb14_recipient",
            email="fb14recipient@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

        self.listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=timezone.now()
            + timedelta(days=2),
            status=FoodListing.Status.AVAILABLE,
        )

        self.url = reverse(
            "request_food_listing",
            args=[self.listing.id],
        )

    def test_ac1_anonymous_user_must_login(self):
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(FoodRequest.objects.count(), 0)

    def test_ac1_donor_cannot_request_food(self):
        self.client.force_login(self.donor)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(FoodRequest.objects.count(), 0)

    def test_ac2_unavailable_listing_cannot_be_requested(self):
        self.listing.status = FoodListing.Status.UNAVAILABLE
        self.listing.save()

        self.client.force_login(self.recipient)
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(FoodRequest.objects.count(), 0)

    def test_ac3_request_is_linked_to_correct_users(self):
        self.client.force_login(self.recipient)
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)

        food_request = FoodRequest.objects.get()

        self.assertEqual(
            food_request.recipient,
            self.recipient,
        )
        self.assertEqual(
            food_request.food_listing,
            self.listing,
        )
        self.assertEqual(
            food_request.status,
            FoodRequest.Status.PENDING,
        )

    def test_ac4_duplicate_active_request_is_prevented(self):
        self.client.force_login(self.recipient)

        self.client.post(self.url)
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(FoodRequest.objects.count(), 1)

    def test_ac5_success_message_is_generated(self):
        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        messages = [
            str(message)
            for message in get_messages(
                response.wsgi_request
            )
        ]

        self.assertIn(
            "Food request submitted successfully!",
            messages,
        )

    def test_ac6_invalid_request_has_error_message(self):
        self.listing.status = FoodListing.Status.UNAVAILABLE
        self.listing.save()

        self.client.force_login(self.recipient)
        response = self.client.post(self.url)

        messages = [
            str(message)
            for message in get_messages(
                response.wsgi_request
            )
        ]

        self.assertIn(
            "This food listing is no longer available.",
            messages,
        )

    def test_ac7_expired_listing_cannot_be_requested(self):
        FoodListing.objects.filter(
            pk=self.listing.pk
        ).update(
            collection_deadline=timezone.now()
            - timedelta(hours=1)
        )

        self.client.force_login(self.recipient)
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(FoodRequest.objects.count(), 0)

        messages = [
            str(message)
            for message in get_messages(
                response.wsgi_request
            )
        ]

        self.assertIn(
            "The collection deadline has expired.",
            messages,
        )

    def test_requested_button_changes_after_request(self):
        self.client.force_login(self.recipient)

        # Before requesting, the Request Food button is visible.
        response = self.client.get(
            reverse("food_listings")
        )

        self.assertContains(response, "Request Food")

        # Submit the request.
        self.client.post(self.url)

        # After requesting, the button changes to Requested.
        response = self.client.get(
            reverse("food_listings")
        )

        self.assertContains(response, "Requested")
        self.assertNotContains(response, "Request Food")
        self.assertContains(response, "disabled")
