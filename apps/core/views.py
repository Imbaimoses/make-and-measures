from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.catalog.models import Product, ProductVariant
from apps.accounts.forms import (
    AgentCreateForm,
    AgentEditForm,
    AgentPasswordForm,
)
from .decorators import role_required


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