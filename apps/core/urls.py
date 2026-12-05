from django.urls import path

from .views import (
    home,
    login_view,
    logout_view,
    admin_dashboard,
    agent_dashboard,
    admin_business_summary,
    agent_business_summary,
    access_denied,
    agent_list,
    agent_create,
    agent_edit,
    agent_password_reset,
    agent_account_action,
    force_password_change,
)

urlpatterns = [
    path("", home, name="home"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),

    path("dashboard/admin/", admin_dashboard, name="admin_dashboard"),
    path("dashboard/agent/", agent_dashboard, name="agent_dashboard"),
    path("dashboard/admin/business-summary/", admin_business_summary, name="business_summary_admin"),
    path("dashboard/agent/business-summary/", agent_business_summary, name="business_summary_partner"),

    path("dashboard/admin/agents/", agent_list, name="agent_list"),
    path("dashboard/admin/agents/create/", agent_create, name="agent_create"),
    path("dashboard/admin/agents/<int:user_id>/edit/", agent_edit, name="agent_edit"),
    path("dashboard/admin/agents/<int:user_id>/password/", agent_password_reset, name="agent_password_reset"),
    path("dashboard/admin/agents/<int:user_id>/action/", agent_account_action, name="agent_account_action"),

    path("account/password-change/", force_password_change, name="force_password_change"),
    path("access-denied/", access_denied, name="access_denied"),
]