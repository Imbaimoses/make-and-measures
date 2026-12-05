from django.contrib import admin

from .models import CommissionPayout, CommissionSettings, PartnerCommission


@admin.register(CommissionSettings)
class CommissionSettingsAdmin(admin.ModelAdmin):
    list_display = ("rate_percent", "updated_at")


@admin.register(PartnerCommission)
class PartnerCommissionAdmin(admin.ModelAdmin):
    list_display = ("partner", "sale_item", "gross_profit", "rate_percent", "amount_earned", "earned_at")
    list_filter = ("earned_at",)
    search_fields = ("partner__username", "sale_item__product_name", "sale_item__sale__id")
    readonly_fields = ("sale_item", "partner", "rate_percent", "cost_price", "selling_price", "quantity", "gross_profit", "amount_earned", "earned_at")


@admin.register(CommissionPayout)
class CommissionPayoutAdmin(admin.ModelAdmin):
    list_display = ("partner", "amount", "paid_at", "payment_reference")
    list_filter = ("paid_at",)
    search_fields = ("partner__username", "payment_reference")
