from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from erp_framework.sites import erp_admin_site

from general_reports.views import FrontEdnDashboard
from my_shop.mcp import shop_mcp_site
from my_shop.turnstile import TurnstileAuthenticationForm
from request_analytics.views import Dashboard
from request_analytics.sites import requests_dashboard

for site in (erp_admin_site, requests_dashboard):
    site.login_form = TurnstileAuthenticationForm
    site.login_template = "my_shop/login.html"

urlpatterns = [
    path("mcp/", shop_mcp_site.urls),
    path("requests-dashboard/", requests_dashboard.urls),
    path(
        "front-end-dashboard/", FrontEdnDashboard.as_view(), name="front-end-dashboard"
    ),
    path("dashboard/", Dashboard.as_view(), name="front-end-dashboard"),
    path("", erp_admin_site.urls),
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
