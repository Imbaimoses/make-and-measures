from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.sales.models import Sale

from .models import MpesaPayment


def mark_payment_failed(payment_id, result_code, description, payload=None):
    """Fail a request and release its reserved stock exactly once."""
    with transaction.atomic():
        payment = MpesaPayment.objects.select_for_update().get(pk=payment_id)
        sale = Sale.objects.select_for_update().get(pk=payment.sale_id)
        if payment.status in {MpesaPayment.Status.FAILED, MpesaPayment.Status.SUCCESS}:
            return payment
        if payment.status == MpesaPayment.Status.REVIEW:
            return payment

        for item in sale.items.select_related("variant").all():
            if item.variant_id:
                ProductVariant.objects.filter(pk=item.variant_id).update(
                    stock_quantity=F("stock_quantity") + item.quantity
                )

        payment.status = MpesaPayment.Status.FAILED
        payment.result_code = str(result_code or "")[:30]
        payment.result_description = str(description or "")[:1000]
        payment.callback_payload = payload
        payment.save(update_fields=[
            "status", "result_code", "result_description", "callback_payload", "updated_at",
        ])
        sale.status = Sale.Status.FAILED
        sale.save(update_fields=["status"])
        return payment


def mark_payment_unknown(payment_id, description):
    with transaction.atomic():
        payment = MpesaPayment.objects.select_for_update().get(pk=payment_id)
        sale = Sale.objects.select_for_update().get(pk=payment.sale_id)
        if payment.status == MpesaPayment.Status.PENDING:
            payment.status = MpesaPayment.Status.UNKNOWN
            payment.result_description = str(description or "")[:1000]
            payment.save(update_fields=["status", "result_description", "updated_at"])
            sale.status = Sale.Status.REVIEW
            sale.save(update_fields=["status"])
        return payment


def save_request_ids(payment_id, merchant_request_id, checkout_request_id):
    MpesaPayment.objects.filter(pk=payment_id).update(
        merchant_request_id=str(merchant_request_id)[:100],
        checkout_request_id=str(checkout_request_id)[:100],
    )


def process_stk_callback(payload, checkout_request_id):
    """Apply a Daraja callback idempotently and release stock on failures."""
    with transaction.atomic():
        try:
            payment = MpesaPayment.objects.select_for_update().get(
                checkout_request_id=checkout_request_id
            )
        except MpesaPayment.DoesNotExist:
            return "unknown"

        sale = Sale.objects.select_for_update().get(pk=payment.sale_id)
        body = payload.get("Body", {})
        callback = body.get("stkCallback", {}) if isinstance(body, dict) else {}
        if not isinstance(callback, dict):
            return "unknown"
        result_code = str(callback.get("ResultCode", ""))
        result_description = str(callback.get("ResultDesc", ""))[:1000]

        if payment.status == MpesaPayment.Status.SUCCESS and result_code != "0":
            payment.status = MpesaPayment.Status.REVIEW
            payment.result_code = result_code
            payment.result_description = "A callback contradicted an earlier successful status check; administrator review is required."
            payment.callback_payload = payload
            payment.save(update_fields=["status", "result_code", "result_description", "callback_payload", "updated_at"])
            sale.status = Sale.Status.REVIEW
            sale.save(update_fields=["status"])
            return "review"
        if payment.status == MpesaPayment.Status.FAILED and result_code != "0":
            return "duplicate"

        if result_code != "0":
            mark_payment_failed(
                payment.pk,
                result_code,
                result_description or "M-Pesa payment was not completed.",
                payload,
            )
            return "failed"

        metadata_items = callback.get("CallbackMetadata", {}).get("Item", [])
        metadata = {
            item.get("Name"): item.get("Value")
            for item in metadata_items
            if isinstance(item, dict) and item.get("Name")
        }
        receipt = str(metadata.get("MpesaReceiptNumber", "")).strip().upper()
        callback_phone = "".join(character for character in str(metadata.get("PhoneNumber", "")) if character.isdigit())
        try:
            paid_amount = Decimal(str(metadata.get("Amount", "")))
        except (InvalidOperation, TypeError, ValueError):
            paid_amount = None

        if payment.status in {MpesaPayment.Status.FAILED, MpesaPayment.Status.REVIEW}:
            payment.status = MpesaPayment.Status.REVIEW
            payment.result_code = result_code
            payment.result_description = "A late or repeated successful payment callback needs administrator review."
            payment.callback_payload = payload
            payment.save(update_fields=["status", "result_code", "result_description", "callback_payload", "updated_at"])
            sale.status = Sale.Status.REVIEW
            sale.save(update_fields=["status"])
            return "review"

        details_match = (
            receipt
            and paid_amount == sale.total_amount
            and callback_phone == payment.phone_number
        )
        receipt_used = Sale.objects.filter(mpesa_reference=receipt).exclude(pk=sale.pk).exists() if receipt else False
        if payment.status == MpesaPayment.Status.SUCCESS:
            if not details_match or receipt_used:
                payment.status = MpesaPayment.Status.REVIEW
                payment.result_code = result_code
                payment.result_description = "Payment callback details did not match the earlier status check; administrator review is required."
                payment.callback_payload = payload
                payment.save(update_fields=["status", "result_code", "result_description", "callback_payload", "updated_at"])
                sale.status = Sale.Status.REVIEW
                sale.save(update_fields=["status"])
                return "review"

            if not sale.mpesa_reference:
                sale.mpesa_reference = receipt
                sale.save(update_fields=["mpesa_reference"])
            payment.callback_payload = payload
            payment.result_code = result_code
            payment.result_description = result_description
            payment.save(update_fields=["callback_payload", "result_code", "result_description", "updated_at"])
            return "duplicate"

        if not details_match or receipt_used:
            payment.status = MpesaPayment.Status.REVIEW
            payment.result_code = result_code
            payment.result_description = "Payment callback details did not match the sale; administrator review is required."
            payment.callback_payload = payload
            payment.save(update_fields=["status", "result_code", "result_description", "callback_payload", "updated_at"])
            sale.status = Sale.Status.REVIEW
            sale.save(update_fields=["status"])
            return "review"

        payment.status = MpesaPayment.Status.SUCCESS
        payment.result_code = result_code
        payment.result_description = result_description
        payment.callback_payload = payload
        payment.confirmed_at = timezone.now()
        payment.save(update_fields=[
            "status", "result_code", "result_description", "callback_payload", "confirmed_at", "updated_at",
        ])
        sale.status = Sale.Status.COMPLETE
        sale.mpesa_reference = receipt
        sale.save(update_fields=["status", "mpesa_reference"])
        from apps.commissions.services import accrue_sale_commissions
        accrue_sale_commissions(sale.pk)
        return "success"


def process_stk_query_result(payment_id, result):
    """Update one pending sale from a successful Daraja STK query response."""
    with transaction.atomic():
        payment = MpesaPayment.objects.select_for_update().get(pk=payment_id)
        sale = Sale.objects.select_for_update().get(pk=payment.sale_id)
        payment.last_checked_at = timezone.now()
        payment.query_payload = result
        if str(result.get("ResponseCode", "")) != "0":
            payment.result_description = str(
                result.get("ResponseDescription") or "Safaricom could not complete the status check."
            )[:1000]
            payment.save(update_fields=["last_checked_at", "query_payload", "result_description", "updated_at"])
            return "pending"

        response_checkout_id = str(result.get("CheckoutRequestID", ""))
        if response_checkout_id and response_checkout_id != payment.checkout_request_id:
            payment.result_description = "Safaricom returned a different checkout ID; payment status was not changed."
            payment.save(update_fields=["last_checked_at", "query_payload", "result_description", "updated_at"])
            return "pending"

        result_code = str(result.get("ResultCode", ""))
        if not result_code:
            payment.result_description = "Safaricom accepted the status check but has not returned a final result yet."
            payment.save(update_fields=["last_checked_at", "query_payload", "result_description", "updated_at"])
            return "pending"

        description = str(result.get("ResultDesc", ""))[:1000]
        if payment.status == MpesaPayment.Status.REVIEW:
            payment.result_code = result_code
            payment.result_description = "Status query returned a result, but this payment needs administrator review."
            payment.save(update_fields=["result_code", "result_description", "last_checked_at", "query_payload", "updated_at"])
            return "review"

        if payment.status == MpesaPayment.Status.SUCCESS:
            if result_code != "0":
                payment.status = MpesaPayment.Status.REVIEW
                payment.result_code = result_code
                payment.result_description = "Status query conflicts with a previously confirmed payment; administrator review is required."
                payment.save(update_fields=["status", "result_code", "result_description", "last_checked_at", "query_payload", "updated_at"])
                sale.status = Sale.Status.REVIEW
                sale.save(update_fields=["status"])
                return "review"
            payment.save(update_fields=["last_checked_at", "query_payload", "updated_at"])
            return "success"

        if payment.status == MpesaPayment.Status.FAILED:
            if result_code == "0":
                payment.status = MpesaPayment.Status.REVIEW
                payment.result_code = result_code
                payment.result_description = "Status query conflicts with a previously failed payment; administrator review is required."
                payment.save(update_fields=["status", "result_code", "result_description", "last_checked_at", "query_payload", "updated_at"])
                sale.status = Sale.Status.REVIEW
                sale.save(update_fields=["status"])
                return "review"
            payment.save(update_fields=["last_checked_at", "query_payload", "updated_at"])
            return "failed"

        if result_code == "0":
            payment.status = MpesaPayment.Status.SUCCESS
            payment.result_code = result_code
            payment.result_description = description or "Safaricom confirmed payment by status query."
            payment.confirmed_at = timezone.now()
            payment.save(update_fields=[
                "status", "result_code", "result_description", "confirmed_at", "last_checked_at", "query_payload", "updated_at",
            ])
            sale.status = Sale.Status.COMPLETE
            sale.save(update_fields=["status"])
            from apps.commissions.services import accrue_sale_commissions
            accrue_sale_commissions(sale.pk)
            return "success"

        for item in sale.items.select_related("variant").all():
            if item.variant_id:
                ProductVariant.objects.filter(pk=item.variant_id).update(
                    stock_quantity=F("stock_quantity") + item.quantity
                )
        payment.status = MpesaPayment.Status.FAILED
        payment.result_code = result_code[:30]
        payment.result_description = description or "Safaricom reports that this M-Pesa payment did not complete."
        payment.save(update_fields=["status", "result_code", "result_description", "last_checked_at", "query_payload", "updated_at"])
        sale.status = Sale.Status.FAILED
        sale.save(update_fields=["status"])
        return "failed"
