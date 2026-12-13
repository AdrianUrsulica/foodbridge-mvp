from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from datetime import timedelta
from django.utils import timezone
from core.models import FoodListing, FoodRequest

User = get_user_model()


class RegistrationTests(TestCase):
    def test_donor_can_register(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "donor1",
                "email": "donor@example.com",
                "role": "DONOR",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="donor1")
        self.assertEqual(user.role, "DONOR")

    def test_recipient_can_register(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "charity1",
                "email": "charity@example.com",
                "role": "RECIPIENT",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="charity1")
        self.assertEqual(user.role, "RECIPIENT")

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username="first",
            email="same@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        response = self.client.post(
            reverse("register"),
            {
                "username": "second",
                "email": "same@example.com",
                "role": "RECIPIENT",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            User.objects.filter(email="same@example.com").count(),
            1,
        )

class RoleAccessTests(TestCase):
    def setUp(self):
        User.objects.create_user(
            username="donor",
            email="donor@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        User.objects.create_user(
            username="recipient",
            email="recipient@example.com",
            role="RECIPIENT",
            password="StrongPass123!",
        )

    def test_donor_is_sent_to_donor_area(self):
        self.client.login(username="donor", password="StrongPass123!")
        response = self.client.get(reverse("role_home"))
        self.assertRedirects(response, reverse("donor_home"))

    def test_recipient_is_sent_to_recipient_area(self):
        self.client.login(username="recipient", password="StrongPass123!")
        response = self.client.get(reverse("role_home"))
        self.assertRedirects(response, reverse("recipient_home"))

    def test_recipient_cannot_remain_on_donor_page(self):
        self.client.login(username="recipient", password="StrongPass123!")
        response = self.client.get(reverse("donor_home"))
        self.assertRedirects(response, reverse("recipient_home"))

class DonorDashboardTests(TestCase):
    def setUp(self):
        self.donor = User.objects.create_user(
            username="dash_donor",
            email="dash_donor@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        self.client.force_login(self.donor)

    def test_dashboard_has_no_coming_soon_placeholder(self):
        response = self.client.get(reverse("donor_home"))
        self.assertNotContains(response, "coming soon")

    def test_dashboard_links_to_listing_features(self):
        response = self.client.get(reverse("donor_home"))
        self.assertContains(response, reverse("create_food_listing"))
        self.assertContains(response, reverse("my_food_listings"))


class DashboardStatisticsTests(TestCase):
    """FB-22: Dashboard statistics and empty states."""

    def setUp(self):
        self.donor = User.objects.create_user(
            username="stats_donor",
            email="stats_donor@example.com",
            role="DONOR",
            password="StrongPass123!",
        )

        self.recipient = User.objects.create_user(
            username="stats_recipient",
            email="stats_recipient@example.com",
            role="RECIPIENT",
            password="StrongPass123!",
        )

    def test_donor_dashboard_empty_statistics(self):
        self.client.force_login(self.donor)

        response = self.client.get(reverse("donor_home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["active_listings_count"], 0
        )
        self.assertEqual(
            response.context["pending_requests_count"], 0
        )
        self.assertEqual(
            response.context["completed_donations_count"], 0
        )
        self.assertContains(
            response,
            "No upcoming collections at the moment."
        )

    def test_recipient_dashboard_empty_statistics(self):
        self.client.force_login(self.recipient)

        response = self.client.get(reverse("recipient_home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["submitted_requests_count"], 0
        )
        self.assertEqual(
            response.context["accepted_requests_count"], 0
        )
        self.assertEqual(
            response.context["completed_collections_count"], 0
        )
        self.assertContains(
            response,
            "No upcoming collections at the moment."
        )

    def test_donor_active_listing_count(self):
        FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Vegetables",
            category="Vegetables",
            quantity=5,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))

        self.assertEqual(
            response.context["active_listings_count"], 1
        )

    def test_recipient_submitted_request_count(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=3,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("recipient_home"))

        self.assertEqual(
            response.context["submitted_requests_count"], 1
        )


    def test_donor_pending_requests_count(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Apples",
            category="Fruit",
            quantity=5,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.PENDING,
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))

        self.assertEqual(
            response.context["pending_requests_count"], 1
        )

    def test_recipient_accepted_requests_count(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=3,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("recipient_home"))

        self.assertEqual(
            response.context["accepted_requests_count"], 1
        )


    def test_donor_completed_donations_count(self):
        FoodListing.objects.create(
            donor=self.donor,
            title="Completed Food Donation",
            category="Bakery",
            quantity=4,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
            status=FoodListing.Status.COMPLETED,
            completed_at=timezone.now(),
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))

        self.assertEqual(
            response.context["completed_donations_count"], 1
        )

    def test_recipient_completed_collections_count(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Collected Food",
            category="Vegetables",
            quantity=3,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
            status=FoodListing.Status.COMPLETED,
            completed_at=timezone.now(),
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
            collected_at=timezone.now(),
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("recipient_home"))

        self.assertEqual(
            response.context["completed_collections_count"], 1
        )


    def test_donor_upcoming_collections(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Upcoming Bread Collection",
            category="Bakery",
            quantity=4,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            len(response.context["upcoming_collections"]), 1
        )
        self.assertContains(response, "Upcoming Bread Collection")

    def test_recipient_upcoming_collections(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Upcoming Vegetable Collection",
            category="Vegetables",
            quantity=3,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("recipient_home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            len(response.context["upcoming_collections"]), 1
        )
        self.assertContains(
            response,
            "Upcoming Vegetable Collection"
        )


    def test_donor_cannot_see_other_donor_statistics(self):
        other_donor = User.objects.create_user(
            username="other_donor",
            email="other_donor@example.com",
            role="DONOR",
            password="StrongPass123!",
        )

        FoodListing.objects.create(
            donor=other_donor,
            title="Other Donor Food",
            category="Bakery",
            quantity=5,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))

        self.assertEqual(
            response.context["active_listings_count"], 0
        )
        self.assertNotContains(response, "Other Donor Food")

    def test_recipient_cannot_see_other_recipient_statistics(self):
        other_recipient = User.objects.create_user(
            username="other_recipient",
            email="other_recipient@example.com",
            role="RECIPIENT",
            password="StrongPass123!",
        )

        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Other Recipient Food",
            category="Vegetables",
            quantity=3,
            location="London",
            collection_deadline=timezone.now() + timedelta(days=2),
        )

        FoodRequest.objects.create(
            recipient=other_recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.recipient)
        response = self.client.get(reverse("recipient_home"))

        self.assertEqual(
            response.context["submitted_requests_count"], 0
        )
        self.assertEqual(
            response.context["accepted_requests_count"], 0
        )
        self.assertNotContains(response, "Other Recipient Food")


    def test_expired_listing_not_counted_as_active(self):
        FoodListing.objects.create(
            donor=self.donor,
            title="Expired Food Listing",
            category="Bakery",
            quantity=3,
            location="London",
            collection_deadline=timezone.now() - timedelta(days=1),
            status=FoodListing.Status.AVAILABLE,
        )

        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))

        self.assertEqual(
            response.context["active_listings_count"], 0
        )

    def test_expired_collection_not_shown_as_upcoming(self):
        listing = FoodListing.objects.create(
            donor=self.donor,
            title="Expired Collection",
            category="Vegetables",
            quantity=4,
            location="London",
            collection_deadline=timezone.now() - timedelta(days=1),
        )

        FoodRequest.objects.create(
            recipient=self.recipient,
            food_listing=listing,
            status=FoodRequest.Status.ACCEPTED,
        )

        for user, dashboard in [
            (self.donor, "donor_home"),
            (self.recipient, "recipient_home"),
        ]:
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse(dashboard))

                self.assertEqual(
                    len(response.context["upcoming_collections"]), 0
                )
                self.assertNotContains(
                    response, "Expired Collection"
                )

    def test_donor_dashboard_navigation_links(self):
        self.client.force_login(self.donor)

        response = self.client.get(reverse("donor_home"))

        self.assertEqual(response.status_code, 200)

        for url_name in [
            "create_food_listing",
            "my_food_listings",
            "received_food_requests",
            "donor_collection_confirmations",
        ]:
            with self.subTest(url_name=url_name):
                self.assertContains(
                    response,
                    reverse(url_name),
                )

    def test_recipient_dashboard_navigation_links(self):
        self.client.force_login(self.recipient)

        response = self.client.get(reverse("recipient_home"))

        self.assertEqual(response.status_code, 200)

        for url_name in [
            "food_listings",
            "my_food_requests",
        ]:
            with self.subTest(url_name=url_name):
                self.assertContains(
                    response,
                    reverse(url_name),
                )
