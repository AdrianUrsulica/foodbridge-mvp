
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import FoodListing, FoodRequest


User = get_user_model()


class FB19ConfirmCollectionTests(TestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb19_donor",
            email="fb19donor@example.com",
            password="TestPassword123!",
            role="DONOR",
        )

        self.recipient = User.objects.create_user(
            username="fb19_recipient",
            email="fb19recipient@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

        self.other_recipient = User.objects.create_user(
            username="fb19_other",
            email="fb19other@example.com",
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

        self.food_request = FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=self.listing,
            status=FoodRequest.Status.ACCEPTED,
        )

        self.url = reverse(
            "confirm_food_collection",
            args=[self.food_request.id],
        )

    def test_anonymous_user_must_login(self):
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)

        self.food_request.refresh_from_db()
        self.assertIsNone(self.food_request.collected_at)

    def test_donor_cannot_confirm_collection(self):
        self.client.force_login(self.donor)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)

        self.food_request.refresh_from_db()
        self.assertIsNone(self.food_request.collected_at)

    def test_other_recipient_cannot_confirm_collection(self):
        self.client.force_login(self.other_recipient)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 404)

        self.food_request.refresh_from_db()
        self.assertIsNone(self.food_request.collected_at)

    def test_accepted_request_can_be_confirmed(self):
        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)

        self.food_request.refresh_from_db()
        self.assertIsNotNone(self.food_request.collected_at)

    def test_pending_request_cannot_be_confirmed(self):
        self.food_request.status = FoodRequest.Status.PENDING
        self.food_request.save()

        self.client.force_login(self.recipient)
        self.client.post(self.url)

        self.food_request.refresh_from_db()
        self.assertIsNone(self.food_request.collected_at)

    def test_rejected_request_cannot_be_confirmed(self):
        self.food_request.status = FoodRequest.Status.REJECTED
        self.food_request.save()

        self.client.force_login(self.recipient)
        self.client.post(self.url)

        self.food_request.refresh_from_db()
        self.assertIsNone(self.food_request.collected_at)

    def test_duplicate_confirmation_is_prevented(self):
        self.client.force_login(self.recipient)

        self.client.post(self.url)

        self.food_request.refresh_from_db()
        first_timestamp = self.food_request.collected_at

        response = self.client.post(self.url)

        self.food_request.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.food_request.collected_at,
            first_timestamp,
        )

    def test_expired_listing_cannot_be_confirmed(self):
        FoodListing.objects.filter(
            pk=self.listing.pk
        ).update(
            collection_deadline=timezone.now()
            - timedelta(hours=1)
        )

        self.client.force_login(self.recipient)
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)

        self.food_request.refresh_from_db()
        self.assertIsNone(self.food_request.collected_at)

    def test_success_message_is_generated(self):
        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        messages = [
            str(message)
            for message in get_messages(
                response.wsgi_request
            )
        ]

        self.assertIn(
            "Food collection confirmed successfully!",
            messages,
        )

    def test_get_request_is_not_allowed(self):
        self.client.force_login(self.recipient)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)

        self.food_request.refresh_from_db()
        self.assertIsNone(self.food_request.collected_at)

    def test_confirmed_collection_visible_to_recipient(self):
        self.client.force_login(self.recipient)

        self.client.post(self.url)

        response = self.client.get(
            reverse("my_food_requests")
        )

        self.assertContains(
            response,
            "Collection confirmed",
        )

        self.assertContains(
            response,
            "Collected on:",
        )
