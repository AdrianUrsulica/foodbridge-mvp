from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import FoodListing, FoodRequest


class FoodListingModelTests(TestCase):

    def setUp(self):
        self.donor = get_user_model().objects.create_user(
            username="testdonor",
            email="donor@example.com",
            password="TestPassword123!",
            role="DONOR"
        )

    def test_food_listing_creation(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=15,
            location="Wembley, London",
            collection_deadline=timezone.now() + timedelta(days=1),
            description="Fresh bread available for collection."
        )

        self.assertEqual(listing.title, "Fresh Bread")
        self.assertEqual(listing.donor, self.donor)
        self.assertEqual(listing.quantity, 15)
        self.assertEqual(
            listing.status,
            FoodListing.Status.AVAILABLE
        )

    
    def test_food_listing_rejects_zero_quantity(self):
        listing = FoodListing(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=0,
            location="Wembley, London",
            collection_deadline=timezone.now() + timedelta(days=1)
        )

        with self.assertRaises(ValidationError):
            listing.full_clean()

    def test_food_listing_rejects_negative_quantity(self):
        listing = FoodListing(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=-5,
            location="Wembley, London",
            collection_deadline=timezone.now() + timedelta(days=1)
        )

        with self.assertRaises(ValidationError):
            listing.full_clean()


    
    def test_food_listing_requires_title(self):
        listing = FoodListing(
            donor=self.donor,
            title="",
            category="Bakery",
            quantity=15,
            location="Wembley, London",
            collection_deadline=timezone.now() + timedelta(days=1)
        )

        with self.assertRaises(ValidationError):
            listing.full_clean()
    

    def test_food_listing_rejects_whitespace_only_title(self):
        listing = FoodListing(
            donor=self.donor,
            title="   ",
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=1)
        )

        with self.assertRaises(ValidationError):
            listing.full_clean()

    
    def test_food_listing_rejects_past_deadline(self):
        listing = FoodListing(
            donor=self.donor,
            title="Fresh Vegetables",
            category="Vegetables",
            quantity=10,
            location="London",
            collection_deadline=timezone.now() - timedelta(days=1),
        )

        with self.assertRaises(ValidationError):
            listing.full_clean()

    
    def test_food_listing_accepts_future_deadline(self):
        listing = FoodListing(
            donor=self.donor,
            title="Fresh Vegetables",
            category="Vegetables",
            quantity=10,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=1),
        )

        listing.full_clean()

        self.assertEqual(
            listing.donor,
            self.donor
        )
    
    def test_recipient_cannot_own_food_listing(self):
        recipient = get_user_model().objects.create_user(
            username="testrecipient",
            email="recipient@example.com",
            password="TestPassword123!",
            role="RECIPIENT"
        )

        listing = FoodListing(
            donor=recipient,
            title="Fresh Bread",
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=1)
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Only users with the Donor role can own food listings."
        ):
            listing.full_clean()


class DonationHistoryTests(TestCase):

    def setUp(self):
        self.donor = get_user_model().objects.create_user(
            username="historydonor",
            email="historydonor@example.com",
            password="TestPassword123!",
            role="DONOR",
        )

        self.recipient = get_user_model().objects.create_user(
            username="historyrecipient",
            email="historyrecipient@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

        self.url = reverse("donation_history")

    def test_login_required(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_donor_empty_history(self):
        self.client.force_login(self.donor)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "No completed donations to display yet."
        )

    def test_recipient_empty_history(self):
        self.client.force_login(self.recipient)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "No completed donations to display yet."
        )


    def test_donor_can_view_completed_donation(self):
        completed_at = timezone.now()

        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=completed_at + timedelta(days=1),
            status=FoodListing.Status.COMPLETED,
            completed_at=completed_at,
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
            collected_at=completed_at,
        )

        self.client.force_login(self.donor)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fresh Bread")
        self.assertContains(response, self.recipient.username)
        self.assertContains(response, "Completed")
        self.assertContains(
            response,
            completed_at.strftime("%d %b %Y"),
        )


    def test_recipient_can_view_completed_donation(self):
        completed_at = timezone.now()

        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Vegetables",
            category="Vegetables",
            quantity=8,
            location="London",
            collection_deadline=completed_at + timedelta(days=1),
            status=FoodListing.Status.COMPLETED,
            completed_at=completed_at,
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
            collected_at=completed_at,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fresh Vegetables")
        self.assertContains(response, self.donor.username)
        self.assertContains(response, "Completed")
        self.assertContains(
            response,
            completed_at.strftime("%d %b %Y"),
        )


    def test_donor_cannot_view_another_donors_history(self):
        other_donor = get_user_model().objects.create_user(
            username="otherdonor",
            email="otherdonor@example.com",
            password="TestPassword123!",
            role="DONOR",
        )

        completed_at = timezone.now()

        listing = FoodListing.objects.create(
            donor=other_donor,
            title="Private Food Donation",
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=completed_at + timedelta(days=1),
            status=FoodListing.Status.COMPLETED,
            completed_at=completed_at,
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
            collected_at=completed_at,
        )

        self.client.force_login(self.donor)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Private Food Donation")
        self.assertContains(
            response,
            "No completed donations to display yet."
        )

    def test_recipient_cannot_view_another_recipients_history(self):
        other_recipient = get_user_model().objects.create_user(
            username="otherrecipient",
            email="otherrecipient@example.com",
            password="TestPassword123!",
            role="RECIPIENT",
        )

        completed_at = timezone.now()

        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Private Recipient Donation",
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=completed_at + timedelta(days=1),
            status=FoodListing.Status.COMPLETED,
            completed_at=completed_at,
        )

        FoodRequest.objects.create(
            recipient=other_recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
            collected_at=completed_at,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(
            response,
            "Private Recipient Donation"
        )
        self.assertContains(
            response,
            "No completed donations to display yet."
        )


    def test_donation_history_newest_first(self):
        now = timezone.now()

        for title, days_ago in [
            ("Older Donation", 3),
            ("Newer Donation", 1),
        ]:
            completed_at = now - timedelta(days=days_ago)

            listing = FoodListing.objects.create(
                donor=self.donor,
                title=title,
                category="Bakery",
                quantity=10,
                location="London",
                collection_deadline=now + timedelta(days=1),
                status=FoodListing.Status.COMPLETED,
                completed_at=completed_at,
            )

            FoodRequest.objects.create(
                recipient=self.recipient,
                food_listing=listing,
                status=FoodRequest.Status.ACCEPTED,
                collected_at=completed_at,
            )

        self.client.force_login(self.donor)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        donations = list(response.context["donations"])

        self.assertEqual(len(donations), 2)
        self.assertEqual(
            donations[0].food_listing.title,
            "Newer Donation",
        )
        self.assertEqual(
            donations[1].food_listing.title,
            "Older Donation",
        )

    def test_incomplete_donation_not_in_history(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Incomplete Donation",
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=1),
            status=FoodListing.Status.AVAILABLE,
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.PENDING,
        )

        self.client.force_login(self.donor)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Incomplete Donation")
        self.assertContains(
            response,
            "No completed donations to display yet."
        )

    def test_unconfirmed_collection_not_in_history(self):
        completed_at = timezone.now()

        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Unconfirmed Collection",
            category="Bakery",
            quantity=10,
            location="London",
            collection_deadline=completed_at + timedelta(days=1),
            status=FoodListing.Status.COMPLETED,
            completed_at=completed_at,
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
            collected_at=None,
        )

        self.client.force_login(self.donor)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Unconfirmed Collection")
        self.assertContains(
            response,
            "No completed donations to display yet."
        )


    def test_donation_history_link_on_both_dashboards(self):
        for user in [self.donor, self.recipient]:
            with self.subTest(role=user.role):
                self.client.force_login(user)

                dashboard_url = reverse("role_home")
                response = self.client.get(dashboard_url, follow=True)

                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response,
                    reverse("donation_history"),
                )
