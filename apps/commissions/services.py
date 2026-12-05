from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction

from apps.sales.models import Sale
from .models import CommissionSettings, PartnerCommission


CENT = Decimal("0.01")


@transaction.atomic
def accrue_sale_commissions(sale_id):
    """Create each earned commission once, and only for a completed sale."""
    sale = Sale.objects.select_for_update().select_related("seller").get(pk=sale_id)
    if sale.status != Sale.Status.COMPLETE:
        return 0

    rate = CommissionSettings.current_rate()
    created = 0
    for item in sale.items.select_for_update().all():
        cost = item.cost_price_snapshot
        selling = item.unit_price
        gross_profit = max(Decimal("0.00"), (selling - cost) * item.quantity)
        amount = (gross_profit * rate / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        _, was_created = PartnerCommission.objects.get_or_create(
            sale_item=item,
            defaults={
                "partner": sale.seller,
                "rate_percent": item.commission_rate_snapshot,
                "cost_price": cost,
                "selling_price": selling,
                "quantity": item.quantity,
                "gross_profit": gross_profit,
                "amount_earned": amount,
            },
        )
        if was_created:
            created += 1
    return created
