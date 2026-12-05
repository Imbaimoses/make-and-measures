from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q, Sum
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.catalog.models import Product, ProductVariant
from apps.sales.models import Sale, SaleItem
from apps.commissions.models import PartnerCommission, CommissionPayout
from apps.expenses.models import Expense
from apps.accounts.forms import (
    AgentCreateForm,
    AgentEditForm,
    AgentPasswordForm,
)
from .decorators import role_required



def _sum_amount(queryset, field):
    return queryset.aggregate(total=Sum(field))["total"] or Decimal("0.00")


def _financial_dashboard_context(user, is_admin):
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    previous_week_start = week_start - timedelta(days=7)
    previous_week_end = week_start - timedelta(days=1)
    month_start = today.replace(day=1)
    previous_month_start = month_start.replace(year=month_start.year - 1, month=12) if month_start.month == 1 else month_start.replace(month=month_start.month - 1)
    previous_month_end = month_start - timedelta(days=1)

    sales = Sale.objects.filter(status=Sale.Status.COMPLETE)
    if not is_admin:
        sales = sales.filter(seller=user)
    items = SaleItem.objects.filter(sale__in=sales)
    commissions = PartnerCommission.objects.all()
    payouts = CommissionPayout.objects.all()
    if not is_admin:
        commissions = commissions.filter(partner=user)
        payouts = payouts.filter(partner=user)

    revenue_today = _sum_amount(sales.filter(created_at__date=today), "total_amount")
    revenue_week = _sum_amount(sales.filter(created_at__date__gte=week_start, created_at__date__lte=today), "total_amount")
    revenue_previous_week = _sum_amount(sales.filter(created_at__date__gte=previous_week_start, created_at__date__lte=previous_week_end), "total_amount")
    revenue_month = _sum_amount(sales.filter(created_at__date__gte=month_start, created_at__date__lte=today), "total_amount")
    revenue_previous_month = _sum_amount(sales.filter(created_at__date__gte=previous_month_start, created_at__date__lte=previous_month_end), "total_amount")

    # Multiply unit cost by quantity in Python so the values remain portable across database engines.
    def item_cost(queryset):
        return sum((row.cost_price_snapshot * row.quantity for row in queryset), Decimal("0.00"))
    cost_today = item_cost(items.filter(sale__created_at__date=today))
    cost_week = item_cost(items.filter(sale__created_at__date__gte=week_start, sale__created_at__date__lte=today))
    cost_month = item_cost(items.filter(sale__created_at__date__gte=month_start, sale__created_at__date__lte=today))
    gross_today, gross_week, gross_month = revenue_today - cost_today, revenue_week - cost_week, revenue_month - cost_month

    commission_today = _sum_amount(commissions.filter(earned_at__date=today), "amount_earned")
    commission_week = _sum_amount(commissions.filter(earned_at__date__gte=week_start, earned_at__date__lte=today), "amount_earned")
    commission_month = _sum_amount(commissions.filter(earned_at__date__gte=month_start, earned_at__date__lte=today), "amount_earned")
    commission_total = _sum_amount(commissions, "amount_earned")
    commission_paid = _sum_amount(payouts, "amount")
    commission_outstanding = max(Decimal("0.00"), commission_total - commission_paid)

    expenses = Expense.objects.all() if is_admin else Expense.objects.none()
    expense_today = _sum_amount(expenses.filter(expense_date=today), "amount")
    expense_week = _sum_amount(expenses.filter(expense_date__gte=week_start, expense_date__lte=today), "amount")
    expense_month = _sum_amount(expenses.filter(expense_date__gte=month_start, expense_date__lte=today), "amount")

    trend = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        day_sales = sales.filter(created_at__date=day)
        day_revenue = _sum_amount(day_sales, "total_amount")
        day_cost = item_cost(items.filter(sale__created_at__date=day))
        day_gross = day_revenue - day_cost
        day_partner = _sum_amount(commissions.filter(earned_at__date=day), "amount_earned")
        day_expense = _sum_amount(expenses.filter(expense_date=day), "amount")
        trend.append({
            "date": day,
            "amount": day_revenue,
            "gross_profit": day_gross,
            "partner_profit": day_partner,
            "expenses": day_expense,
            "net_profit": day_gross - day_partner - day_expense,
        })
    peak = max(trend, key=lambda point: point["amount"], default={"date": today, "amount": Decimal("0.00")})
    max_trend = max((point["amount"] for point in trend), default=Decimal("0.00")) or Decimal("1.00")
    for point in trend:
        for key in ("amount", "gross_profit", "partner_profit", "expenses", "net_profit"):
            point[f"{key}_width"] = min(100, int(abs(point[key]) * 100 / max_trend))

    def pairs(queryset):
        return sum(queryset.values_list("quantity", flat=True))

    def growth_percent(current, previous):
        if not previous:
            return None
        return ((current - previous) * Decimal("100") / previous).quantize(Decimal("0.1"))

    # Product and size insights are derived only from completed sale items.
    product_totals = {}
    size_totals = {}
    for item in items.select_related("variant__product"):
        product_label = item.product_name
        entry = product_totals.setdefault(product_label, {"name": product_label, "units": 0, "revenue": Decimal("0.00")})
        entry["units"] += item.quantity
        entry["revenue"] += item.unit_price * item.quantity
        size_totals[item.size] = size_totals.get(item.size, 0) + item.quantity
    best_selling_products = sorted(product_totals.values(), key=lambda row: (-row["units"], -row["revenue"]))[:5]
    top_sizes = sorted(size_totals.items(), key=lambda row: (-row[1], row[0]))[:5]

    recent_cutoff = today - timedelta(days=30)
    recent_product_names = set(
        items.filter(sale__created_at__date__gte=recent_cutoff)
        .values_list("product_name", flat=True)
        .distinct()
    )
    all_sold_product_names = set(items.values_list("product_name", flat=True).distinct())
    stock_attention_products = []
    for product in Product.objects.filter(is_active=True, is_archived=False):
        age_days = max(0, (today - timezone.localtime(product.created_at).date()).days)
        if product.name not in all_sold_product_names:
            if age_days > 7:
                stock_attention_products.append({
                    "name": product.name, "severity": "danger",
                    "message": f"Never sold · listed {age_days} days ago",
                })
            elif age_days >= 4:
                stock_attention_products.append({
                    "name": product.name, "severity": "warning",
                    "message": f"Not sold yet · listed {age_days} days ago",
                })
        elif product.name not in recent_product_names:
            stock_attention_products.append({
                "name": product.name, "severity": "warning",
                "message": "No completed sale in 30 days",
            })
    stock_attention_products.sort(
        key=lambda row: (0 if row["severity"] == "danger" else 1, row["name"].casefold())
    )
    stock_attention_products = stock_attention_products[:8]
    low_stock_variants = list(
        ProductVariant.objects.filter(
            is_active=True,
            product__is_active=True,
            product__is_archived=False,
            stock_quantity__lte=2,
        ).select_related("product").order_by("stock_quantity")[:8]
    )

    def expense_status(expense, gross):
        if expense <= 0:
            return "good"
        if gross <= 0 or expense >= gross * Decimal("0.50"):
            return "danger"
        if expense >= gross * Decimal("0.25"):
            return "warning"
        return "good"

    expense_statuses = {
        "today": expense_status(expense_today, gross_today),
        "week": expense_status(expense_week, gross_week),
        "month": expense_status(expense_month, gross_month),
    }

    context = {
        "week_growth_percent": growth_percent(revenue_week, revenue_previous_week),
        "month_growth_percent": growth_percent(revenue_month, revenue_previous_month),
        "revenue_today": revenue_today, "revenue_week": revenue_week,
        "revenue_previous_week": revenue_previous_week, "revenue_month": revenue_month,
        "revenue_previous_month": revenue_previous_month,
        "gross_profit_today": gross_today, "gross_profit_week": gross_week, "gross_profit_month": gross_month,
        # Role-specific display names keep the dashboard language clear while
        # retaining the existing ledger calculations and payout reporting.
        "partner_profit_today": commission_today,
        "partner_profit_week": commission_week,
        "partner_profit_month": commission_month,
        "my_profit_today": commission_today,
        "my_profit_week": commission_week,
        "my_profit_month": commission_month,
        "my_total_profit": commission_total,
        "commission_today": commission_today, "commission_week": commission_week, "commission_month": commission_month,
        "commission_total": commission_total, "commission_paid": commission_paid,
        "commission_outstanding": commission_outstanding,
        "expense_today": expense_today, "expense_week": expense_week, "expense_month": expense_month,
        "net_profit_today": gross_today - commission_today - expense_today,
        "net_profit_week": gross_week - commission_week - expense_week,
        "net_profit_month": gross_month - commission_month - expense_month,
        "pairs_today": pairs(items.filter(sale__created_at__date=today)),
        "pairs_week": pairs(items.filter(sale__created_at__date__gte=week_start, sale__created_at__date__lte=today)),
        "pairs_month": pairs(items.filter(sale__created_at__date__gte=month_start, sale__created_at__date__lte=today)),
        "sales_trend": trend, "best_sales_day": peak,
        "best_selling_products": best_selling_products,
        "top_sizes": top_sizes,
        "stock_attention_products": stock_attention_products,
        "low_stock_variants": low_stock_variants,
        "expense_statuses": expense_statuses,
        "stock_ageing_note": "Stock receipt dates are not yet recorded, so accurate stock-ageing figures are not available.",
        "recent_sales": sales.select_related("seller").prefetch_related("items").order_by("-created_at")[:5],
        "dashboard_refreshed_at": timezone.now(),
    }
    return context


def dashboard_destination(user):
    if not user.is_active or user.is_archived:
        return "access_denied"

    if user.is_superuser or user.role == User.Role.ADMIN:
        return "admin_dashboard"

    return "agent_dashboard"


def home(request):
    if not request.user.is_authenticated:
        return redirect("login")

    return redirect(dashboard_destination(request.user))


@never_cache
def login_view(request):
    from django.contrib.auth.forms import AuthenticationForm

    if request.user.is_authenticated:
        return redirect(dashboard_destination(request.user))

    form = AuthenticationForm(
        request=request,
        data=request.POST if request.method == "POST" else None,
    )

    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        auth_login(request, user)

        if user.must_change_password:
            return redirect("force_password_change")

        return redirect(dashboard_destination(user))

    return render(request, "core/login.html", {"form": form})


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect("login")


@never_cache
@role_required("ADMIN")
def admin_dashboard(request):
    dashboard_products = (
        Product.objects.filter(is_active=True, is_archived=False)
        .prefetch_related(
            Prefetch(
                "variants",
                queryset=ProductVariant.objects.filter(is_active=True),
            )
        )[:4]
    )
    return render(
        request,
        "core/dashboard.html",
        {
            "active_agents_count": User.objects.filter(
                role=User.Role.AGENT,
                is_active=True,
                is_archived=False,
            ).count(),
            "staff_accounts_count": User.objects.filter(
                is_active=True,
                is_archived=False,
            ).count(),
            "catalogue_products_count": Product.objects.filter(
                is_active=True, is_archived=False
            ).count(),
            "dashboard_products": dashboard_products,
        },
    )


@never_cache
@role_required("AGENT")
def agent_dashboard(request):
    available_variants = ProductVariant.objects.filter(
        is_active=True,
        stock_quantity__gt=0,
    )
    available_products = Product.objects.filter(
        is_active=True,
        is_archived=False,
        variants__is_active=True,
        variants__stock_quantity__gt=0,
    ).distinct()
    dashboard_products = (
        available_products
        .prefetch_related(Prefetch("variants", queryset=available_variants))[:4]
    )
    return render(
        request,
        "core/dashboard.html",
        {
            "catalogue_products_count": available_products.count(),
            "dashboard_products": dashboard_products,
        },
    )


@never_cache
@role_required("ADMIN")
def admin_business_summary(request):
    return render(
        request,
        "core/business_summary.html",
        {
            "is_admin_summary": True,
            **_financial_dashboard_context(request.user, is_admin=True),
        },
    )


@never_cache
@role_required("AGENT")
def agent_business_summary(request):
    return render(
        request,
        "core/business_summary.html",
        {
            "is_admin_summary": False,
            **_financial_dashboard_context(request.user, is_admin=False),
        },
    )


def access_denied(request):
    return render(request, "core/403.html", status=403)


@never_cache
@role_required("ADMIN")
def agent_list(request):
    agents = User.objects.filter(
        role=User.Role.AGENT
    ).order_by("username")

    search = request.GET.get("q", "").strip()
    status = request.GET.get("status", "all")

    if search:
        agents = agents.filter(
            Q(username__icontains=search)
        )

    if status == "active":
        agents = agents.filter(is_active=True, is_archived=False)
    elif status == "suspended":
        agents = agents.filter(is_active=False, is_archived=False)
    elif status == "archived":
        agents = agents.filter(is_archived=True)
    else:
        agents = agents.filter(is_archived=False)

    page_obj = Paginator(agents, 15).get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "core/agents/list.html",
        {
            "page_obj": page_obj,
            "search": search,
            "status": status,
            "total_agents": User.objects.filter(
                role=User.Role.AGENT,
                is_archived=False,
            ).count(),
            "active_agents": User.objects.filter(
                role=User.Role.AGENT,
                is_active=True,
                is_archived=False,
            ).count(),
            "suspended_agents": User.objects.filter(
                role=User.Role.AGENT,
                is_active=False,
                is_archived=False,
            ).count(),
            "archived_agents": User.objects.filter(
                role=User.Role.AGENT,
                is_archived=True,
            ).count(),
        },
    )


@never_cache
@role_required("ADMIN")
def agent_create(request):
    form = AgentCreateForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        User.objects.create_user(
            username=form.cleaned_data["username"],
            password=form.cleaned_data["password"],
            role=User.Role.AGENT,
            is_active=True,
            is_staff=False,
            is_superuser=False,
            must_change_password=True,
        )

        messages.success(request, "User account created successfully.")
        return redirect("agent_list")

    return render(
        request,
        "core/agents/form.html",
        {
            "form": form,
            "page_title": "Create user account",
            "page_description": "Enter a username and password.",
            "submit_label": "Create account",
            "is_edit": False,
        },
    )


@never_cache
@role_required("ADMIN")
def agent_edit(request, user_id):
    agent = get_object_or_404(
        User,
        pk=user_id,
        role=User.Role.AGENT,
        is_archived=False,
    )

    form = AgentEditForm(
        request.POST if request.method == "POST" else None,
        agent=agent,
    )

    if request.method == "POST" and form.is_valid():
        agent.username = form.cleaned_data["username"]
        agent.save(update_fields=["username"])

        messages.success(request, "Username updated successfully.")
        return redirect("agent_list")

    return render(
        request,
        "core/agents/form.html",
        {
            "form": form,
            "page_title": "Edit user account",
            "page_description": "Change the account username.",
            "submit_label": "Save changes",
            "is_edit": True,
            "agent": agent,
        },
    )


@never_cache
@role_required("ADMIN")
def agent_password_reset(request, user_id):
    agent = get_object_or_404(
        User,
        pk=user_id,
        role=User.Role.AGENT,
        is_archived=False,
    )

    form = AgentPasswordForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        agent.set_password(form.cleaned_data["password"])
        agent.must_change_password = True
        agent.save(update_fields=["password", "must_change_password"])

        messages.success(request, "User password updated successfully.")
        return redirect("agent_list")

    return render(
        request,
        "core/agents/password.html",
        {"form": form, "agent": agent},
    )


@require_POST
@role_required("ADMIN")
def agent_account_action(request, user_id):
    agent = get_object_or_404(
        User,
        pk=user_id,
        role=User.Role.AGENT,
    )

    action = request.POST.get("action")

    if action == "suspend" and not agent.is_archived:
        agent.is_active = False
        agent.save(update_fields=["is_active"])
        messages.success(request, "Account suspended.")

    elif action == "activate" and not agent.is_archived:
        agent.is_active = True
        agent.save(update_fields=["is_active"])
        messages.success(request, "Account reactivated.")

    elif action == "archive" and not agent.is_archived:
        agent.is_active = False
        agent.is_archived = True
        agent.save(update_fields=["is_active", "is_archived"])
        messages.success(request, "Account archived.")

    elif action == "restore" and agent.is_archived:
        agent.is_archived = False
        agent.is_active = True
        agent.save(update_fields=["is_archived", "is_active"])
        messages.success(request, "Account restored.")

    else:
        messages.error(request, "This account action is unavailable.")

    return redirect("agent_list")


@never_cache
@login_required
def force_password_change(request):
    from django.contrib.auth.forms import PasswordChangeForm
    from django.contrib.auth import update_session_auth_hash

    if request.user.is_archived or not request.user.is_active:
        auth_logout(request)
        return redirect("login")

    if not request.user.must_change_password:
        return redirect(dashboard_destination(request.user))

    form = PasswordChangeForm(
        request.user,
        request.POST if request.method == "POST" else None,
    )

    if request.method == "POST" and form.is_valid():
        user = form.save()
        user.must_change_password = False
        user.save(update_fields=["must_change_password"])

        update_session_auth_hash(request, user)

        messages.success(request, "Password changed successfully.")
        return redirect(dashboard_destination(user))

    return render(
        request,
        "core/password_change.html",
        {"form": form},
    )