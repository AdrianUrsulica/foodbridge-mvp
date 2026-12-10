from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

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