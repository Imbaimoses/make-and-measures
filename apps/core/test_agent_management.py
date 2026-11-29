from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User


class AgentManagementTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="manager",
            password="managerpass",
        )

        self.agent = User.objects.create_user(
            username="agentone",
            password="agentpass",
            role=User.Role.AGENT,
        )

    def test_admin_can_create_agent_with_simple_password(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("agent_create"),
            {"username": "newagent", "password": "abc"},
        )

        self.assertRedirects(
            response,
            reverse("agent_list"),
            fetch_redirect_response=False,
        )

        agent = User.objects.get(username="newagent")

        self.assertEqual(agent.role, User.Role.AGENT)
        self.assertTrue(agent.check_password("abc"))
        self.assertNotEqual(agent.password, "abc")
        self.assertTrue(agent.must_change_password)
        self.assertIsNone(agent.staff_id)

    def test_blank_password_is_rejected(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("agent_create"),
            {"username": "newagent", "password": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            User.objects.filter(username="newagent").exists()
        )

    def test_duplicate_username_is_rejected(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("agent_create"),
            {"username": "AGENTONE", "password": "simple"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            User.objects.filter(username__iexact="agentone").count(),
            1,
        )

    def test_admin_can_edit_agent_username(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("agent_edit", args=[self.agent.pk]),
            {"username": "renamedagent"},
        )

        self.assertRedirects(
            response,
            reverse("agent_list"),
            fetch_redirect_response=False,
        )

        self.agent.refresh_from_db()
        self.assertEqual(self.agent.username, "renamedagent")

    def test_admin_can_set_simple_agent_password(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("agent_password_reset", args=[self.agent.pk]),
            {"password": "123"},
        )

        self.assertRedirects(
            response,
            reverse("agent_list"),
            fetch_redirect_response=False,
        )

        self.agent.refresh_from_db()
        self.assertTrue(self.agent.check_password("123"))
        self.assertTrue(self.agent.must_change_password)

    def test_admin_can_suspend_agent(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse("agent_account_action", args=[self.agent.pk]),
            {"action": "suspend"},
        )

        self.agent.refresh_from_db()
        self.assertFalse(self.agent.is_active)

    def test_admin_can_reactivate_agent(self):
        self.agent.is_active = False
        self.agent.save()

        self.client.force_login(self.admin)

        self.client.post(
            reverse("agent_account_action", args=[self.agent.pk]),
            {"action": "activate"},
        )

        self.agent.refresh_from_db()
        self.assertTrue(self.agent.is_active)

    def test_admin_can_archive_without_deleting_agent(self):
        self.client.force_login(self.admin)

        self.client.post(
            reverse("agent_account_action", args=[self.agent.pk]),
            {"action": "archive"},
        )

        self.agent.refresh_from_db()

        self.assertTrue(self.agent.is_archived)
        self.assertFalse(self.agent.is_active)
        self.assertTrue(
            User.objects.filter(pk=self.agent.pk).exists()
        )

    def test_admin_can_restore_archived_agent(self):
        self.agent.is_archived = True
        self.agent.is_active = False
        self.agent.save()

        self.client.force_login(self.admin)

        self.client.post(
            reverse("agent_account_action", args=[self.agent.pk]),
            {"action": "restore"},
        )

        self.agent.refresh_from_db()

        self.assertFalse(self.agent.is_archived)
        self.assertTrue(self.agent.is_active)

    def test_agent_cannot_open_user_directory(self):
        self.client.force_login(self.agent)

        response = self.client.get(reverse("agent_list"))

        self.assertEqual(response.status_code, 403)

    def test_agent_cannot_create_users(self):
        self.client.force_login(self.agent)

        response = self.client.get(reverse("agent_create"))

        self.assertEqual(response.status_code, 403)

    def test_agent_cannot_edit_another_account(self):
        self.client.force_login(self.agent)

        response = self.client.get(
            reverse("agent_edit", args=[self.agent.pk])
        )

        self.assertEqual(response.status_code, 403)

    def test_agent_cannot_reset_another_account_password(self):
        self.client.force_login(self.agent)

        response = self.client.get(
            reverse("agent_password_reset", args=[self.agent.pk])
        )

        self.assertEqual(response.status_code, 403)

    def test_agent_cannot_suspend_or_archive_accounts(self):
        self.client.force_login(self.agent)

        response = self.client.post(
            reverse("agent_account_action", args=[self.agent.pk]),
            {"action": "archive"},
        )

        self.assertEqual(response.status_code, 403)

    def test_new_agent_must_change_password_first(self):
        self.agent.must_change_password = True
        self.agent.save()

        response = self.client.post(
            reverse("login"),
            {
                "username": "agentone",
                "password": "agentpass",
            },
        )

        self.assertRedirects(
            response,
            reverse("force_password_change"),
            fetch_redirect_response=False,
        )

    def test_archived_accounts_are_hidden_from_default_directory(self):
        self.agent.is_archived = True
        self.agent.is_active = False
        self.agent.save()

        self.client.force_login(self.admin)

        response = self.client.get(reverse("agent_list"))

        self.assertNotContains(response, "agentone")

    def test_archived_accounts_appear_in_archived_filter(self):
        self.agent.is_archived = True
        self.agent.is_active = False
        self.agent.save()

        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("agent_list"),
            {"status": "archived"},
        )

        self.assertContains(response, "agentone")
