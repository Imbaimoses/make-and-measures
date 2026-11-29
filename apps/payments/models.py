from django.db import models


class MpesaPayment(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SUCCESS = "SUCCESS", "Successful"
        FAILED = "FAILED", "Failed"
        UNKNOWN = "UNKNOWN", "Status unknown"
        REVIEW = "REVIEW", "Needs review"

    sale = models.OneToOneField(
        "sales.Sale",
        on_delete=models.PROTECT,
        related_name="mpesa_payment",
    )
    phone_number = models.CharField(max_length=12)
    merchant_request_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )
    checkout_request_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    result_code = models.CharField(max_length=30, blank=True)
    result_description = models.TextField(blank=True)
    callback_payload = models.JSONField(null=True, blank=True)
    query_payload = models.JSONField(null=True, blank=True)
    initiated_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-initiated_at", "-id"]

    def __str__(self):
        return f"M-Pesa payment for sale #{self.sale_id}"
