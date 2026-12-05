from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.business_settings.models import BusinessSetting
from apps.catalog.models import ProductVariant
from apps.commissions.models import CommissionSettings
from apps.commissions.services import accrue_sale_commissions
from apps.core.decorators import role_required
from apps.payments.daraja import (
    DarajaError,
    DarajaUncertainError,
    initiate_stk_push,
    query_stk_push_status,
    is_configured as mpesa_is_configured,
)
from apps.payments.models import MpesaPayment
from apps.payments.services import (
    mark_payment_failed,
    mark_payment_unknown,
    process_stk_query_result,
    save_request_ids,
)

from .forms import SaleCheckoutForm
from .models import Sale, SaleItem

CART_SESSION_KEY = "sales_cart"


def _read_cart(request):
    raw_cart = request.session.get(CART_SESSION_KEY, {})
    if not isinstance(raw_cart, dict):
        return {}

    cart = {}
    for raw_id, raw_quantity in raw_cart.items():
        try:
            variant_id = int(raw_id)
            quantity = int(raw_quantity)
        except (TypeError, ValueError):
            continue
        if variant_id > 0 and quantity > 0:
            cart[variant_id] = quantity
    return cart


def _cart_lines(request):
    cart = _read_cart(request)
    if not cart:
        return [], Decimal("0.00")

    variants = ProductVariant.objects.select_related("product").filter(
        pk__in=cart.keys()
    )
    by_id = {variant.pk: variant for variant in variants}
    lines = []
    total = Decimal("0.00")

    for variant_id, quantity in cart.items():
        variant = by_id.get(variant_id)
        if variant is None:
            continue
        product = variant.product
        unit_price = product.selling_price
        available = (
            variant.is_active
            and product.is_active
            and not product.is_archived
            and variant.stock_quantity >= quantity
        )
        line_total = unit_price * quantity
        total += line_total
        lines.append({
            "variant": variant,
            "quantity": quantity,
            "unit_price": unit_price,
            "line_total": line_total,
            "available": available,
        })

    return lines, total


def _render_my_sales(request, checkout_form=None):
    mpesa_configured = mpesa_is_configured()
    cart_lines, cart_total = _cart_lines(request)
    business_settings = BusinessSetting.load()
    sticker_name = business_settings.payment_qr_sticker.name.lower() if business_settings.payment_qr_sticker else ""
    recent_sales = (
        Sale.objects.filter(seller=request.user)
        .select_related("mpesa_payment")
        .prefetch_related("items")
        .order_by("-created_at", "-id")[:20]
    )
    return render(request, "sales/my_sales.html", {
        "cart_lines": cart_lines,
        "cart_total": cart_total,
        "checkout_form": checkout_form or SaleCheckoutForm(mpesa_enabled=mpesa_configured),
        "recent_sales": recent_sales,
        "cart_has_unavailable_items": any(not line["available"] for line in cart_lines),
        "mpesa_configured": mpesa_configured,
        "business_settings": business_settings,
        "payment_sticker_is_pdf": sticker_name.endswith(".pdf"),
    })


@login_required
@role_required("AGENT")
def my_sales(request):
    return _render_my_sales(request)


@login_required
@role_required("AGENT")
@require_POST
def add_to_cart(request):
    try:
        variant_id = int(request.POST.get("variant_id", ""))
        quantity = int(request.POST.get("quantity", "1"))
    except (TypeError, ValueError):
        messages.error(request, "Choose a shoe size and enter a valid quantity.")
        return redirect("partner_catalogue")

    if quantity < 1:
        messages.error(request, "Quantity must be at least one pair.")
        return redirect("partner_catalogue")

    variant = get_object_or_404(
        ProductVariant.objects.select_related("product"),
        pk=variant_id,
        is_active=True,
        product__is_active=True,
        product__is_archived=False,
    )
    cart = _read_cart(request)
    new_quantity = cart.get(variant.pk, 0) + quantity
    if new_quantity > variant.stock_quantity:
        messages.error(
            request,
            f"Only {variant.stock_quantity} pair(s) of this size and colour are available.",
        )
        return redirect("partner_catalogue")

    cart[variant.pk] = new_quantity
    request.session[CART_SESSION_KEY] = {str(key): value for key, value in cart.items()}
    request.session.modified = True
    messages.success(request, f"{variant.product.name} was added to your sale cart.")
    return redirect("my_sales")


@login_required
@role_required("AGENT")
@require_POST
def update_cart_quantity(request, variant_id):
    cart = _read_cart(request)
    if variant_id not in cart:
        messages.error(request, "That item is no longer in your cart.")
        return redirect("my_sales")

    try:
        quantity = int(request.POST.get("quantity", ""))
    except (TypeError, ValueError):
        messages.error(request, "Enter a valid quantity.")
        return redirect("my_sales")

    if quantity < 1:
        messages.error(request, "Quantity must be at least one pair.")
        return redirect("my_sales")

    variant = get_object_or_404(
        ProductVariant.objects.select_related("product"),
        pk=variant_id,
    )
    product = variant.product
    if not (variant.is_active and product.is_active and not product.is_archived):
        messages.error(request, "This shoe size is no longer available. Remove it from your cart.")
        return redirect("my_sales")
    if quantity > variant.stock_quantity:
        messages.error(request, f"Only {variant.stock_quantity} pair(s) are currently available in this size.")
        return redirect("my_sales")

    cart[variant_id] = quantity
    request.session[CART_SESSION_KEY] = {str(key): value for key, value in cart.items()}
    request.session.modified = True
    messages.success(request, "Cart quantity updated.")
    return redirect("my_sales")


@login_required
@role_required("AGENT")
@require_POST
def remove_from_cart(request, variant_id):
    cart = _read_cart(request)
    cart.pop(variant_id, None)
    request.session[CART_SESSION_KEY] = {str(key): value for key, value in cart.items()}
    request.session.modified = True
    messages.success(request, "Item removed from the sale cart.")
    return redirect("my_sales")


@login_required
@role_required("AGENT")
@require_POST
def complete_sale(request):
    mpesa_configured = mpesa_is_configured()
    form = SaleCheckoutForm(request.POST, mpesa_enabled=mpesa_configured)
    if not form.is_valid():
        return _render_my_sales(request, form)

    cart = _read_cart(request)
    if not cart:
        messages.error(request, "Add at least one available shoe before recording a sale.")
        return redirect("my_sales")

    payment_method = form.cleaned_data["payment_method"]
    is_mpesa = payment_method == Sale.PaymentMethod.MPESA

    try:
        with transaction.atomic():
            locked_variants = list(
                ProductVariant.objects.select_for_update()
                .select_related("product")
                .filter(pk__in=cart.keys())
                .order_by("pk")
            )
            by_id = {variant.pk: variant for variant in locked_variants}
            if len(by_id) != len(cart):
                raise ValidationError("A shoe in your cart is no longer available. Remove it and try again.")

            sale_lines = []
            total = Decimal("0.00")
            commission_rate = CommissionSettings.current_rate()
            for variant_id, quantity in cart.items():
                variant = by_id[variant_id]
                product = variant.product
                if not (
                    variant.is_active
                    and product.is_active
                    and not product.is_archived
                ):
                    raise ValidationError("A shoe in your cart is no longer active. Remove it and try again.")
                if quantity > variant.stock_quantity:
                    raise ValidationError(
                        f"Only {variant.stock_quantity} pair(s) of size {variant.size}, {variant.colour} are now available."
                    )

                unit_price = product.selling_price
                total += unit_price * quantity
                sale_lines.append((variant, product, quantity, unit_price))

            if is_mpesa and (total <= 0 or total != total.to_integral_value()):
                raise ValidationError(
                    "M-Pesa requires a positive whole-number amount in Kenya shillings. Adjust the product prices or use cash."
                )

            sale = Sale.objects.create(
                seller=request.user,
                payment_method=payment_method,
                mpesa_reference=form.cleaned_data.get("manual_reference", ""),
                status=Sale.Status.PENDING if is_mpesa else Sale.Status.COMPLETE,
                total_amount=total,
            )

            items = []
            for variant, product, quantity, unit_price in sale_lines:
                updated = ProductVariant.objects.filter(
                    pk=variant.pk,
                    stock_quantity__gte=quantity,
                ).update(stock_quantity=F("stock_quantity") - quantity)
                if updated != 1:
                    raise ValidationError("Stock changed while recording the sale. Please review your cart and try again.")

                items.append(SaleItem(
                    sale=sale,
                    variant=variant,
                    product_name=product.name,
                    product_sku=product.sku,
                    size=variant.size,
                    colour=variant.colour,
                    quantity=quantity,
                    unit_price=unit_price,
                    cost_price_snapshot=product.cost_price,
                    commission_rate_snapshot=commission_rate,
                ))

            SaleItem.objects.bulk_create(items)
            if not is_mpesa:
                accrue_sale_commissions(sale.pk)

            mpesa_payment = None
            if is_mpesa:
                mpesa_payment = MpesaPayment.objects.create(
                    sale=sale,
                    phone_number=form.cleaned_data["customer_phone"],
                )

    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
        return _render_my_sales(request, form)
    except IntegrityError:
        reference = form.cleaned_data.get("manual_reference", "")
        if (
            payment_method in {Sale.PaymentMethod.BUYGOODS, Sale.PaymentMethod.POCHI}
            and reference
            and Sale.objects.filter(mpesa_reference__iexact=reference).exists()
        ):
            form.add_error(
                "manual_reference",
                "This M-Pesa transaction code has already been recorded. Check the receipt and enter the correct code.",
            )
            return _render_my_sales(request, form)
        raise

    if not is_mpesa:
        request.session.pop(CART_SESSION_KEY, None)
        messages.success(
            request,
            f"Sale #{sale.pk} recorded with {sale.get_payment_method_display()}. Stock has been updated automatically.",
        )
        return redirect("my_sales")

    try:
        response = initiate_stk_push(mpesa_payment.phone_number, sale.total_amount)
    except DarajaUncertainError as exc:
        mark_payment_unknown(mpesa_payment.pk, str(exc))
        request.session.pop(CART_SESSION_KEY, None)
        messages.warning(request, f"Sale #{sale.pk} is awaiting M-Pesa status. {exc}")
        return redirect("my_sales")
    except DarajaError as exc:
        mark_payment_failed(mpesa_payment.pk, "REQUEST_REJECTED", str(exc))
        messages.error(request, str(exc))
        return _render_my_sales(request, form)

    save_request_ids(
        mpesa_payment.pk,
        response["MerchantRequestID"],
        response["CheckoutRequestID"],
    )
    request.session.pop(CART_SESSION_KEY, None)
    messages.info(
        request,
        f"M-Pesa prompt sent to {mpesa_payment.phone_number}. The sale is pending until Safaricom confirms payment.",
    )
    return redirect("my_sales")


@login_required
@role_required("ADMIN")
def admin_sales(request):
    sales = Sale.objects.select_related("seller", "mpesa_payment").prefetch_related("items")
    paginator = Paginator(sales, 25)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "sales/admin_sales.html", {"page_obj": page_obj})


@login_required
@require_POST
def check_mpesa_status(request, payment_id):
    """Allow an administrator or the owning partner to reconcile an STK payment."""
    payment = get_object_or_404(
        MpesaPayment.objects.select_related("sale", "sale__seller"),
        pk=payment_id,
    )
    role = getattr(request.user, "role", "")
    is_admin = role == "ADMIN" or request.user.is_superuser
    is_owner = payment.sale.seller_id == request.user.pk and role == "AGENT"
    if not (is_admin or is_owner):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    destination = "admin_sales" if is_admin else "my_sales"
    if payment.status not in {MpesaPayment.Status.PENDING, MpesaPayment.Status.UNKNOWN, MpesaPayment.Status.REVIEW}:
        messages.info(request, "This M-Pesa payment already has a final status.")
        return redirect(destination)
    if not payment.checkout_request_id:
        messages.error(request, "Safaricom has not provided a checkout ID for this payment yet.")
        return redirect(destination)

    try:
        result = query_stk_push_status(payment.checkout_request_id)
        outcome = process_stk_query_result(payment.pk, result)
    except DarajaError as exc:
        messages.error(request, str(exc))
    else:
        if outcome == "success":
            messages.success(request, "Safaricom confirmed this M-Pesa payment.")
        elif outcome == "failed":
            messages.warning(request, "Safaricom reports that this payment did not complete. Reserved stock was released.")
        elif outcome == "review":
            messages.warning(request, "The payment result needs administrator review. Reserved stock remains held.")
        else:
            messages.info(request, "Safaricom has not returned a final payment result yet. Stock remains reserved.")
    return redirect(destination)
