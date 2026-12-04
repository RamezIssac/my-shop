"""Smoke tests for the deployment contract, the public demo and its MCP server."""

import datetime
import io
import json
import os
import re
import subprocess
import sys
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db.models import Sum
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from erp_framework.base.helpers import report_access_function
from erp_framework.reporting.registry import report_registry
from erp_framework.sites import erp_admin_site
from expense.models import Expense, ExpenseTransaction
from my_shop import demo, seed
from my_shop.middleware import client_ip_middleware
from purchase.models import Purchase
from my_shop.client_ip import client_ip
from my_shop.turnstile import verify_token
from sales.models import Product, Sale
from sales.reports import SaleListReportView

SHOP_REPORTS = report_registry.get_all_reports(admin_site=erp_admin_site.name)
WRITE_TOOLS = {"create_object", "update_object", "delete_object", "run_action"}


class SettingsContractTests(TestCase):
    """The settings read from the environment keep the deployment contract."""

    def test_static_and_media_urls(self):
        """Static and media are served under fixed prefixes."""
        self.assertEqual(settings.STATIC_URL, "/static/")
        self.assertEqual(settings.MEDIA_URL, "/media/")

    def test_behind_proxy_https_settings(self):
        """HTTPS terminates at the proxy; CSRF trusts https on every allowed host."""
        self.assertEqual(settings.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https"))
        self.assertTrue(settings.USE_X_FORWARDED_HOST)
        env_hosts = [h for h in settings.ALLOWED_HOSTS if h != "testserver"]  # the test runner adds testserver
        self.assertEqual(settings.CSRF_TRUSTED_ORIGINS, [f"https://{h}" for h in env_hosts if h and h != "*"])

    def test_wsgi_asgi_importable(self):
        """Both server entry points import."""
        import importlib

        self.assertIsNotNone(importlib.import_module("my_shop.wsgi").application)
        self.assertIsNotNone(importlib.import_module("my_shop.asgi").application)

    def test_glitchtip_dsn_initialises_the_sdk(self):
        """A SENTRY_DSN makes the settings start the error tracking SDK without failing."""
        env = {**os.environ, "SENTRY_DSN": "https://public@glitchtip.invalid/1", "SENTRY_RELEASE": "test"}
        code = "import django; django.setup(); import sentry_sdk; print(sentry_sdk.get_client().is_active())"
        result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True,
                                cwd=settings.BASE_DIR, check=True)
        self.assertEqual(result.stdout.strip(), "True")


class FreshDeployTests(TestCase):
    """A database with only migrations applied logs in with the advertised demo credentials."""

    def test_advertised_login_works_on_a_fresh_database(self):
        """The first request seeds the demo; the prefilled credentials then log in."""
        self.assertFalse(get_user_model().objects.exists())
        page = self.client.get("/login/")
        self.assertContains(page, f"Username <code>{settings.DEMO_USERNAME}</code>")
        self.assertContains(page, f"password <code>{settings.DEMO_PASSWORD}</code>")
        self.assertContains(page, settings.DEMO_MCP_TOKEN)
        self.assertContains(page, f"resets every {settings.DEMO_RESET_HOURS} hours; last reset")
        self.assertNotContains(page, "cf-turnstile")
        response = self.client.post("/login/", {"username": settings.DEMO_USERNAME, "password": settings.DEMO_PASSWORD})
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertGreater(Sale.objects.count(), 500)


class DemoTestCase(TestCase):
    """Tests that start from a seeded demo and the demo account's session."""

    @classmethod
    def setUpTestData(cls):
        """Seed the demo once for the class."""
        demo.reset_demo()
        cls.user = get_user_model().objects.get(username=settings.DEMO_USERNAME)

    def setUp(self):
        """Log the demo account in."""
        self.client.force_login(self.user)


class ReadOnlyDemoTests(DemoTestCase):
    """The shared demo account browses everything and changes nothing."""

    def test_demo_account_is_staff_without_superuser(self):
        """The account works in the admin only through the view-only group."""
        self.assertTrue(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertTrue(self.user.has_perm("sales.view_sale"))
        self.assertFalse(self.user.has_perm("sales.change_sale"))
        self.assertFalse(self.user.has_perm("auth.view_user"))

    def test_writes_and_password_change_are_refused(self):
        """A POST and the password change page answer 403."""
        sale = Sale.objects.first()
        refused = self.client.post(f"/sales/sale/{sale.pk}/change/", {"number": "X"})
        self.assertEqual((refused.status_code, refused.content), (403, b"The demo account is read-only."))
        for site in ("", "/requests-dashboard"):
            self.assertEqual(self.client.get(f"{site}/password_change/").status_code, 403)
        sale.refresh_from_db()
        self.assertNotEqual(sale.number, "X")

    def test_request_log_is_hidden(self):
        """Visitor request data stays with the site owner."""
        response = self.client.get("/requests-dashboard/reports/request/requestlog/")
        self.assertEqual(response.status_code, 403)

    def test_other_staff_accounts_may_write(self):
        """The guard binds the demo account only."""
        self.client.force_login(get_user_model().objects.create_superuser("owner", password="pass"))
        self.assertNotEqual(self.client.post("/no-such-page/").status_code, 403)

    def test_head_and_options_are_reads(self):
        """HEAD and OPTIONS pass the read-only guard."""
        self.assertNotEqual(self.client.head("/").status_code, 403)
        self.assertNotEqual(self.client.options("/").status_code, 403)

    def test_reports_can_be_printed_and_exported(self):
        """The demo group may view, print and export every report."""
        request = RequestFactory().get("/")
        request.user = self.user
        for permission in ("view", "print", "export"):
            for report in SHOP_REPORTS:
                self.assertTrue(report_access_function(request, permission, report), (permission, report))

    def test_unknown_path_write_is_refused(self):
        """A POST to a path no URL matches is refused before it reaches a view."""
        self.assertEqual(self.client.post("/no-such-page/").status_code, 403)

    def test_seed_demo_command_resets_by_hand(self):
        """seed_demo restores deleted data and prints the login."""
        Sale.objects.all().delete()
        out = io.StringIO()
        call_command("seed_demo", stdout=out)
        self.assertTrue(Sale.objects.exists())
        self.assertIn(settings.DEMO_PASSWORD, out.getvalue())

    def test_logout_is_allowed(self):
        """Logging out is the one write the demo account may make."""
        response = self.client.post("/logout/")
        self.assertNotEqual(response.status_code, 403)

    def test_index_and_every_report_render(self):
        """The dashboard and each report page render, and each report serves its data rows."""
        self.assertEqual(self.client.get("/").status_code, 200)
        for report in SHOP_REPORTS:
            with self.subTest(report=report.get_report_code()):
                self.assertEqual(self.client.get(report.get_url()).status_code, 200)
                data = self.client.get(report.get_url(), headers={"x-requested-with": "XMLHttpRequest"})
                self.assertEqual(data.status_code, 200)
                self.assertTrue(data.json()["data"])


class DemoResetTests(DemoTestCase):
    """The data reset restores the demo when DEMO_RESET_HOURS have passed."""

    def test_reset_is_not_due_right_after_a_reset(self):
        """A fresh reset is not repeated."""
        self.assertFalse(demo.is_due())

    def test_due_reset_restores_deleted_data_and_password(self):
        """An old reset is repeated: deleted data and a changed password come back."""
        ExpenseTransaction.objects.all().delete()
        self.user.set_password("changed")
        self.user.date_joined = timezone.now() - datetime.timedelta(hours=settings.DEMO_RESET_HOURS + 1)
        self.user.save()
        self.assertTrue(demo.is_due())
        demo.reset_if_due()
        self.assertTrue(ExpenseTransaction.objects.exists())
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(settings.DEMO_PASSWORD))
        self.assertFalse(demo.is_due())


class ClientIpTests(SimpleTestCase):
    """Forwarded headers count only when a trusted proxy sent them."""

    def ip(self, remote, forwarded="", cf=""):
        """The client IP of a request from ``remote`` with the given headers."""
        meta = {"REMOTE_ADDR": remote, "HTTP_X_FORWARDED_FOR": forwarded, "HTTP_CF_CONNECTING_IP": cf}
        return client_ip(RequestFactory().get("/", **meta))

    def test_untrusted_peer_cannot_spoof(self):
        """A direct client's own X-Forwarded-For is ignored."""
        self.assertEqual(self.ip("203.0.113.9", forwarded="198.51.100.1"), "203.0.113.9")

    def test_cloudflare_peer_names_the_client(self):
        """Behind Cloudflare the CF-Connecting-IP header is the client."""
        self.assertEqual(self.ip("173.245.48.1", cf="198.51.100.7"), "198.51.100.7")
        self.assertEqual(self.ip("173.245.48.1", forwarded="198.51.100.8"), "198.51.100.8")

    def test_cf_header_counts_only_from_cloudflare(self):
        """A local proxy's request with a CF-Connecting-IP header keeps the forwarded client."""
        self.assertEqual(self.ip("127.0.0.1", forwarded="198.51.100.1", cf="198.51.100.9"), "198.51.100.1")

    @override_settings(TRUSTED_PROXY_CIDRS=["10.1.2.3/8"])
    def test_configured_proxy_cidr_with_host_bits_is_trusted(self):
        """A TRUSTED_PROXY_CIDRS entry with host bits still names a network."""
        self.assertEqual(self.ip("10.9.9.9", forwarded="198.51.100.1"), "198.51.100.1")

    def test_middleware_rewrites_remote_addr(self):
        """django-request logs the resolved client."""
        request = RequestFactory().get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="198.51.100.1")
        client_ip_middleware(lambda req: req)(request)
        self.assertEqual(request.META["REMOTE_ADDR"], "198.51.100.1")

    def test_unparsable_remote_addr_is_returned_as_is(self):
        """Without any parsable hop the raw REMOTE_ADDR is the answer."""
        self.assertEqual(self.ip("unix-socket"), "unix-socket")

    def test_local_proxy_chain_is_peeled(self):
        """Behind a local proxy the last untrusted hop is the client; an all-trusted chain gives its first hop."""
        self.assertEqual(self.ip("127.0.0.1", forwarded="198.51.100.1, 198.51.100.2"), "198.51.100.2")
        self.assertEqual(self.ip("127.0.0.1", forwarded="127.0.0.2"), "127.0.0.2")
        self.assertEqual(self.ip(""), "0.0.0.0")


class DemoResetScheduleTests(DemoTestCase):
    """When the reset runs."""

    def test_reset_is_due_exactly_at_the_interval(self):
        """A reset DEMO_RESET_HOURS old is due."""
        due_at = demo.last_reset() + datetime.timedelta(hours=settings.DEMO_RESET_HOURS)
        with mock.patch("my_shop.demo.timezone.now", return_value=due_at):
            self.assertTrue(demo.is_due())

    @override_settings(DEMO_RESET_HOURS=0)
    def test_zero_hours_never_resets_a_seeded_demo(self):
        """With DEMO_RESET_HOURS=0 a seeded demo is never due, however old."""
        years_later = demo.last_reset() + datetime.timedelta(days=3650)
        with mock.patch("my_shop.demo.timezone.now", return_value=years_later):
            self.assertFalse(demo.is_due())
        with mock.patch("my_shop.demo.reset_demo") as reset_demo:
            self.client.get("/login/")
        reset_demo.assert_not_called()

    @override_settings(DEMO_RESET_HOURS=0)
    def test_zero_hours_still_seeds_a_fresh_database(self):
        """With DEMO_RESET_HOURS=0 a database without the demo account seeds on its first request."""
        get_user_model().objects.filter(username=settings.DEMO_USERNAME).delete()
        self.client.get("/login/")
        self.assertIsNotNone(demo.last_reset())
        self.assertTrue(Sale.objects.exists())

    def test_each_worker_checks_once_a_minute(self):
        """Two requests in a row check the schedule once."""
        with mock.patch("my_shop.demo.reset_if_due") as reset_if_due:
            self.client.get("/login/")
            self.client.get("/login/")
        self.assertEqual(reset_if_due.call_count, 1)


class SeedDataTests(TestCase):
    """The seeded year keeps the shapes the reports and the MCP answers rely on."""

    TODAY = datetime.date(2026, 3, 15)

    @classmethod
    def setUpTestData(cls):
        """Seed once with a fixed end date."""
        owner = get_user_model().objects.create_user("owner")
        cls.summary = seed.seed_data(owner, today=cls.TODAY)

    def test_summary_counts_what_was_created(self):
        """The summary names each kind of record with its count."""
        self.assertEqual(self.summary, {"clients": 9, "products": 9, "sales": Sale.objects.count(),
                                        "purchases": Purchase.objects.count(),
                                        "expense payments": ExpenseTransaction.objects.count()})

    def test_every_day_of_the_window_has_sales(self):
        """Sales run on each of the DAYS + 1 days ending today."""
        days = {sale.date.date() for sale in Sale.objects.all()}
        self.assertEqual(len(days), seed.DAYS + 1)
        self.assertEqual(max(days), self.TODAY)

    def test_values_are_quantity_times_price_within_the_price_lists(self):
        """Sales sell near list price, purchases cost 55 to 75 percent of it."""
        for model, low, high in ((Sale, 0.95, 1.1), (Purchase, 0.55, 0.75)):
            for doc in model.objects.select_related("product"):
                listed = seed.PRODUCTS[doc.product.name]
                self.assertEqual(doc.value, doc.quantity * doc.price)
                self.assertTrue(listed * low - 0.01 <= float(doc.price) <= listed * high + 0.01, doc.number)

    def test_fixed_costs_on_the_first_and_parcels_on_shipping(self):
        """Every expense is paid on each 1st, other days only pay shipping parcels; each payment is within 10% of its amount."""
        rent = ExpenseTransaction.objects.filter(expense__name="Rent")
        window = [self.TODAY - datetime.timedelta(days=offset) for offset in range(seed.DAYS + 1)]
        firsts = {day for day in window if day.day == 1}
        self.assertEqual({payment.date.date() for payment in rent}, firsts)
        for payment in ExpenseTransaction.objects.select_related("expense"):
            amount = seed.EXPENSES[payment.expense.name] if payment.date.day == 1 else seed.PARCEL_COST
            self.assertTrue(amount * 0.9 - 0.01 <= float(payment.value) <= amount * 1.1 + 0.01, payment.number)
        others = ExpenseTransaction.objects.exclude(date__day=1)
        self.assertTrue(others.exists())
        self.assertEqual(set(others.values_list("expense__name", flat=True)), {"Shipping"})

    def test_stock_never_drops_below_zero(self):
        """The first day buys OPENING_STOCK of every product; after each day every product is still in stock."""
        first = Purchase.objects.filter(date__date=self.TODAY - datetime.timedelta(days=seed.DAYS))
        self.assertEqual(sorted(first.values_list("quantity", flat=True)), [seed.OPENING_STOCK] * 9)
        moves = [(doc.date, doc.product_id, doc.quantity) for doc in Purchase.objects.all()]
        moves += [(doc.date, doc.product_id, -doc.quantity) for doc in Sale.objects.all()]
        stock = {}
        for day, product, quantity in sorted(moves, key=lambda move: (move[0], -move[2])):
            stock[product] = stock.get(product, 0) + quantity
            self.assertGreaterEqual(stock[product], 0, (day, product))

    def test_document_numbers_count_up_per_day(self):
        """Sale and purchase numbers run 1..n per day; payment numbers carry the expense's first 3 letters."""
        for model, prefix in ((Sale, "S"), (Purchase, "P")):
            per_day = {}
            for number in model.objects.values_list("number", flat=True):
                match = re.fullmatch(rf"{prefix}-(\d{{8}})-(\d)", number)
                self.assertIsNotNone(match, number)
                per_day.setdefault(match[1], []).append(int(match[2]))
            for numbers in per_day.values():
                self.assertEqual(sorted(numbers), list(range(1, len(numbers) + 1)))
        self.assertTrue(ExpenseTransaction.objects.filter(number__regex=r"^E-\d{8}-REN$").exists())


@mock.patch("my_shop.demo.reset_if_due", mock.Mock())
class TurnstileTests(TestCase):
    """The login checks Turnstile when both keys are set."""

    @override_settings(TURNSTILE_SITE_KEY="site", TURNSTILE_SECRET_KEY="secret")
    def test_login_needs_a_valid_turnstile_token(self):
        """The widget is on the page and a failed check refuses valid credentials."""
        get_user_model().objects.create_user("staff", password="pass", is_staff=True)
        self.assertContains(self.client.get("/login/"), 'data-sitekey="site"')
        with mock.patch("my_shop.turnstile.verify_token", return_value=True):
            response = self.client.post("/login/", {"username": "staff", "password": "pass"})
        self.assertContains(response, "Captcha check failed")
        with mock.patch("my_shop.turnstile.verify_token", return_value=False):
            response = self.client.post("/login/", {"username": "staff", "password": "pass", "cf-turnstile-response": "t"})
        self.assertContains(response, "Captcha check failed")
        with mock.patch("my_shop.turnstile.verify_token", return_value=True):
            response = self.client.post("/login/", {"username": "staff", "password": "pass", "cf-turnstile-response": "t"})
        self.assertRedirects(response, "/", fetch_redirect_response=False)

    @override_settings(TURNSTILE_SITE_KEY="site")
    def test_one_key_alone_leaves_turnstile_off(self):
        """Without the secret key the login needs no token."""
        get_user_model().objects.create_user("staff", password="pass", is_staff=True)
        self.assertNotContains(self.client.get("/login/"), "cf-turnstile")
        response = self.client.post("/login/", {"username": "staff", "password": "pass"})
        self.assertRedirects(response, "/", fetch_redirect_response=False)

    @override_settings(TURNSTILE_SECRET_KEY="secret")
    def test_verify_token_reads_cloudflare_answer(self):
        """Cloudflare's success flag decides; a network failure counts as invalid."""
        answer = mock.MagicMock()
        answer.__enter__.return_value = io.BytesIO(b'{"success": true}')
        with mock.patch("urllib.request.urlopen", return_value=answer) as urlopen:
            self.assertTrue(verify_token("t", "198.51.100.1"))
        self.assertEqual(urlopen.call_args.args[0], "https://challenges.cloudflare.com/turnstile/v0/siteverify")
        for field in (b"secret=secret", b"response=t", b"remoteip=198.51.100.1"):
            self.assertIn(field, urlopen.call_args.kwargs["data"])
        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError), self.assertLogs("my_shop.turnstile"):
            self.assertFalse(verify_token("t", "198.51.100.1"))


class McpTests(DemoTestCase):
    """The public MCP endpoint answers from the demo data with the read-only demo token."""

    def call(self, method, params=None, token=None):
        """POST one JSON-RPC call to /mcp/ and return the parsed response."""
        response = self.client.post(
            "/mcp/",
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}),
            content_type="application/json",
            headers={"authorization": f"Bearer {token or settings.DEMO_MCP_TOKEN}",
                     "accept": "application/json, text/event-stream"},
        )
        return response

    def tool(self, name, **arguments):
        """Call one tool and return its structured result."""
        result = self.call("tools/call", {"name": name, "arguments": arguments}).json()["result"]
        self.assertFalse(result.get("isError"), result)
        return json.loads(result["content"][0]["text"])

    def test_tools_are_read_only_and_include_the_report_tools(self):
        """The report tools are listed and no write tool is."""
        names = {tool["name"] for tool in self.call("tools/list").json()["result"]["tools"]}
        self.assertLessEqual({"list_reports", "run_report", "run_dynamic_report", "resolve_entities"}, names)
        self.assertFalse(names & WRITE_TOOLS)

    def test_only_shop_models_are_exposed(self):
        """list_models names the shop apps' models and nothing else."""
        listed = json.dumps(self.tool("list_models"))
        for label in ("sales.sale", "purchase.purchase", "expense.expensetransaction"):
            self.assertIn(label, listed)
        self.assertNotIn("reporting.", listed)
        self.assertNotIn("auth.", listed)

    def test_a_wrong_token_is_refused(self):
        """Only the demo token opens the endpoint."""
        self.assertEqual(self.call("tools/list", token="aapi_myshopdemo_wrong").status_code, 401)

    def test_every_report_runs(self):
        """Each registered report is listed and runs."""
        listed = {report["report"] for report in self.tool("list_reports")["reports"]}
        self.assertEqual(listed, {report.get_report_code() for report in SHOP_REPORTS})
        for code in sorted(listed):
            with self.subTest(report=code):
                self.assertIn("rows", self.tool("run_report", report=code, max_rows=5))

    def test_list_report_totals_cover_every_row(self):
        """A cut list report declares totals over all its rows and names its summary report."""
        result = self.tool("run_report", report=SaleListReportView.get_report_code())
        self.assertTrue(result["truncated"])
        self.assertEqual(result["row_count"], Sale.objects.filter(date__gte=result["date_window"]["start"]).count())
        self.assertTrue(any(SaleListReportView.summary_report in line for line in result["help"]))

    def test_dynamic_report_answers_from_the_demo_data(self):
        """A top-clients dynamic report matches the database."""
        spec = {"report_model": "sales.sale", "group_by": "client",
                "columns": ["name", {"method": "Sum", "field": "value", "name": "sales"}]}
        result = self.tool("run_dynamic_report", spec=spec, order_by="-sales", max_rows=1)
        totals = Sale.objects.values("client__name").annotate(total=Sum("value")).order_by("-total")
        self.assertEqual(result["rows"][0][0], totals[0]["client__name"])
        self.assertEqual(float(result["totals"]["sales"]), float(Sale.objects.aggregate(total=Sum("value"))["total"]))
