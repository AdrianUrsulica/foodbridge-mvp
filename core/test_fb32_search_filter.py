from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing


class SearchFilterListingsTests(TestCase):
    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb32_donor",
            email="fb32_donor@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        self.recipient = User.objects.create_user(
            username="fb32_recipient",
            email="fb32_recipient@example.com",
            role="RECIPIENT",
            password="StrongPass123!",
        )
        self.make_listing("Fresh Bread", "Bakery", "London")
        self.make_listing("Bread Rolls", "Bakery", "Leeds")
        self.make_listing("Apples", "Fruit", "London")
        self.url = reverse("food_listings")
        self.client.force_login(self.recipient)

    def make_listing(self, title, category, location, **extra):
        return FoodListing.objects.create(
            donor=self.donor,
            title=title,
            category=category,
            quantity=2,
            location=location,
            collection_deadline=timezone.now() + timedelta(days=1),
            **extra,
        )

    def titles(self, response):
        return [listing.title for listing in response.context["listings"]]

    def test_search_by_title_keyword(self):
        response = self.client.get(self.url, {"q": "bread"})
        self.assertCountEqual(
            self.titles(response), ["Fresh Bread", "Bread Rolls"]
        )

    def test_search_is_case_insensitive(self):
        response = self.client.get(self.url, {"q": "APPLES"})
        self.assertEqual(self.titles(response), ["Apples"])

    def test_filter_by_category(self):
        response = self.client.get(self.url, {"category": "fruit"})
        self.assertEqual(self.titles(response), ["Apples"])

    def test_filter_by_location(self):
        response = self.client.get(self.url, {"location": "leeds"})
        self.assertEqual(self.titles(response), ["Bread Rolls"])

    def test_search_and_filters_combined(self):
        response = self.client.get(
            self.url,
            {"q": "bread", "category": "bakery", "location": "london"},
        )
        self.assertEqual(self.titles(response), ["Fresh Bread"])

    def test_unavailable_and_expired_listings_excluded(self):
        self.make_listing(
            "Bread Unavailable", "Bakery", "London",
            status=FoodListing.Status.UNAVAILABLE,
        )
        expired = self.make_listing("Bread Expired", "Bakery", "London")
        FoodListing.objects.filter(pk=expired.pk).update(
            collection_deadline=timezone.now() - timedelta(hours=1)
        )
        response = self.client.get(self.url, {"q": "bread"})
        self.assertCountEqual(
            self.titles(response), ["Fresh Bread", "Bread Rolls"]
        )

    def test_no_match_shows_message(self):
        response = self.client.get(self.url, {"q": "pizza"})
        self.assertEqual(self.titles(response), [])
        self.assertContains(response, "No food listings match your search.")

    def test_page_has_search_form_and_clear_link(self):
        response = self.client.get(self.url, {"q": "bread"})
        self.assertContains(response, 'name="q"')
        self.assertContains(response, 'name="category"')
        self.assertContains(response, 'name="location"')
        self.assertContains(response, 'value="bread"')
        self.assertContains(response, "Clear")

    def test_no_search_shows_all_available(self):
        response = self.client.get(self.url)
        self.assertEqual(len(self.titles(response)), 3)