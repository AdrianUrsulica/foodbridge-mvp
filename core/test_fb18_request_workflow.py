"""FB-18 Sprint 3 acceptance tests: food requests.

These tests check the food request features working together, end to end,
the way a Recipient and a Donor would use them:

* FB-14 Request Food Listing
* FB-15 View Food Requests (Donor's received requests)

FB-16 (Accept or Reject) and FB-17 (View My Food Requests) were not merged
into main when these tests were written, so they are not covered here yet.
Each feature also has its own tests in core/test_fb14_* and core/test_fb15_*.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing, FoodRequest


class SprintThreeRequestWorkflowTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.donor = User.objects.create_user(
            username="fb18_donor",
            email="fb18_donor@example.com",
            password="TestPassword123!",
            role=User.Role.DONOR,
        )
        cls.other_donor = User.objects.create_user(
            username="fb18_donor2",
            email="fb18_donor2@example.com",
            password="TestPassword123!",
            role=User.Role.DONOR,
        )
        cls.recipient = User.objects.create_user(
            username="fb18_recipient",
            email="fb18_recipient@example.com",
            password="TestPassword123!",
            role=User.Role.RECIPIENT,
        )
        cls.other_recipient = User.objects.create_user(
            username="fb18_recipient2",
            email="fb18_recipient2@example.com",
            password="TestPassword123!",
            role=User.Role.RECIPIENT,
        )

    def make_listing(self, donor=None, title="Fresh Bread", days_left=2, **extra):
        return FoodListing.objects.create(
            donor=donor or self.donor,
            title=title,
            category="Bakery",
            quantity=5,
            location="Harrow",
            collection_deadline=timezone.now() + timedelta(days=days_left),
            **extra,
        )

    def request_url(self, listing):
        return reverse("request_food_listing", args=[listing.pk])

    def send_request(self, user, listing):
        self.client.force_login(user)
        return self.client.post(self.request_url(listing), follow=True)

    def received_page(self, donor):
        self.client.force_login(donor)
        return self.client.get(reverse("received_food_requests"))

    # Full workflow: Recipient requests -> Donor sees it

    def test_full_request_workflow(self):
        listing = self.make_listing()

        # Recipient sees a Request Food button on the listings page
        self.client.force_login(self.recipient)
        page = self.client.get(reverse("food_listings"))
        self.assertContains(page, self.request_url(listing))
        self.assertContains(page, "Request Food")

        # Recipient requests it and sees a success message
        response = self.send_request(self.recipient, listing)
        self.assertContains(response, "Food request submitted successfully!")

        # The button now shows the listing as requested
        self.assertContains(response, "Requested")
        self.assertNotContains(response, self.request_url(listing))

        # The request is saved as Pending and linked to the right users
        food_request = FoodRequest.objects.get()
        self.assertEqual(food_request.recipient, self.recipient)
        self.assertEqual(food_request.food_listing, listing)
        self.assertEqual(food_request.status, FoodRequest.Status.PENDING)

        # The Donor sees the request with the recipient and its status
        received = self.received_page(self.donor)
        self.assertContains(received, "Fresh Bread")
        self.assertContains(received, "fb18_recipient")
        self.assertContains(received, "Pending")

    # Duplicates and several Recipients

    def test_second_request_for_same_listing_is_rejected(self):
        listing = self.make_listing()
        self.send_request(self.recipient, listing)
        response = self.send_request(self.recipient, listing)

        self.assertContains(response, "You have already requested this food listing.")
        self.assertEqual(FoodRequest.objects.count(), 1)

    def test_two_recipients_can_request_same_listing(self):
        listing = self.make_listing()
        self.send_request(self.recipient, listing)
        self.send_request(self.other_recipient, listing)

        self.assertEqual(FoodRequest.objects.filter(food_listing=listing).count(), 2)
        received = self.received_page(self.donor)
        self.assertContains(received, "fb18_recipient2")
        self.assertContains(received, "<strong>Recipient:</strong>", count=2)

    def test_recipient_can_request_again_after_rejection(self):
        listing = self.make_listing()
        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.REJECTED,
        )
        response = self.send_request(self.recipient, listing)

        self.assertContains(response, "Food request submitted successfully!")
        self.assertEqual(
            FoodRequest.objects.filter(status=FoodRequest.Status.PENDING).count(), 1
        )

    # Listings that cannot be requested (FB-18 AC2, AC12)

    def test_unavailable_listing_cannot_be_requested(self):
        listing = self.make_listing(status=FoodListing.Status.UNAVAILABLE)
        response = self.send_request(self.recipient, listing)

        self.assertContains(response, "This food listing is no longer available.")
        self.assertFalse(FoodRequest.objects.exists())

    def test_expired_listing_cannot_be_requested_even_if_available(self):
        listing = self.make_listing(days_left=-1)
        self.assertEqual(listing.status, FoodListing.Status.AVAILABLE)

        response = self.send_request(self.recipient, listing)

        self.assertContains(response, "The collection deadline has expired.")
        self.assertFalse(FoodRequest.objects.exists())

    def test_request_for_missing_listing_returns_404(self):
        self.client.force_login(self.recipient)
        response = self.client.post(reverse("request_food_listing", args=[99999]))
        self.assertEqual(response.status_code, 404)

    # Access control (FB-18 AC3, AC8)

    def test_donor_cannot_request_any_listing(self):
        own = self.make_listing(title="Own Bread")
        others = self.make_listing(donor=self.other_donor, title="Apples")
        self.client.force_login(self.donor)

        self.assertEqual(self.client.post(self.request_url(own)).status_code, 403)
        self.assertEqual(self.client.post(self.request_url(others)).status_code, 403)
        self.assertFalse(FoodRequest.objects.exists())

    def test_logged_out_user_is_sent_to_login(self):
        listing = self.make_listing()
        for url in (self.request_url(listing), reverse("received_food_requests")):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(response, reverse("login") + "?next=" + url)
        self.assertFalse(FoodRequest.objects.exists())

    def test_request_must_be_sent_with_post(self):
        listing = self.make_listing()
        self.client.force_login(self.recipient)
        response = self.client.get(self.request_url(listing))
        self.assertEqual(response.status_code, 405)
        self.assertFalse(FoodRequest.objects.exists())

    def test_donor_sees_only_requests_for_own_listings(self):
        bread = self.make_listing(title="Fresh Bread")
        apples = self.make_listing(donor=self.other_donor, title="Apples")
        self.send_request(self.recipient, bread)
        self.send_request(self.recipient, apples)

        mine = self.received_page(self.donor)
        self.assertContains(mine, "Fresh Bread")
        self.assertNotContains(mine, "Apples")

        theirs = self.received_page(self.other_donor)
        self.assertContains(theirs, "Apples")
        self.assertNotContains(theirs, "Fresh Bread")

    def test_recipient_cannot_open_received_requests(self):
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("received_food_requests"))
        self.assertEqual(response.status_code, 403)

    # Regression with Sprint 2 (FB-18 AC10)

    def test_edited_listing_shows_new_title_on_received_requests(self):
        listing = self.make_listing()
        self.send_request(self.recipient, listing)

        self.client.force_login(self.donor)
        self.client.post(
            reverse("edit_food_listing", args=[listing.pk]),
            {
                "title": "Brown Bread",
                "category": "Bakery",
                "quantity": 5,
                "location": "Harrow",
                "collection_deadline": (
                    timezone.now() + timedelta(days=3)
                ).strftime("%Y-%m-%dT%H:%M"),
                "description": "",
            },
        )

        received = self.received_page(self.donor)
        self.assertContains(received, "Brown Bread")
        self.assertEqual(FoodRequest.objects.get().food_listing, listing)

    def test_deleting_a_listing_removes_its_requests(self):
        listing = self.make_listing()
        self.send_request(self.recipient, listing)

        self.client.force_login(self.donor)
        self.client.post(reverse("delete_food_listing", args=[listing.pk]))

        self.assertFalse(FoodRequest.objects.exists())
        self.assertContains(
            self.received_page(self.donor),
            "You have not received any food requests yet.",
        )
