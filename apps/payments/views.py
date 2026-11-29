import hmac
import json

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .services import process_stk_callback


@csrf_exempt
@require_POST
def mpesa_callback(request, token):
    """Receive the Daraja result; authenticate it with the unguessable URL token."""
    expected_token = getattr(settings, "MPESA_CALLBACK_TOKEN", "")
    if not expected_token or not hmac.compare_digest(token, expected_token):
        return HttpResponse(status=404)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"ResultCode": 1, "ResultDesc": "Invalid callback body."}, status=400)

    if not isinstance(payload, dict):
        return JsonResponse({"ResultCode": 1, "ResultDesc": "Invalid callback body."}, status=400)
    callback = payload.get("Body", {}).get("stkCallback", {})
    checkout_request_id = callback.get("CheckoutRequestID") if isinstance(callback, dict) else None
    if not checkout_request_id:
        return JsonResponse({"ResultCode": 1, "ResultDesc": "Missing checkout request ID."}, status=400)

    result = process_stk_callback(payload, str(checkout_request_id))
    if result == "unknown":
        # Acknowledge unknown/late IDs so a provider retry cannot create a duplicate sale.
        return JsonResponse({"ResultCode": 0, "ResultDesc": "Callback received."})
    return JsonResponse({"ResultCode": 0, "ResultDesc": "Callback received."})
