from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Product, ProductVariant
from .forms import SaleCheckoutForm
from .models import Sale


class ManualPaymentFormTests(TestCase):
    def test_buy_goods_requires_reference_and_received_confirmation(self):
        form = SaleCheckoutForm(data={"payment_method": Sale.PaymentMethod.BUYGOODS})
        self.assertFalse(form.is_valid())
        self.assertIn("manual_reference", form.errors)
        self.assertIn("manual_payment_received", form.errors)

    def test_buy_goods_accepts_reference_when_payment_is_confirmed(self):
        form = SaleCheckoutForm(data={
            "payment_method": Sale.PaymentMethod.BUYGOODS,
            "manual_reference": " qab12cde34 ",
            "manual_payment_received": "on",
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["manual_reference"], "QAB12CDE34")

    def test_manual_reference_cannot_be_reused_even_with_different_letter_case(self):
        seller = User.objects.create_user(
            username="manual-ref-owner",
            password="TestPassword!739",
            staff_id="MANUAL-REF",
        )
        Sale.objects.create(
            seller=seller,
            payment_method=Sale.PaymentMethod.BUYGOODS,
            mpesa_reference="QAB12CDE34",
            total_amount="1200.00",
        )
        form = SaleCheckoutForm(data={
            "payment_method": Sale.PaymentMethod.POCHI,
            "manual_reference": "qab12cde34",
            "manual_payment_received": "on",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("manual_reference", form.errors)
        self.assertIn("already been recorded", str(form.errors["manual_reference"]))

    def test_pochi_requires_manual_receipt_confirmation(self):
        form = SaleCheckoutForm(data={
            "payment_method": Sale.PaymentMethod.POCHI,
            "manual_reference": "QAB12CDE34",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("manual_payment_received", form.errors)

    def test_manual_methods_remain_available_when_stk_is_not_configured(self):
        form = SaleCheckoutForm(mpesa_enabled=False)
        values = [value for value, label in form.fields["payment_method"].choices]
        self.assertIn(Sale.PaymentMethod.BUYGOODS, values)
        self.assertIn(Sale.PaymentMethod.POCHI, values)
        self.assertNotIn(Sale.PaymentMethod.MPESA, values)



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
