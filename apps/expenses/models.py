from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Expense(models.Model):
    class Category(models.TextChoices):
        RENT = "RENT", "Rent"
        TRANSPORT = "TRANSPORT", "Transport"
        PACKAGING = "PACKAGING", "Packaging"
        MARKETING = "MARKETING", "Marketing"
        UTILITIES = "UTILITIES", "Utilities"
        SUPPLIES = "SUPPLIES", "Business supplies"
        REPAIRS = "REPAIRS", "Repairs and maintenance"
        OTHER = "OTHER", "Other operating expense"

    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    description = models.CharField(max_length=255)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    expense_date = models.DateField()
    vendor_or_recipient = models.CharField(max_length=150, blank=True)
    reference = models.CharField(max_length=100, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_business_expenses",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-expense_date", "-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="business_expense_amount_positive"),
        ]

    def __str__(self):
        return f"{self.get_category_display()} - {self.amount}"
