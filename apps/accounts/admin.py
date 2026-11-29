from django.contrib import admin
from django.contrib.admin import AdminSite
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group

from .models import User


class MakeMeasuresAdminSite(AdminSite):
    site_header = "Make & Measures Administration"
    site_title = "Make & Measures"
    index_title = "Business Administration"

    def has_permission(self, request):
        user = request.user

        return bool(
            user.is_active
            and user.is_staff
            and (
                user.is_superuser
                or getattr(user, "role", None) == "ADMIN"
            )
        )


make_measures_admin_site = MakeMeasuresAdminSite(
    name="make_measures_admin"
)


@admin.register(User, site=make_measures_admin_site)
class UserAdmin(DjangoUserAdmin):

    ordering = ("staff_id",)

    list_display = (
        "staff_id",
        "username",
        "full_name",
        "role",
        "is_active",
        "is_staff",
    )

    list_filter = (
        "role",
        "is_active",
        "is_staff",
        "is_superuser",
    )

    search_fields = (
        "staff_id",
        "username",
        "full_name",
        "email",
    )

    readonly_fields = ("created_at",)

    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Make & Measures Account Information", {
            "fields": (
                "staff_id",
                "full_name",
                "role",
                "must_change_password",
                "created_at",
            )
        }),
    )

    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("Make & Measures Account Information", {
            "fields": (
                "staff_id",
                "full_name",
                "role",
            )
        }),
    )

    list_per_page = 25


make_measures_admin_site.register(Group)
