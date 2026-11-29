import base64
import ipaddress
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from django.urls import reverse
from django.utils import timezone


class DarajaError(Exception):
    """A safe-to-display Daraja setup or rejection message."""


class DarajaUncertainError(DarajaError):
    """The STK request may have reached Safaricom, so stock stays reserved."""


def _configuration_errors():
    required = {
        "MPESA_CONSUMER_KEY": getattr(settings, "MPESA_CONSUMER_KEY", ""),
        "MPESA_CONSUMER_SECRET": getattr(settings, "MPESA_CONSUMER_SECRET", ""),
        "MPESA_SHORTCODE": getattr(settings, "MPESA_SHORTCODE", ""),
        "MPESA_PASSKEY": getattr(settings, "MPESA_PASSKEY", ""),
        "MPESA_CALLBACK_TOKEN": getattr(settings, "MPESA_CALLBACK_TOKEN", ""),
        "MPESA_CALLBACK_URL": getattr(settings, "MPESA_CALLBACK_URL", ""),
    }
    missing = [name for name, value in required.items() if not value]
    environment = getattr(settings, "MPESA_ENVIRONMENT", "sandbox")
    if environment not in {"sandbox", "production"}:
        missing.append("MPESA_ENVIRONMENT (must be sandbox or production)")
    transaction_type = getattr(settings, "MPESA_TRANSACTION_TYPE", "")
    if transaction_type not in {"CustomerPayBillOnline", "CustomerBuyGoodsOnline"}:
        missing.append("MPESA_TRANSACTION_TYPE (must match the configured PayBill or Till)")
    if transaction_type == "CustomerBuyGoodsOnline" and not getattr(settings, "MPESA_TILL_NUMBER", ""):
        missing.append("MPESA_TILL_NUMBER")

    callback_url = required["MPESA_CALLBACK_URL"]
    callback_token = required["MPESA_CALLBACK_TOKEN"]
    if callback_url and callback_token:
        parsed = urlparse(callback_url)
        expected_path = reverse("mpesa_callback", kwargs={"token": callback_token})
        if parsed.scheme != "https" or not parsed.hostname:
            missing.append("MPESA_CALLBACK_URL (must be a public HTTPS URL)")
        else:
            try:
                address = ipaddress.ip_address(parsed.hostname)
                if address.is_private or address.is_loopback or address.is_link_local:
                    missing.append("MPESA_CALLBACK_URL (must be publicly reachable over HTTPS)")
            except ValueError:
                if parsed.hostname.lower() in {"localhost"} or "." not in parsed.hostname:
                    missing.append("MPESA_CALLBACK_URL (must be publicly reachable over HTTPS)")
            if parsed.path.rstrip("/") != expected_path.rstrip("/"):
                missing.append("MPESA_CALLBACK_URL (must use the public callback route with the configured token)")
        if len(callback_token) < 32:
            missing.append("MPESA_CALLBACK_TOKEN (use a random token of at least 32 characters)")
    return missing


def is_configured():
    return not _configuration_errors()


def _require_configuration():
    errors = _configuration_errors()
    if errors:
        raise DarajaError(
            "M-Pesa setup is incomplete. Ask an administrator to configure: "
            + ", ".join(errors)
            + "."
        )


def _api_base_url():
    if settings.MPESA_ENVIRONMENT == "production":
        return "https://api.safaricom.co.ke"
    return "https://sandbox.safaricom.co.ke"


def _decode_response(response):
    try:
        return json.loads(response.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DarajaError("Safaricom returned an unreadable response. Please retry or contact an administrator.") from exc


def _get_access_token():
    key = settings.MPESA_CONSUMER_KEY
    secret = settings.MPESA_CONSUMER_SECRET
    credentials = base64.b64encode(f"{key}:{secret}".encode("utf-8")).decode("ascii")
    request = Request(
        _api_base_url() + "/oauth/v1/generate?grant_type=client_credentials",
        headers={"Authorization": f"Basic {credentials}", "Accept": "application/json"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=15) as response:
            payload = _decode_response(response)
    except HTTPError as exc:
        raise DarajaError("Safaricom could not authenticate this app. Check the Daraja app credentials.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise DarajaError("Could not reach Safaricom to authenticate. Check the server's internet connection and retry.") from exc

    token = payload.get("access_token")
    if not token:
        raise DarajaError("Safaricom did not return an access token. Check the Daraja app credentials.")
    return token


def initiate_stk_push(phone_number, amount):
    _require_configuration()
    if amount <= 0 or amount != amount.to_integral_value():
        raise DarajaError("M-Pesa payments must be a positive whole number of Kenya shillings.")

    shortcode = settings.MPESA_SHORTCODE
    timestamp = timezone.localtime().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(
        f"{shortcode}{settings.MPESA_PASSKEY}{timestamp}".encode("utf-8")
    ).decode("ascii")
    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": settings.MPESA_TRANSACTION_TYPE,
        "Amount": int(amount),
        "PartyA": phone_number,
        "PartyB": (
            settings.MPESA_TILL_NUMBER
            if settings.MPESA_TRANSACTION_TYPE == "CustomerBuyGoodsOnline"
            else shortcode
        ),
        "PhoneNumber": phone_number,
        "CallBackURL": settings.MPESA_CALLBACK_URL,
        "AccountReference": settings.MPESA_ACCOUNT_REFERENCE[:12],
        "TransactionDesc": settings.MPESA_TRANSACTION_DESCRIPTION[:13],
    }
    request = Request(
        _api_base_url() + "/mpesa/stkpush/v1/processrequest",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {_get_access_token()}", "Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=20) as response:
            try:
                result = _decode_response(response)
            except DarajaError as exc:
                raise DarajaUncertainError(
                    "Safaricom returned an unreadable STK response. Stock remains reserved while payment is reconciled."
                ) from exc
    except HTTPError as exc:
        if exc.code >= 500:
            raise DarajaUncertainError(
                "Safaricom returned a server error after the payment request. Stock remains reserved while payment is reconciled."
            ) from exc
        raise DarajaError("Safaricom rejected the payment request. Check the shortcode and Daraja settings.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise DarajaUncertainError(
            "The M-Pesa request timed out. Its status is uncertain, so the stock remains reserved; do not start another payment for this sale."
        ) from exc

    if str(result.get("ResponseCode", "")) != "0":
        description = result.get("errorMessage") or result.get("ResponseDescription")
        raise DarajaError(description or "Safaricom did not accept the payment request.")
    if not result.get("CheckoutRequestID") or not result.get("MerchantRequestID"):
        raise DarajaUncertainError(
            "Safaricom accepted the request but did not return its tracking IDs. Stock remains reserved while payment is reconciled."
        )
    return result


def query_stk_push_status(checkout_request_id):
    """Ask Daraja for the current outcome of a previously accepted STK prompt."""
    _require_configuration()
    if not checkout_request_id:
        raise DarajaError("This M-Pesa payment has no checkout request ID to query.")

    shortcode = settings.MPESA_SHORTCODE
    timestamp = timezone.localtime().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(
        f"{shortcode}{settings.MPESA_PASSKEY}{timestamp}".encode("utf-8")
    ).decode("ascii")
    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "CheckoutRequestID": checkout_request_id,
    }
    request = Request(
        _api_base_url() + "/mpesa/stkpushquery/v1/query",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {_get_access_token()}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            try:
                result = _decode_response(response)
            except DarajaError as exc:
                raise DarajaUncertainError("Safaricom returned an unreadable status response. Try again later.") from exc
    except HTTPError as exc:
        raise DarajaError("Safaricom could not check this payment. Try again later.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise DarajaUncertainError("Could not reach Safaricom to check the payment. Its status has not been changed.") from exc

    return result
