from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q, Sum


class CommissionSettings(models.Model):
    """Business-wide default commission percentage for new sale items."""
    rate_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("20.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Commission settings"
        verbose_name_plural = "Commission settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current_rate(cls):
        settings_obj, _ = cls.objects.get_or_create(pk=1)
        return settings_obj.rate_percent


class PartnerCommission(models.Model):
    """One immutable earned commission for each successfully sold sale item."""
    sale_item = models.OneToOneField(
        "sales.SaleItem",
        on_delete=models.PROTECT,
        related_name="partner_commission",
    )
    partner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="earned_commissions",
    )
    rate_percent = models.DecimalField(max_digits=5, decimal_places=2)
    cost_price = models.DecimalField(max_digits=12, decimal_places=2)
    selling_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField()
    gross_profit = models.DecimalField(max_digits=12, decimal_places=2)
    amount_earned = models.DecimalField(max_digits=12, decimal_places=2)
    earned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-earned_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount_earned__gte=0), name="commission_amount_nonnegative"),
            models.CheckConstraint(condition=Q(gross_profit__gte=0), name="commission_profit_nonnegative"),
        ]

    def __str__(self):
        return f"Commission {self.amount_earned} for {self.partner} on sale item {self.sale_item_id}"


class CommissionPayout(models.Model):
    """A recorded payment against a partner's accumulated earned commissions."""
    partner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="commission_payouts",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    paid_at = models.DateTimeField(auto_now_add=True)
    payment_reference = models.CharField(max_length=100, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-paid_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="commission_payout_positive"),
        ]

    def clean(self):
        super().clean()
        if not self.partner_id or not self.amount:
            return
        earned = self.partner.earned_commissions.aggregate(total=Sum("amount_earned"))["total"] or Decimal("0.00")
        paid_query = CommissionPayout.objects.filter(partner_id=self.partner_id)
        if self.pk:
            paid_query = paid_query.exclude(pk=self.pk)
        already_paid = paid_query.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        available = earned - already_paid
        if self.amount > available:
            raise ValidationError({"amount": f"Payment exceeds the outstanding commission balance of KSh {available:.2f}."})

    def __str__(self):
        return f"Payout {self.amount} to {self.partner}"
