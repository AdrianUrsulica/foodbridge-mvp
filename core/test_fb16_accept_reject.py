from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing, FoodRequest


class AcceptRejectFoodRequestsTests(TestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb16_donor",
            email="fb16_donor@example.com",
            password="StrongPass123!",
            role=User.Role.DONOR,
        )

        self.recipient = User.objects.create_user(
            username="fb16_recipient",
            email="fb16_recipient@example.com",
            password="StrongPass123!",
            role=User.Role.RECIPIENT,
        )

        self.listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh vegetables",
            category="Vegetables",
            quantity=5,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        self.food_request = FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=self.listing,
        )

    def test_donor_can_accept_pending_request(self):
        self.client.force_login(self.donor)

        response = self.client.post(
            reverse("accept_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.ACCEPTED,
        )
        self.assertEqual(
            self.listing.status,
            FoodListing.Status.UNAVAILABLE,
        )

    def test_accepting_request_rejects_other_pending_requests(self):
        another_recipient = User.objects.create_user(
            username="fb16_recipient_2",
            email="fb16_recipient_2@example.com",
            password="StrongPass123!",
            role=User.Role.RECIPIENT,
        )

        another_request = FoodRequest.objects.create(
            recipient=another_recipient,
            food_listing=self.listing,
        )

        self.client.force_login(self.donor)

        response = self.client.post(
            reverse("accept_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()
        another_request.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.ACCEPTED,
        )
        self.assertEqual(
            another_request.status,
            FoodRequest.Status.REJECTED,
        )

    def test_other_donor_cannot_accept_request(self):
        other_donor = User.objects.create_user(
            username="fb16_other_donor",
            email="fb16_other_donor@example.com",
            password="StrongPass123!",
            role=User.Role.DONOR,
        )

        self.client.force_login(other_donor)

        response = self.client.post(
            reverse("accept_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.PENDING,
        )
        self.assertEqual(
            self.listing.status,
            FoodListing.Status.AVAILABLE,
        )

    def test_donor_can_reject_pending_request(self):
        self.client.force_login(self.donor)

        response = self.client.post(
            reverse("reject_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.REJECTED,
        )
        self.assertEqual(
            self.listing.status,
            FoodListing.Status.AVAILABLE,
        )

    def test_recipient_cannot_accept_request(self):
        self.client.force_login(self.recipient)

        response = self.client.post(
            reverse("accept_food_request", args=[self.food_request.pk])
        )

        self.assertEqual(response.status_code, 403)

    def test_other_donor_cannot_reject_request(self):
        other_donor = User.objects.create_user(
            username="fb16_other_donor_reject",
            email="fb16_other_donor_reject@example.com",
            password="StrongPass123!",
            role=User.Role.DONOR,
        )

        self.client.force_login(other_donor)

        response = self.client.post(
            reverse("reject_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.PENDING,
        )

    def test_cannot_accept_already_rejected_request(self):
        self.food_request.status = FoodRequest.Status.REJECTED
        self.food_request.save()

        self.client.force_login(self.donor)

        self.client.post(
            reverse("accept_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.REJECTED,
        )

    def test_cannot_reject_already_accepted_request(self):
        self.food_request.status = FoodRequest.Status.ACCEPTED
        self.food_request.save()

        self.client.force_login(self.donor)

        self.client.post(
            reverse("reject_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.ACCEPTED,
        )

    def test_cannot_accept_request_after_deadline(self):
        FoodListing.objects.filter(pk=self.listing.pk).update(
            collection_deadline=timezone.now() - timedelta(hours=1)
        )

        self.client.force_login(self.donor)

        self.client.post(
            reverse("accept_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()

        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.PENDING,
        )

    def test_get_request_does_not_accept(self):
        self.client.force_login(self.donor)

        response = self.client.get(
            reverse("accept_food_request", args=[self.food_request.pk])
        )

        self.food_request.refresh_from_db()

        self.assertEqual(response.status_code, 405)
        self.assertEqual(
            self.food_request.status,
            FoodRequest.Status.PENDING,
        )