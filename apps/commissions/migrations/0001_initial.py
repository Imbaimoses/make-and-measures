import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("sales", "0003_remove_sale_sale_payment_reference_matches_method_and_more"),
    ]
    operations = [
        migrations.CreateModel(
            name="CommissionSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("rate_percent", models.DecimalField(decimal_places=2, default=Decimal("20.00"), max_digits=5, validators=[django.core.validators.MinValueValidator(Decimal("0.00")), django.core.validators.MaxValueValidator(Decimal("100.00"))])),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"verbose_name": "Commission settings", "verbose_name_plural": "Commission settings"},
        ),
        migrations.CreateModel(
            name="PartnerCommission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("rate_percent", models.DecimalField(decimal_places=2, max_digits=5)),
                ("cost_price", models.DecimalField(decimal_places=2, max_digits=12)),
                ("selling_price", models.DecimalField(decimal_places=2, max_digits=12)),
                ("quantity", models.PositiveIntegerField()),
                ("gross_profit", models.DecimalField(decimal_places=2, max_digits=12)),
                ("amount_earned", models.DecimalField(decimal_places=2, max_digits=12)),
                ("earned_at", models.DateTimeField(auto_now_add=True)),
                ("partner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="earned_commissions", to=settings.AUTH_USER_MODEL)),
                ("sale_item", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="partner_commission", to="sales.saleitem")),
            ],
            options={"ordering": ["-earned_at", "-id"]},
        ),
        migrations.AddConstraint(model_name="partnercommission", constraint=models.CheckConstraint(condition=models.Q(("amount_earned__gte", 0)), name="commission_amount_nonnegative")),
        migrations.AddConstraint(model_name="partnercommission", constraint=models.CheckConstraint(condition=models.Q(("gross_profit__gte", 0)), name="commission_profit_nonnegative")),
        migrations.CreateModel(
            name="CommissionPayout",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12, validators=[django.core.validators.MinValueValidator(Decimal("0.01"))])),
                ("paid_at", models.DateTimeField(auto_now_add=True)),
                ("payment_reference", models.CharField(blank=True, max_length=100)),
                ("notes", models.CharField(blank=True, max_length=255)),
                ("partner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="commission_payouts", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-paid_at", "-id"]},
        ),
        migrations.AddConstraint(model_name="commissionpayout", constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="commission_payout_positive")),
    ]
