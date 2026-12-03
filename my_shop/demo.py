"""The public demo: a shared read-only account, its read-only MCP token and the periodic data reset.

The demo account's ``date_joined`` records the last reset; a missing account or a reset older than
DEMO_RESET_HOURS makes the next request reseed, so a freshly migrated database logs in on its first visit.
"""

import datetime
import logging
import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import transaction
from django.http import HttpResponseForbidden
from django.urls import Resolver404, resolve
from django.utils import timezone

from admin_api.models import ApiToken, TOKEN_PREFIX, hash_secret
from erp_framework.reporting.models import GroupReportPermission
from erp_framework.reporting.registry import report_registry
from erp_framework.sites import erp_admin_site
from my_shop.seed import reseed
from my_shop.turnstile import turnstile_enabled

log = logging.getLogger(__name__)
SHOP_APPS = ("sales", "purchase", "expense", "general_reports")
VIEWERS_GROUP = "Demo viewers"  # pragma: no mutate
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")
WRITABLE_URLS = ("logout", "endpoint")  # every admin site's logout and the MCP endpoint
NEVER_RESET = timezone.make_aware(datetime.datetime(2000, 1, 1))  # pragma: no mutate
RESET_CHECK_SECONDS = 60  # pragma: no mutate


def ensure_viewers_group() -> Group:
    """The group that may view every shop model and run every report of the ERP site, and nothing else."""
    group, _ = Group.objects.get_or_create(name=VIEWERS_GROUP)
    group.permissions.set(Permission.objects.filter(content_type__app_label__in=SHOP_APPS, codename__startswith="view_"))
    GroupReportPermission.objects.filter(group=group).delete()
    GroupReportPermission.objects.bulk_create(
        GroupReportPermission(group=group, report_code=report.get_report_code(), view=True, print=True, export=True)
        for report in report_registry.get_all_reports(admin_site=erp_admin_site.name)
    )
    return group


def ensure_demo_token(user) -> ApiToken:
    """The view-only MCP token whose raw value is the public DEMO_MCP_TOKEN setting."""
    prefix, _, secret = settings.DEMO_MCP_TOKEN.removeprefix(TOKEN_PREFIX).partition("_")
    ApiToken.objects.filter(prefix=prefix).delete()
    return ApiToken.objects.create(user=user, name="Public demo (read-only)", kind="mcp", scopes=["*.*:view"],  # pragma: no mutate
                                   prefix=prefix, key_hash=hash_secret(secret))


def reset_demo() -> dict:
    """Restore the demo account, its group and token, then reseed the shop data."""
    with transaction.atomic():
        user, _ = get_user_model().objects.select_for_update().get_or_create(username=settings.DEMO_USERNAME)
        user.is_staff, user.is_superuser, user.is_active = True, False, True
        user.set_password(settings.DEMO_PASSWORD)
        user.date_joined = timezone.now()
        user.save()
        user.user_permissions.clear()
        user.groups.set([ensure_viewers_group()])
        ensure_demo_token(user)
        return reseed(owner=user)


def last_reset():
    """When the demo data was last reset, or None before the first reset."""
    joined = get_user_model().objects.filter(username=settings.DEMO_USERNAME).values_list("date_joined", flat=True)
    return next((when for when in joined if when > NEVER_RESET), None)  # pragma: no mutate


def is_due() -> bool:
    """Whether no reset happened yet or DEMO_RESET_HOURS have passed since the last one."""
    last = last_reset()
    return last is None or timezone.now() - last >= datetime.timedelta(hours=settings.DEMO_RESET_HOURS)


def reset_if_due():
    """Run ``reset_demo`` when it is due, once across workers: the demo account's row lock serialises them."""
    if not is_due():
        return
    # Committed before the lock: on a fresh database the workers then queue on one row.
    get_user_model().objects.get_or_create(username=settings.DEMO_USERNAME, defaults={"date_joined": NEVER_RESET})
    with transaction.atomic():
        list(get_user_model().objects.select_for_update().filter(username=settings.DEMO_USERNAME))
        if is_due():  # another worker may have reset while this one waited for the lock
            log.info("Demo data reset: %s", reset_demo())  # pragma: no mutate


def demo_reset(get_response):
    """Reset the demo when due; each worker checks at most once a minute."""
    next_check = 0.0  # pragma: no mutate

    def middleware(request):
        """Check the reset schedule, then answer the request."""
        nonlocal next_check
        if settings.DEMO_RESET_HOURS and time.monotonic() >= next_check:
            next_check = time.monotonic() + RESET_CHECK_SECONDS
            reset_if_due()
        return get_response(request)

    return middleware


def read_only_demo(get_response):
    """The demo account may browse, run reports and log out; other writes and the password change are refused.

    The MCP endpoint stays open: it authenticates by token only and its site is read-only.
    """

    def middleware(request):
        """Refuse a write or a password change by the demo account."""
        if request.user.is_authenticated and request.user.get_username() == settings.DEMO_USERNAME:
            try:
                url_name = resolve(request.path_info).url_name
            except Resolver404:
                url_name = None  # pragma: no mutate
            is_write = request.method not in SAFE_METHODS and url_name not in WRITABLE_URLS
            if is_write or url_name == "password_change":
                return HttpResponseForbidden("The demo account is read-only.")
        return get_response(request)

    return middleware


def demo_login(request):
    """The demo credentials, MCP token, reset schedule and Turnstile site key for the login page."""
    return {
        "demo_username": settings.DEMO_USERNAME,
        "demo_password": settings.DEMO_PASSWORD,
        "demo_mcp_token": settings.DEMO_MCP_TOKEN,
        "demo_reset_hours": settings.DEMO_RESET_HOURS,
        "demo_last_reset": last_reset,
        "turnstile_site_key": settings.TURNSTILE_SITE_KEY if turnstile_enabled() else "",
    }
