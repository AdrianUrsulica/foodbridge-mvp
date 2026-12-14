
from django.test import SimpleTestCase
from django.template.loader import get_template


class DonorDashboardHTMLTests(SimpleTestCase):

    def test_donor_dashboard_has_balanced_anchor_tags(self):
        template = get_template("accounts/donor_home.html")
        html = template.template.source

        self.assertEqual(
            html.count("<a "),
            html.count("</a>"),
            "Donor dashboard contains an unmatched HTML anchor tag.",
        )
