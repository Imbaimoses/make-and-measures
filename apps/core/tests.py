from decimal import Decimal
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.admin import make_measures_admin_site
from apps.catalog.models import Product, ProductVariant
from apps.sales.models import Sale, SaleItem
from apps.commissions.services import accrue_sale_commissions
from apps.expenses.models import Expense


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
        self.assertContains(response, "BUSINESS OVERVIEW")

    def test_agent_can_open_agent_dashboard(self):
        self.client.force_login(self.agent_user)

        response = self.client.get(reverse("agent_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "YOUR WORKSPACE")


    def test_admin_sales_card_contains_analytics_and_other_coming_soon_cards_remain(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("admin_dashboard"))
        self.assertNotContains(response, "Business sales summary")
        self.assertNotContains(response, "Partner profit (20%)")
        self.assertContains(response, "Business Summary")
        self.assertContains(response, "Recently added shoes")
        self.assertContains(response, "Inventory")
        self.assertContains(response, "Soon")
        self.assertContains(response, "Products")

    def test_partner_summary_shows_personal_sales_without_admin_financial_details(self):
        self.client.force_login(self.agent_user)
        response = self.client.get(reverse("agent_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "MY BUSINESS SUMMARY")
        self.assertNotContains(response, "My profit today")
        self.assertContains(response, "Business Summary")
        self.assertNotContains(response, "20%")
        self.assertNotContains(response, "Operating expenses")
        self.assertNotContains(response, "Final business profit")
        self.assertNotContains(response, "Commission")
        self.assertNotContains(response, "Delivery transport")


    def test_admin_business_summary_has_full_financial_analysis(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("business_summary_admin"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Business Summary")
        self.assertContains(response, "Partner profit (20%)")
        self.assertContains(response, "Operating expenses")
        self.assertContains(response, "Final business profit")
        self.assertContains(response, "Best-selling shoes")
        self.assertContains(response, "Low-stock alerts")

    def test_partner_business_summary_hides_confidential_business_financials(self):
        self.client.force_login(self.agent_user)
        response = self.client.get(reverse("business_summary_partner"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My Business Summary")
        self.assertContains(response, "My profit today")
        self.assertContains(response, "My total profit")
        self.assertNotContains(response, "20%")
        self.assertNotContains(response, "Operating expenses")
        self.assertNotContains(response, "Final business profit")
        self.assertNotContains(response, "Slow-moving products")
        self.assertNotContains(response, "Low-stock alerts")

    def test_partner_cannot_open_admin_business_summary(self):
        self.client.force_login(self.agent_user)
        response = self.client.get(reverse("business_summary_admin"))
        self.assertEqual(response.status_code, 403)

    def test_admin_cannot_open_partner_business_summary(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("business_summary_partner"))
        self.assertEqual(response.status_code, 403)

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

    
    def test_admin_dashboard_displays_active_shoes_and_cost_price(self):
        product = Product.objects.create(
            name="Dashboard Test Shoe",
            sku="DASH-ADMIN-001",
            category="CASUAL",
            cost_price="1200.00",
            selling_price="2500.00",
        )
        ProductVariant.objects.create(
            product=product, size="42", colour="Black", stock_quantity=3
        )
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Dashboard Test Shoe")
        self.assertContains(response, "1200.00")
        self.assertContains(response, "2500.00")
        self.assertContains(response, "3 pairs")

    def test_partner_dashboard_displays_only_active_in_stock_shoes_and_hides_cost(self):
        available = Product.objects.create(
            name="Partner Available Shoe",
            sku="DASH-PARTNER-001",
            category="CASUAL",
            cost_price="1200.00",
            selling_price="2500.00",
        )
        ProductVariant.objects.create(
            product=available, size="41", colour="Brown", stock_quantity=2
        )
        out_of_stock = Product.objects.create(
            name="Out Of Stock Shoe",
            sku="DASH-PARTNER-002",
            category="CASUAL",
            cost_price="1000.00",
            selling_price="2000.00",
        )
        ProductVariant.objects.create(
            product=out_of_stock, size="40", colour="Black", stock_quantity=0
        )
        self.client.force_login(self.agent_user)
        response = self.client.get(reverse("agent_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Partner Available Shoe")
        self.assertContains(response, "41")
        self.assertNotContains(response, "Out Of Stock Shoe")
        self.assertNotContains(response, "1200.00")
        self.assertContains(response, "2500.00")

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



class LiveDashboardFinanceTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="finance.admin",
            password="FinanceTest!829",
            staff_id="FIN-ADM-01",
        )
        self.partner = User.objects.create_user(
            username="finance.partner",
            password="FinanceTest!829",
            staff_id="FIN-PART-01",
        )
        self.product = Product.objects.create(
            name="Doll Shoes",
            sku="FIN-DOLL-001",
            category="CASUAL",
            cost_price=Decimal("300.00"),
            selling_price=Decimal("400.00"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            size="38",
            colour="Standard",
            stock_quantity=2,
        )
        sale = Sale.objects.create(
            seller=self.partner,
            payment_method=Sale.PaymentMethod.CASH,
            status=Sale.Status.COMPLETE,
            total_amount=Decimal("400.00"),
        )
        item = SaleItem.objects.create(
            sale=sale,
            variant=self.variant,
            product_name="Doll Shoes",
            product_sku="FIN-DOLL-001",
            size="38",
            colour="Standard",
            quantity=1,
            unit_price=Decimal("400.00"),
            cost_price_snapshot=Decimal("300.00"),
            commission_rate_snapshot=Decimal("20.00"),
        )
        accrue_sale_commissions(sale.pk)
        Expense.objects.create(
            category=Expense.Category.TRANSPORT,
            description="Delivery transport",
            amount=Decimal("30.00"),
            expense_date=timezone.localdate(),
            recorded_by=self.admin,
        )

    def test_admin_dashboard_calculates_revenue_commission_expenses_and_net_profit(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("business_summary_admin"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["revenue_today"], Decimal("400.00"))
        self.assertEqual(response.context["gross_profit_today"], Decimal("100.00"))
        self.assertEqual(response.context["commission_today"], Decimal("20.00"))
        self.assertEqual(response.context["partner_profit_today"], Decimal("20.00"))
        self.assertEqual(response.context["expense_today"], Decimal("30.00"))
        self.assertEqual(response.context["net_profit_today"], Decimal("50.00"))


    def test_admin_financial_trend_includes_daily_profit_and_expense_series(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("business_summary_admin"))
        self.assertEqual(response.status_code, 200)
        today_point = response.context["sales_trend"][-1]
        self.assertEqual(today_point["amount"], Decimal("400.00"))
        self.assertEqual(today_point["gross_profit"], Decimal("100.00"))
        self.assertEqual(today_point["partner_profit"], Decimal("20.00"))
        self.assertEqual(today_point["expenses"], Decimal("30.00"))
        self.assertEqual(today_point["net_profit"], Decimal("50.00"))
        self.assertEqual(response.context["expense_statuses"]["today"], "warning")

    def test_admin_marks_never_sold_product_older_than_one_week_as_danger(self):
        product = Product.objects.create(
            name="Unsold Danger Shoe",
            sku="FIN-UNSOLD-DANGER",
            category="CASUAL",
            cost_price=Decimal("500.00"),
            selling_price=Decimal("900.00"),
        )
        Product.objects.filter(pk=product.pk).update(
            created_at=timezone.now() - timedelta(days=9)
        )
        self.client.force_login(self.admin)
        response = self.client.get(reverse("business_summary_admin"))
        alerts = response.context["stock_attention_products"]
        alert = next(row for row in alerts if row["name"] == "Unsold Danger Shoe")
        self.assertEqual(alert["severity"], "danger")
        self.assertIn("Never sold", alert["message"])

    def test_admin_marks_recent_never_sold_product_as_warning(self):
        product = Product.objects.create(
            name="Unsold Watch Shoe",
            sku="FIN-UNSOLD-WATCH",
            category="CASUAL",
            cost_price=Decimal("500.00"),
            selling_price=Decimal("900.00"),
        )
        Product.objects.filter(pk=product.pk).update(
            created_at=timezone.now() - timedelta(days=5)
        )
        self.client.force_login(self.admin)
        response = self.client.get(reverse("business_summary_admin"))
        alerts = response.context["stock_attention_products"]
        alert = next(row for row in alerts if row["name"] == "Unsold Watch Shoe")
        self.assertEqual(alert["severity"], "warning")


    def test_partner_dashboard_shows_only_their_sales_and_earned_commission(self):
        self.client.force_login(self.partner)
        response = self.client.get(reverse("business_summary_partner"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["revenue_today"], Decimal("400.00"))
        self.assertEqual(response.context["commission_today"], Decimal("20.00"))
        self.assertEqual(response.context["my_profit_today"], Decimal("20.00"))
        self.assertEqual(response.context["my_total_profit"], Decimal("20.00"))
        self.assertNotContains(response, "Delivery transport")
