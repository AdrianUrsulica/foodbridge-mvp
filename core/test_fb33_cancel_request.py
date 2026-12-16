
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import FoodListing, FoodRequest


User = get_user_model()


class FB33CancelFoodRequestTests(TestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb33_donor",
            email="fb33_donor@example.com",
            password="TestPassword123!",
            role="DONOR",
        )

        self.recipient = User.objects.create_user(
            username="fb33_recipient",
            email="fb33_recipient@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

        self.other_recipient = User.objects.create_user(
            username="fb33_other_recipient",
            email="fb33_other_recipient@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

        self.listing = FoodListing.objects.create(
            donor=self.donor,
            title="FB33 Test Food",
            category="Bakery",
            quantity=5,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=7),
            status=FoodListing.Status.AVAILABLE,
        )

        self.food_request = FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=self.listing,
            status=FoodRequest.Status.PENDING,
        )

        self.url = reverse(
            "cancel_food_request",
            args=[self.food_request.pk],
        )

    def test_recipient_can_cancel_pending_request(self):
        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            reverse("my_food_requests"),
        )

        self.food_request.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            "cancelled",
        )

    def test_cancelling_pending_request_keeps_listing_available(self):
        self.client.force_login(self.recipient)

        self.client.post(self.url)

        self.listing.refresh_from_db()
        self.food_request.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            FoodListing.Status.AVAILABLE,
        )

        self.assertEqual(
            self.food_request.status,
            "cancelled",
        )

    def test_recipient_can_cancel_accepted_request(self):
        self.food_request.status = FoodRequest.Status.ACCEPTED
        self.food_request.save()

        self.listing.status = FoodListing.Status.UNAVAILABLE
        self.listing.save()

        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            reverse("my_food_requests"),
        )

        self.food_request.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            "cancelled",
        )

        self.assertEqual(
            self.listing.status,
            FoodListing.Status.AVAILABLE,
        )

    def test_other_recipient_cannot_cancel_request(self):
        self.client.force_login(self.other_recipient)

        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            404,
        )

        self.food_request.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.PENDING,
        )

    def test_cancelled_request_cannot_be_cancelled_again(self):
        self.food_request.status = FoodRequest.Status.CANCELLED
        self.food_request.save()

        self.client.force_login(self.recipient)
        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            reverse("my_food_requests"),
        )

        self.food_request.refresh_from_db()
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.CANCELLED,
        )

    def test_collected_request_cannot_be_cancelled(self):
        self.food_request.status = FoodRequest.Status.ACCEPTED
        self.food_request.collected_at = timezone.now()
        self.food_request.save()

        self.listing.status = FoodListing.Status.UNAVAILABLE
        self.listing.save()

        self.client.force_login(self.recipient)
        self.client.post(self.url)

        self.food_request.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.ACCEPTED,
        )
        self.assertIsNotNone(
            self.food_request.collected_at,
        )
        self.assertEqual(
            self.listing.status,
            FoodListing.Status.UNAVAILABLE,
        )

    def test_expired_listing_not_reopened_after_cancellation(self):
        self.food_request.status = FoodRequest.Status.ACCEPTED
        self.food_request.save()

        self.listing.collection_deadline = (
            timezone.now() - timedelta(days=1)
        )
        self.listing.status = FoodListing.Status.EXPIRED
        self.listing.save()

        self.client.force_login(self.recipient)
        self.client.post(self.url)

        self.food_request.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.CANCELLED,
        )
        self.assertEqual(
            self.listing.status,
            FoodListing.Status.EXPIRED,
        )

    def test_donor_cannot_cancel_recipient_request(self):
        self.client.force_login(self.donor)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)

        self.food_request.refresh_from_db()
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.PENDING,
        )

    def test_cancel_request_requires_post(self):
        self.client.force_login(self.recipient)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)

        self.food_request.refresh_from_db()
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.PENDING,
        )

    def test_cancelled_request_remains_in_history(self):
        self.food_request.status = FoodRequest.Status.CANCELLED
        self.food_request.save()

        self.client.force_login(self.recipient)

        response = self.client.get(
            reverse("my_food_requests")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cancelled")
        self.assertContains(response, "FB33 Test Food")

    def test_rejected_request_cannot_be_cancelled(self):
        self.food_request.status = FoodRequest.Status.REJECTED
        self.food_request.save()

        self.client.force_login(self.recipient)
        self.client.post(self.url)

        self.food_request.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.REJECTED,
        )

    def test_completed_listing_is_not_reopened(self):
        self.food_request.status = FoodRequest.Status.ACCEPTED
        self.food_request.save()

        self.listing.status = FoodListing.Status.COMPLETED
        self.listing.completed_at = timezone.now()
        self.listing.save()

        self.client.force_login(self.recipient)
        self.client.post(self.url)

        self.listing.refresh_from_db()

        self.assertEqual(
            self.listing.status,
            FoodListing.Status.COMPLETED,
        )

    def test_success_message_after_cancellation(self):
        self.client.force_login(self.recipient)

        response = self.client.post(
            self.url,
            follow=True,
        )

        self.assertContains(
            response,
            "Food request cancelled successfully.",
        )

    def test_cancel_button_visible_for_pending_request(self):
        self.client.force_login(self.recipient)

        response = self.client.get(
            reverse("my_food_requests"),
        )

        self.assertContains(
            response,
            "Cancel Request",
        )

    def test_cancel_button_hidden_after_collection(self):
        self.food_request.status = FoodRequest.Status.ACCEPTED
        self.food_request.collected_at = timezone.now()
        self.food_request.save()

        self.client.force_login(self.recipient)

        response = self.client.get(
            reverse("my_food_requests"),
        )

        self.assertNotContains(
            response,
            "Cancel Request",
        )

    def test_cannot_cancel_completed_donation_without_collected_at(self):
        self.food_request.status = FoodRequest.Status.ACCEPTED
        self.food_request.collected_at = None
        self.food_request.save()

        self.listing.status = FoodListing.Status.COMPLETED
        self.listing.completed_at = timezone.now()
        self.listing.save()

        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            reverse("my_food_requests"),
        )

        self.food_request.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.ACCEPTED,
        )

        self.assertIsNone(
            self.food_request.collected_at,
        )

        self.assertEqual(
            self.listing.status,
            FoodListing.Status.COMPLETED,
        )

        self.assertIsNotNone(
            self.listing.completed_at,
        )
