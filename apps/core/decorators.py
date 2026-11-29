from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import render


def role_required(*allowed_roles):
    """
    Enforce user roles and account status on protected views.
    Navigation visibility is never treated as security.
    """

    def decorator(view_func):

        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            user = request.user

            authorised = (
                user.is_authenticated
                and user.is_active
                and not user.is_archived
                and (
                    user.role in allowed_roles
                    or (
                        user.is_superuser
                        and "ADMIN" in allowed_roles
                    )
                )
            )

            if not authorised:
                return render(
                    request,
                    "core/403.html",
                    status=403,
                )

            return view_func(request, *args, **kwargs)

        return login_required(
            wrapped,
            login_url="login",
        )

    return decorator
