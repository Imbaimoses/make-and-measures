from django.contrib import admin

from apps.accounts.admin import make_measures_admin_site
from .models import Expense


@admin.register(Expense, site=make_measures_admin_site)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("expense_date", "category", "description", "amount", "vendor_or_recipient", "recorded_by")
    list_filter = ("category", "expense_date")
    search_fields = ("description", "vendor_or_recipient", "reference")
    date_hierarchy = "expense_date"
    readonly_fields = ("recorded_by", "created_at")

    def save_model(self, request, obj, form, change):
        if not change and not obj.recorded_by_id:
            obj.recorded_by = request.user
        super().save_model(request, obj, form, change)
