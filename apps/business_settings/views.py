from django.contrib import messages
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache

from apps.core.decorators import role_required
from .forms import BusinessSettingForm
from .models import BusinessSetting


@never_cache
@role_required("ADMIN")
def settings_view(request):
    settings = BusinessSetting.load()

    if request.method == "POST":
        form = BusinessSettingForm(request.POST, instance=settings)

        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Business settings have been updated successfully."
            )
            return redirect("business_settings")
    else:
        form = BusinessSettingForm(instance=settings)

    return render(
        request,
        "business_settings/settings.html",
        {
            "form": form,
            "business_settings": settings,
        },
    )
