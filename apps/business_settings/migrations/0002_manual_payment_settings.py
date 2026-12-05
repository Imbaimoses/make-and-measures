from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("business_settings", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="businesssetting",
            name="pochi_phone_number",
            field=models.CharField(default="0746753018", max_length=20),
        ),
        migrations.AddField(
            model_name="businesssetting",
            name="buy_goods_till_number",
            field=models.CharField(default="5273981", max_length=30),
        ),
        migrations.AddField(
            model_name="businesssetting",
            name="payment_qr_sticker",
            field=models.FileField(blank=True, null=True, upload_to="payment-stickers/"),
        ),
    ]
