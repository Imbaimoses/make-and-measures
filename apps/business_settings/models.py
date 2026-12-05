from django.db import models


class BusinessSetting(models.Model):
    CURRENCY_CHOICES = [
        ("KES", "Kenyan Shilling (KES)"),
        ("USD", "US Dollar (USD)"),
        ("EUR", "Euro (EUR)"),
    ]

    DATE_FORMAT_CHOICES = [
        ("d/m/Y", "DD/MM/YYYY"),
        ("Y-m-d", "YYYY-MM-DD"),
        ("m/d/Y", "MM/DD/YYYY"),
    ]

    business_name = models.CharField(max_length=150, default="Make & Measures")
    contact_phone = models.CharField(max_length=30, blank=True)
    contact_email = models.EmailField(blank=True)
    business_address = models.TextField(blank=True)

    pochi_phone_number = models.CharField(max_length=20, default="0746753018")
    buy_goods_till_number = models.CharField(max_length=30, default="5273981")
    payment_qr_sticker = models.FileField(
        upload_to="payment-stickers/",
        blank=True,
        null=True,
    )

    currency = models.CharField(max_length=3, choices=CURRENCY_CHOICES, default="KES")
    timezone = models.CharField(max_length=64, default="Africa/Nairobi")
    date_format = models.CharField(max_length=10, choices=DATE_FORMAT_CHOICES, default="d/m/Y")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Business setting"
        verbose_name_plural = "Business settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        settings, _ = cls.objects.get_or_create(pk=1)
        return settings

    def __str__(self):
        return self.business_name
