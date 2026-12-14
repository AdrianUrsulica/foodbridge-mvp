from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class ReceivedRequestsLinkTests(TestCase):
    def setUp(self):
        self.donor = User.objects.create_user(
            username="fb36_donor",
            email="fb36_donor@example.com",
            role="DONOR",
            password="StrongPass123!",
        )
        self.recipient = User.objects.create_user(
            username="fb36_recipient",
            email="fb36_recipient@example.com",
            role="RECIPIENT",
            password="StrongPass123!",
        )
        self.link = reverse("received_food_requests")

    def test_donor_sees_link_in_top_menu(self):
        self.client.force_login(self.donor)
        response = self.client.get(reverse("food_listings"))
        self.assertContains(response, self.link)

    def test_donor_sees_link_on_dashboard(self):
        self.client.force_login(self.donor)
        response = self.client.get(reverse("donor_home"))
        self.assertContains(response, self.link)

    def test_recipient_does_not_see_link(self):
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("food_listings"))
        self.assertNotContains(response, self.link)