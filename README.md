# my-shop

A Django ERP framework example project: the public demo for
[django-erp-framework](https://github.com/RamezIssac/django-erp-framework),
[django-slick-reporting](https://github.com/ra-systems/django-slick-reporting),
[django-admin-api-mcp](https://github.com/RamezIssac/django-admin-api)
and [django-jazzy-tabler](https://pypi.org/project/django-jazzy-tabler/).

This is the code for the demo site at my-shop.django-erp.com.

## What the demo shows

* Documents: sales, purchases and expense payments over a small shop's clients, products and expense types.
* Reports: every registered slick-reporting report (lists, totals, time series, cross tab, stock movement,
  profitability), with charts, export and print.
* AI over MCP: a read-only MCP server at `/mcp/` with the shop models, search, the registered reports
  and ad-hoc dynamic reports. A long list report answers with its first rows, totals over every row and a
  pointer to its summary report.
* jazzy-tabler theme, light by default with the dark mode toggle in the navbar.

## Quickstart (local development)

Requires Python 3.10+.

```bash
git clone <repo> && cd my-shop
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python manage.py migrate
python manage.py runserver
```

The first request after `migrate` seeds the demo: the login `test` / `testuser123` (filled in on the login
page), its MCP token and a rolling year of shop data. `python manage.py seed_demo` resets it by hand.

No `.env` is needed for local development: without one you get DEBUG off, an sqlite database,
`ALLOWED_HOSTS=127.0.0.1,localhost` and a built-in development `SECRET_KEY`.

Then browse:

* `/`: the ERP admin site with the dashboard and reports
* `/mcp/`: the MCP endpoint (Streamable HTTP, bearer token)
* `/requests-dashboard/`: request analytics reports, for superusers
* `/front-end-dashboard/`: a sample front-end dashboard page

Run the smoke tests with `python manage.py test`.

## The public demo

* The demo login is a staff account with view permissions on the shop models and reports. It may browse,
  run and export reports and log out; every other write and the password change answer 403.
* The data, the demo login and its token reset every `DEMO_RESET_HOURS` (default 24). The demo account's
  `date_joined` records the last reset; the first request after the interval reseeds.
* The login page carries Cloudflare Turnstile when both keys are set, and django-axes locks a username
  from one client IP after `AXES_FAILURE_LIMIT` failures.
* Errors go to GlitchTip (any Sentry-protocol server) when `SENTRY_DSN` is set.

### AI over MCP

Connect an MCP client to `/mcp/` with the public view-only token
`aapi_myshopdemo_public-read-only-demo-token`, for example with Claude Code:

```bash
claude mcp add --transport http my-shop https://my-shop.django-erp.com/mcp/ \
  --header "Authorization: Bearer aapi_myshopdemo_public-read-only-demo-token"
```

Then ask "Which client bought the most this year?" or "How much stock of each product is on hand?".
The server only lists read tools: `list_reports`, `run_report`, `run_dynamic_report`, `resolve_entities`,
`list_objects` and the other read tools of django-admin-api-mcp.

## Library versions

The MCP report tools, the dynamic report and the report row policy are not released yet. `requirements.txt`
pins django-erp-framework and django-slick-reporting to the integration commits a pilot ERP project runs.
django-admin-api-mcp is pinned to the commit with the module name `admin_api`, which the pinned
erp-framework imports. Everything else is a released PyPI version.

## Configuration (.env)

Settings are read from the environment; a `.env` file placed next to `manage.py` is loaded automatically.
See `.env.example` for the full list.

| Variable | Purpose | Default |
| --- | --- | --- |
| `SECRET_KEY` | Django secret key | built-in dev-only value |
| `DEBUG` | debug mode, cast to bool | `false` |
| `ALLOWED_HOSTS` | comma-separated hosts | `127.0.0.1,localhost` |
| `POSTGRES_DB` | when set, Postgres is used | unset: sqlite |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | Postgres credentials | none |
| `POSTGRES_HOST` / `POSTGRES_PORT` | Postgres location | `127.0.0.1` / `5432` |
| `REDIS_URL` | cache backend location | unset: local memory |
| `STATIC_ROOT` / `MEDIA_ROOT` | collected static / uploads | `./collected_static` / `./media` |
| `DEMO_USERNAME` / `DEMO_PASSWORD` | the shared read-only login | `test` / `testuser123` |
| `DEMO_MCP_TOKEN` | the public view-only MCP token | `aapi_myshopdemo_public-read-only-demo-token` |
| `DEMO_RESET_HOURS` | hours between data resets, `0` seeds once and never resets | `24` |
| `TURNSTILE_SITE_KEY` / `TURNSTILE_SECRET_KEY` | Turnstile on the login, both needed | unset: off |
| `AXES_FAILURE_LIMIT` / `AXES_COOLOFF_MINUTES` | login lockout | `5` / `60` |
| `TRUSTED_PROXY_CIDRS` | proxies whose `X-Forwarded-For` is trusted | loopback and Cloudflare only |
| `SENTRY_DSN` / `SENTRY_ENVIRONMENT` / `SENTRY_RELEASE` | GlitchTip error tracking | unset: off |

`STATIC_URL` is `/static/` and `MEDIA_URL` is `/media/`.
For deployment behind a proxy terminating HTTPS (e.g. Cloudflare),
`CSRF_TRUSTED_ORIGINS` is derived as `https://<host>` for each allowed host,
and `SECURE_PROXY_SSL_HEADER` / `USE_X_FORWARDED_HOST` are already set.

For production: `pip install -r requirements.txt`, write a real `.env`,
then `python manage.py migrate && python manage.py collectstatic`. The
serving layer is provided by the hosting platform, which runs this app with
uWSGI (wsgi module `my_shop.wsgi`) and Daphne (asgi `my_shop.asgi`). No
WSGI/ASGI server is pinned here.
