"""FB-37: the success message on My Food Listings must be shown only once.

Defect found during FB-18 testing (M11): base.html shows messages on every
page, and my_food_listings.html also showed them, so each message appeared
twice after editing or deleting a listing.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import FoodListing


class SingleSuccessMessageTests(TestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="donor37",
            email="donor37@example.com",
            password="TestPassword123!",
            role=User.Role.DONOR,
        )
        self.deadline = timezone.now() + timedelta(days=2)
        self.listing = FoodListing.objects.create(
            donor=self.donor,
            title="Fresh Bread",
            category="Bakery",
            quantity=10,
            location="Wembley, London",
            collection_deadline=self.deadline,
        )
        self.client.login(username="donor37", password="TestPassword123!")

    def test_edit_message_is_shown_once(self):
        response = self.client.post(
            reverse("edit_food_listing", args=[self.listing.pk]),
            {
                "title": "Fresh Bread",
                "category": "Bakery",
                "quantity": 5,
                "location": "Wembley, London",
                "collection_deadline": self.deadline.strftime("%Y-%m-%dT%H:%M"),
                "description": "",
            },
            follow=True,
        )
        page = response.content.decode()
        self.assertEqual(page.count("was updated."), 1)

    def test_delete_message_is_shown_once(self):
        response = self.client.post(
            reverse("delete_food_listing", args=[self.listing.pk]),
            follow=True,
        )
        page = response.content.decode()
        self.assertEqual(page.count("was deleted."), 1)
