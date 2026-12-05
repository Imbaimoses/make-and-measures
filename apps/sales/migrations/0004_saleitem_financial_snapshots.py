from decimal import Decimal
from django.db import migrations, models


def populate_cost_snapshots(apps, schema_editor):
    SaleItem = apps.get_model("sales", "SaleItem")
    for item in SaleItem.objects.select_related("variant__product").iterator():
        cost = Decimal("0.00")
        if item.variant_id and item.variant and item.variant.product_id:
            cost = item.variant.product.cost_price
        SaleItem.objects.filter(pk=item.pk).update(cost_price_snapshot=cost)


class Migration(migrations.Migration):
    dependencies = [
        ("sales", "0003_remove_sale_sale_payment_reference_matches_method_and_more"),
        ("catalog", "0001_initial"),
    ]
    operations = [
        migrations.AddField(
            model_name="saleitem",
            name="cost_price_snapshot",
            field=models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12),
        ),
        migrations.AddField(
            model_name="saleitem",
            name="commission_rate_snapshot",
            field=models.DecimalField(decimal_places=2, default=Decimal("20.00"), max_digits=5),
        ),
        migrations.RunPython(populate_cost_snapshots, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="saleitem",
            constraint=models.CheckConstraint(condition=models.Q(("cost_price_snapshot__gte", 0)), name="sale_item_cost_snapshot_nonnegative"),
        ),
        migrations.AddConstraint(
            model_name="saleitem",
            constraint=models.CheckConstraint(condition=models.Q(("commission_rate_snapshot__gte", 0), ("commission_rate_snapshot__lte", 100)), name="sale_item_commission_rate_valid"),
        ),
    ]
