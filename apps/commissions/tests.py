from decimal import Decimal

from django.test import TestCase

from apps.accounts.models import User
from apps.catalog.models import Product, ProductVariant
from apps.sales.models import Sale, SaleItem

from .models import PartnerCommission
from .services import accrue_sale_commissions


class CommissionAccrualTests(TestCase):
    def setUp(self):
        self.partner = User.objects.create_user(
            username="commission-partner",
            password="TestPassword!739",
        )
        self.product = Product.objects.create(
            name="Doll Shoes",
            sku="DOLL-001",
            category="CASUAL",
            cost_price=Decimal("300.00"),
            selling_price=Decimal("400.00"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            size="38",
            colour="Standard",
            stock_quantity=4,
        )

    def make_sale(self, status=Sale.Status.COMPLETE, selling_price="380.00"):
        sale = Sale.objects.create(
            seller=self.partner,
            payment_method=Sale.PaymentMethod.CASH,
            status=status,
            total_amount=Decimal(selling_price),
        )
        item = SaleItem.objects.create(
            sale=sale,
            variant=self.variant,
            product_name=self.product.name,
            product_sku=self.product.sku,
            size=self.variant.size,
            colour=self.variant.colour,
            quantity=1,
            unit_price=Decimal(selling_price),
            cost_price_snapshot=Decimal("300.00"),
            commission_rate_snapshot=Decimal("20.00"),
        )
        return sale, item

    def test_commission_is_created_for_completed_sale_using_actual_price(self):
        sale, item = self.make_sale()
        created = accrue_sale_commissions(sale.pk)

        commission = PartnerCommission.objects.get(sale_item=item)
        self.assertEqual(created, 1)
        self.assertEqual(commission.gross_profit, Decimal("80.00"))
        self.assertEqual(commission.amount_earned, Decimal("16.00"))
        self.assertEqual(commission.rate_percent, Decimal("20.00"))

    def test_pending_sale_does_not_earn_commission(self):
        sale, _ = self.make_sale(status=Sale.Status.PENDING)
        self.assertEqual(accrue_sale_commissions(sale.pk), 0)
        self.assertEqual(PartnerCommission.objects.count(), 0)

    def test_accrual_is_idempotent(self):
        sale, _ = self.make_sale()
        self.assertEqual(accrue_sale_commissions(sale.pk), 1)
        self.assertEqual(accrue_sale_commissions(sale.pk), 0)
        self.assertEqual(PartnerCommission.objects.count(), 1)

    def test_sale_below_cost_earns_zero_commission(self):
        sale, item = self.make_sale(selling_price="280.00")
        accrue_sale_commissions(sale.pk)
        commission = PartnerCommission.objects.get(sale_item=item)
        self.assertEqual(commission.gross_profit, Decimal("0.00"))
        self.assertEqual(commission.amount_earned, Decimal("0.00"))
