from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Sale(models.Model):
    class PaymentMethod(models.TextChoices):
        CASH = "CASH", "Cash"
        MPESA = "MPESA", "M-Pesa"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Awaiting payment"
        COMPLETE = "COMPLETE", "Paid"
        FAILED = "FAILED", "Payment failed"
        REVIEW = "REVIEW", "Needs review"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sales",
    )
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    mpesa_reference = models.CharField(max_length=40, blank=True)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.COMPLETE,
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(total_amount__gte=0),
                name="sale_total_nonnegative",
            ),
            models.UniqueConstraint(
                fields=["mpesa_reference"],
                condition=~Q(mpesa_reference=""),
                name="sale_mpesa_reference_unique",
            ),
        ]

    def __str__(self):
        return f"Sale #{self.pk} by {self.seller}"


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.SET_NULL,
        related_name="sale_items",
        blank=True,
        null=True,
    )
    product_name = models.CharField(max_length=180)
    product_sku = models.CharField(max_length=50)
    size = models.CharField(max_length=20)
    colour = models.CharField(max_length=50)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    # Immutable financial values captured when the sale is recorded.
    cost_price_snapshot = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    commission_rate_snapshot = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("20.00")
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="sale_item_quantity_positive",
            ),
            models.CheckConstraint(
                condition=Q(unit_price__gte=0),
                name="sale_item_unit_price_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(cost_price_snapshot__gte=0),
                name="sale_item_cost_snapshot_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(commission_rate_snapshot__gte=0) & Q(commission_rate_snapshot__lte=100),
                name="sale_item_commission_rate_valid",
            ),
        ]

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    @property
    def gross_profit(self):
        return (self.unit_price - self.cost_price_snapshot) * self.quantity

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"
