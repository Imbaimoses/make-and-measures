from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.admin import make_measures_admin_site


class DashboardAccessTests(TestCase):

    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username="admin.test",
            password="AdminTestPass!829",
            staff_id="MMA-ADM-TEST",
            full_name="Test Administrator",
        )

        self.agent_user = User.objects.create_user(
            username="agent.test",
            password="AgentTestPass!829",
            staff_id="MMA-AGT-TEST",
            full_name="Test Agent",
        )

    def test_anonymous_home_redirects_to_login(self):
        response = self.client.get(reverse("home"))

        self.assertRedirects(
            response,
            reverse("login"),
            fetch_redirect_response=False,
        )

    def test_admin_home_redirects_to_admin_dashboard(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("home"))

        self.assertRedirects(
            response,
            reverse("admin_dashboard"),
            fetch_redirect_response=False,
        )

    def test_agent_home_redirects_to_agent_dashboard(self):
        self.client.force_login(self.agent_user)

        response = self.client.get(reverse("home"))

        self.assertRedirects(
            response,
            reverse("agent_dashboard"),
            fetch_redirect_response=False,
        )

    def test_admin_can_open_admin_dashboard(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Administrator Dashboard")

    def test_agent_can_open_agent_dashboard(self):
        self.client.force_login(self.agent_user)

        response = self.client.get(reverse("agent_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Agent Dashboard")

    def test_anonymous_user_cannot_open_admin_dashboard(self):
        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(
            reverse("login"),
            response.url,
        )

    def test_agent_cannot_open_admin_dashboard(self):
        self.client.force_login(self.agent_user)

        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 403)

    def test_agent_cannot_open_django_admin_directly(self):
        self.client.force_login(self.agent_user)

        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 403)

    def test_admin_can_open_django_admin(self):
        self.client.force_login(self.admin_user)

        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 200)

    def test_custom_user_is_registered_in_make_measures_admin(self):
        self.assertIn(
            User,
            make_measures_admin_site._registry,
        )

    def test_agent_login_redirects_to_agent_dashboard(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "agent.test",
                "password": "AgentTestPass!829",
            },
        )

        self.assertRedirects(
            response,
            reverse("agent_dashboard"),
            fetch_redirect_response=False,
        )

    def test_admin_login_redirects_to_admin_dashboard(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "admin.test",
                "password": "AdminTestPass!829",
            },
        )

        self.assertRedirects(
            response,
            reverse("admin_dashboard"),
            fetch_redirect_response=False,
        )

    def test_logout_requires_post(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("logout"))

        self.assertEqual(response.status_code, 405)

    def test_logout_ends_the_session(self):
        self.client.force_login(self.admin_user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(
            response,
            reverse("login"),
            fetch_redirect_response=False,
        )

        protected_response = self.client.get(
            reverse("admin_dashboard")
        )

        self.assertEqual(protected_response.status_code, 302)
