"""FB-23 Sprint 4 testing and regression tests.

End-to-end and cross-story checks for the Sprint 4 features:
FB-19 Confirm Food Collection, FB-20 Mark Donation as Completed,
FB-21 Donation History and FB-22 Dashboard Improvements.
Each test names the FB-23 acceptance criterion (AC) it covers.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing, FoodRequest


class Sprint4WorkflowTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        def make_user(name, role):
            return User.objects.create_user(
                username=name,
                email=f"{name}@example.com",
                password="TestPassword123!",
                role=role,
            )

        cls.donor = make_user("fb23_donor", User.Role.DONOR)
        cls.other_donor = make_user("fb23_donor2", User.Role.DONOR)
        cls.recipient = make_user("fb23_recipient", User.Role.RECIPIENT)
        cls.other_recipient = make_user("fb23_recipient2", User.Role.RECIPIENT)

    # ---------- helpers ----------

    def make_listing(self, donor=None, title="FB23 Veg Box", days=2,
                     status=FoodListing.Status.AVAILABLE):
        return FoodListing.objects.create(
            donor=donor or self.donor,
            title=title,
            category="Vegetables",
            quantity=4,
            location="Harrow, London",
            collection_deadline=timezone.now() + timedelta(days=days),
            status=status,
        )

    def make_request(self, listing, recipient=None,
                     status=FoodRequest.Status.ACCEPTED, collected=False):
        return FoodRequest.objects.create(
            recipient=recipient or self.recipient,
            food_listing=listing,
            status=status,
            collected_at=timezone.now() if collected else None,
        )

    def make_completed_donation(self, donor=None, recipient=None,
                                title="FB23 Completed Soup"):
        listing = self.make_listing(
            donor=donor, title=title, status=FoodListing.Status.COMPLETED
        )
        listing.completed_at = timezone.now()
        listing.save()
        food_request = self.make_request(
            listing, recipient=recipient, collected=True
        )
        return listing, food_request

    # ---------- full workflow ----------

    def test_full_sprint4_workflow_from_request_to_history(self):
        """AC1-AC6: request, accept, confirm collection, complete, history."""
        listing = self.make_listing()

        # Recipient requests the listing (Sprint 3 feature, regression).
        self.client.force_login(self.recipient)
        self.client.post(reverse("request_food_listing", args=[listing.pk]))
        food_request = FoodRequest.objects.get(
            recipient=self.recipient, food_listing=listing
        )

        # Donor accepts it.
        self.client.force_login(self.donor)
        self.client.post(reverse("accept_food_request", args=[food_request.pk]))
        food_request.refresh_from_db()
        self.assertEqual(food_request.status, FoodRequest.Status.ACCEPTED)

        # Recipient confirms collection (FB-19).
        self.client.force_login(self.recipient)
        response = self.client.post(
            reverse("confirm_food_collection", args=[food_request.pk]),
            follow=True,
        )
        food_request.refresh_from_db()
        self.assertIsNotNone(food_request.collected_at)
        self.assertContains(response, "Food collection confirmed successfully!")

        # Donor sees the confirmation and completes the donation (FB-20).
        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_collection_confirmations"))
        self.assertContains(response, "FB23 Veg Box")
        self.client.post(reverse("complete_donation", args=[listing.pk]))
        listing.refresh_from_db()
        self.assertEqual(listing.status, FoodListing.Status.COMPLETED)
        self.assertIsNotNone(listing.completed_at)

        # Both users see it in their donation history (FB-21).
        response = self.client.get(reverse("donation_history"))
        self.assertContains(response, "FB23 Veg Box")
        self.assertContains(response, "fb23_recipient")

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("donation_history"))
        self.assertContains(response, "FB23 Veg Box")
        self.assertContains(response, "fb23_donor")

    # ---------- FB-19 confirm collection ----------

    def test_other_recipient_cannot_confirm_collection(self):
        """AC1 / AC9: only the recipient who made the request can confirm."""
        food_request = self.make_request(self.make_listing())
        self.client.force_login(self.other_recipient)
        response = self.client.post(
            reverse("confirm_food_collection", args=[food_request.pk])
        )
        self.assertEqual(response.status_code, 404)
        food_request.refresh_from_db()
        self.assertIsNone(food_request.collected_at)

    def test_pending_request_cannot_be_confirmed(self):
        """AC1: only accepted requests can be confirmed as collected."""
        food_request = self.make_request(
            self.make_listing(), status=FoodRequest.Status.PENDING
        )
        self.client.force_login(self.recipient)
        self.client.post(
            reverse("confirm_food_collection", args=[food_request.pk])
        )
        food_request.refresh_from_db()
        self.assertIsNone(food_request.collected_at)

    def test_collection_cannot_be_confirmed_twice(self):
        """AC2: the first timestamp is kept and a second one is refused."""
        food_request = self.make_request(self.make_listing(), collected=True)
        first_time = food_request.collected_at
        self.client.force_login(self.recipient)
        response = self.client.post(
            reverse("confirm_food_collection", args=[food_request.pk]),
            follow=True,
        )
        food_request.refresh_from_db()
        self.assertEqual(food_request.collected_at, first_time)
        self.assertContains(response, "Collection has already been confirmed.")

    def test_collection_refused_after_deadline_expired(self):
        """AC13: an accepted request past its deadline cannot be confirmed."""
        listing = self.make_listing(status=FoodListing.Status.UNAVAILABLE)
        food_request = self.make_request(listing)
        FoodListing.objects.filter(pk=listing.pk).update(
            collection_deadline=timezone.now() - timedelta(hours=1)
        )
        self.client.force_login(self.recipient)
        response = self.client.post(
            reverse("confirm_food_collection", args=[food_request.pk]),
            follow=True,
        )
        food_request.refresh_from_db()
        self.assertIsNone(food_request.collected_at)
        self.assertContains(response, "The collection deadline has expired.")

    def test_donor_cannot_confirm_collection(self):
        """AC9: donors are blocked from the recipient-only action."""
        food_request = self.make_request(self.make_listing())
        self.client.force_login(self.donor)
        response = self.client.post(
            reverse("confirm_food_collection", args=[food_request.pk])
        )
        self.assertEqual(response.status_code, 403)

    # ---------- FB-20 complete donation ----------

    def test_other_donor_cannot_complete_donation(self):
        """AC3 / AC9: donors can complete only their own donations."""
        listing = self.make_listing(status=FoodListing.Status.UNAVAILABLE)
        self.make_request(listing, collected=True)
        self.client.force_login(self.other_donor)
        response = self.client.post(
            reverse("complete_donation", args=[listing.pk])
        )
        self.assertEqual(response.status_code, 404)
        listing.refresh_from_db()
        self.assertNotEqual(listing.status, FoodListing.Status.COMPLETED)

    def test_cannot_complete_before_collection_confirmed(self):
        """AC3: completion needs a confirmed collection first."""
        listing = self.make_listing(status=FoodListing.Status.UNAVAILABLE)
        self.make_request(listing, collected=False)
        self.client.force_login(self.donor)
        self.client.post(reverse("complete_donation", args=[listing.pk]))
        listing.refresh_from_db()
        self.assertNotEqual(listing.status, FoodListing.Status.COMPLETED)

    def test_completed_donation_cannot_receive_new_requests(self):
        """AC4: a completed listing is hidden and cannot be requested."""
        listing, _ = self.make_completed_donation()
        self.client.force_login(self.other_recipient)

        response = self.client.get(reverse("food_listings"))
        self.assertNotIn(listing, list(response.context["listings"]))

        self.client.post(reverse("request_food_listing", args=[listing.pk]))
        self.assertFalse(
            FoodRequest.objects.filter(
                recipient=self.other_recipient, food_listing=listing
            ).exists()
        )

    # ---------- FB-21 donation history ----------

    def test_history_shows_only_own_completed_donations(self):
        """AC5 / AC9: each user sees only their own history."""
        self.make_completed_donation(title="FB23 Mine")
        self.make_completed_donation(
            donor=self.other_donor,
            recipient=self.other_recipient,
            title="FB23 Someone Else",
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donation_history"))
        self.assertContains(response, "FB23 Mine")
        self.assertNotContains(response, "FB23 Someone Else")

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("donation_history"))
        self.assertContains(response, "FB23 Mine")
        self.assertNotContains(response, "FB23 Someone Else")

    def test_history_excludes_donations_not_completed(self):
        """AC6: collected but not completed donations are not listed."""
        listing = self.make_listing(
            title="FB23 Not Finished", status=FoodListing.Status.UNAVAILABLE
        )
        self.make_request(listing, collected=True)
        self.client.force_login(self.donor)
        response = self.client.get(reverse("donation_history"))
        self.assertNotContains(response, "FB23 Not Finished")
        self.assertContains(response, "No completed donations to display yet.")

    # ---------- FB-22 dashboards ----------

    def test_donor_dashboard_counts_are_user_specific(self):
        """AC7: donor counts include only this donor's data."""
        available = self.make_listing(title="FB23 Available")
        self.make_request(
            available, recipient=self.other_recipient,
            status=FoodRequest.Status.PENDING,
        )
        self.make_completed_donation()
        # Another donor's data must not be counted.
        self.make_listing(donor=self.other_donor, title="FB23 Other Donor")

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))
        self.assertEqual(response.context["active_listings_count"], 1)
        self.assertEqual(response.context["pending_requests_count"], 1)
        self.assertEqual(response.context["completed_donations_count"], 1)

    def test_recipient_dashboard_counts_and_upcoming_collections(self):
        """AC7 / AC14: recipient counts and upcoming collections."""
        self.make_request(
            self.make_listing(title="FB23 Pending"),
            status=FoodRequest.Status.PENDING,
        )
        upcoming = self.make_request(
            self.make_listing(title="FB23 Upcoming",
                              status=FoodListing.Status.UNAVAILABLE)
        )
        self.make_request(
            self.make_listing(title="FB23 Collected",
                              status=FoodListing.Status.UNAVAILABLE),
            collected=True,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("recipient_home"))
        self.assertEqual(response.context["submitted_requests_count"], 3)
        self.assertEqual(response.context["accepted_requests_count"], 2)
        self.assertEqual(response.context["completed_collections_count"], 1)
        self.assertEqual(
            list(response.context["upcoming_collections"]), [upcoming]
        )
        self.assertContains(response, "FB23 Upcoming")

    def test_upcoming_collection_leaves_donor_dashboard_after_collection(self):
        """AC14: once collected, it is no longer an upcoming collection."""
        listing = self.make_listing(
            title="FB23 Soon", status=FoodListing.Status.UNAVAILABLE
        )
        food_request = self.make_request(listing)

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))
        self.assertIn(food_request, list(response.context["upcoming_collections"]))

        self.client.force_login(self.recipient)
        self.client.post(
            reverse("confirm_food_collection", args=[food_request.pk])
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))
        self.assertNotIn(
            food_request, list(response.context["upcoming_collections"])
        )

    def test_empty_dashboard_shows_empty_state(self):
        """AC8: a new user sees zero counts and an empty-state message."""
        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))
        self.assertEqual(response.context["active_listings_count"], 0)
        self.assertContains(response, "No upcoming collections at the moment.")

    # ---------- access control and regression ----------

    def test_dashboards_redirect_wrong_role(self):
        """AC9: each dashboard is only for its own role."""
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("donor_home"))
        self.assertRedirects(response, reverse("recipient_home"))

        self.client.force_login(self.donor)
        response = self.client.get(reverse("recipient_home"))
        self.assertRedirects(response, reverse("donor_home"))

    def test_logged_out_user_sent_to_login(self):
        """AC9 / AC10: Sprint 4 pages require login."""
        for name in ["donation_history", "donor_collection_confirmations",
                     "donor_home", "recipient_home"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse("login"), response.url, name)

    def test_recipient_cannot_view_collection_confirmations(self):
        """AC9: the donor-only confirmations page is blocked for recipients."""
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("donor_collection_confirmations"))
        self.assertEqual(response.status_code, 403)
