from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Product, ProductVariant


class CartQuantityUpdateTests(TestCase):
    def setUp(self):
        self.agent = User.objects.create_user(
            username="cart-agent",
            password="TestPassword!739",
            staff_id="CART-AGENT",
        )
        self.product = Product.objects.create(
            name="Everyday Shoe",
            sku="CART-SHOE-001",
            category="CASUAL",
            cost_price="500.00",
            selling_price="1200.00",
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            size="42",
            colour="Standard",
            stock_quantity=5,
        )
        self.client.force_login(self.agent)
        session = self.client.session
        session["sales_cart"] = {str(self.variant.pk): 1}
        session.save()

    def test_agent_can_update_cart_quantity(self):
        response = self.client.post(
            reverse("sales_cart_update", args=[self.variant.pk]),
            {"quantity": "3"},
        )
        self.assertRedirects(response, reverse("my_sales"))
        self.assertEqual(
            self.client.session["sales_cart"],
            {str(self.variant.pk): 3},
        )

    def test_quantity_above_available_stock_is_rejected(self):
        response = self.client.post(
            reverse("sales_cart_update", args=[self.variant.pk]),
            {"quantity": "6"},
        )
        self.assertRedirects(response, reverse("my_sales"))
        self.assertEqual(
            self.client.session["sales_cart"],
            {str(self.variant.pk): 1},
        )

    def test_zero_quantity_is_rejected(self):
        response = self.client.post(
            reverse("sales_cart_update", args=[self.variant.pk]),
            {"quantity": "0"},
        )
        self.assertRedirects(response, reverse("my_sales"))
        self.assertEqual(
            self.client.session["sales_cart"],
            {str(self.variant.pk): 1},
        )

    def test_update_requires_post(self):
        response = self.client.get(
            reverse("sales_cart_update", args=[self.variant.pk])
        )
        self.assertEqual(response.status_code, 405)

    def test_inactive_variant_cannot_be_updated(self):
        self.variant.is_active = False
        self.variant.save(update_fields=["is_active"])
        response = self.client.post(
            reverse("sales_cart_update", args=[self.variant.pk]),
            {"quantity": "2"},
        )
        self.assertRedirects(response, reverse("my_sales"))
        self.assertEqual(
            self.client.session["sales_cart"],
            {str(self.variant.pk): 1},
        )
