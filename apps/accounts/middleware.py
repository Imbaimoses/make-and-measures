from django.contrib.auth import logout
from django.shortcuts import redirect, render


class AccountStatusMiddleware:
    """End sessions for suspended or archived accounts."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user

        if user.is_authenticated:
            if not user.is_active or user.is_archived:
                logout(request)
                return redirect("login")

        return self.get_response(request)


class ForcePasswordChangeMiddleware:
    """Require users with temporary passwords to change them."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user

        if (
            user.is_authenticated
            and user.is_active
            and not user.is_archived
            and user.must_change_password
        ):
            allowed_paths = {
                "/account/password-change/",
                "/logout/",
            }

            if (
                request.path_info not in allowed_paths
                and not request.path_info.startswith(("/static/", "/media/"))
            ):
                return redirect("force_password_change")

        return self.get_response(request)


class AdminRoleMiddleware:
    """Restrict Django Admin to authorised administrators."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        is_admin_path = (
            request.path == "/admin"
            or request.path.startswith("/admin/")
        )

        if is_admin_path and request.user.is_authenticated:
            user = request.user

            allowed = (
                user.is_active
                and not user.is_archived
                and user.is_staff
                and (
                    user.is_superuser
                    or user.role == "ADMIN"
                )
            )

            if not allowed:
                return render(request, "core/403.html", status=403)

        return self.get_response(request)
