from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("sales", "0004_saleitem_financial_snapshots"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sale",
            name="payment_method",
            field=models.CharField(
                choices=[
                    ("CASH", "Cash"),
                    ("BUYGOODS", "M-Pesa Buy Goods / Lipa na Bonga"),
                    ("POCHI", "Pochi La Biashara"),
                    ("MPESA", "M-Pesa STK Push"),
                ],
                max_length=10,
            ),
        ),
    ]
