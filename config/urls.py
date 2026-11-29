from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from apps.accounts.admin import make_measures_admin_site


urlpatterns = [
    path("admin/", make_measures_admin_site.urls),
    path("products/", include("apps.catalog.urls")),
    path("sales/", include("apps.sales.urls")),
    path("payments/", include("apps.payments.urls")),
    path("dashboard/admin/settings/", include("apps.business_settings.urls")),
    path("", include("apps.core.urls")),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
