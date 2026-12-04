# Project agent memory

This file is the project's committed home for project-intrinsic agent knowledge: build, test, release, architecture, and sharp-edge notes that should travel with the code.

- Add durable project-specific notes here as they are discovered through real work.

## Project notes

- Demo for django-erp-framework + django-slick-reporting + django-jazzy-tabler (the theme is part of the showcase; jazzy-tabler replaced jazzmin).
- `requirements.txt`: erp-framework and slick-reporting are pinned to git integration commits, because the MCP report tools exist only in open library PRs. admin-api-mcp is pinned to a git commit because the erp-framework commit imports its pre-0.1.0 module name `admin_api`; 0.1.0 from PyPI (`admin_api_mcp`) breaks it.
- Report registry namespaces come from `base_model._meta.model_name` (or the module name when no `base_model`), so `{% get_report base_model=... %}` in `templates/` must use that namespace (e.g. `product.productmovementstatement`, not `purchase...`). Inspect `erp_framework.reporting.registry.report_registry._store` for the live keys.
- Settings follow the deployment contract documented in `README.md` / `.env.example`: env-driven via django-environ, sqlite fallback when `POSTGRES_DB` is unset, behind-proxy HTTPS settings always on.
- The demo seeds itself on the first request after `migrate` and resets every `DEMO_RESET_HOURS` (`my_shop/demo.py`); `python manage.py seed_demo` resets by hand. The `test`/`testuser123` login is view-only, not a superuser. Smoke tests: `python manage.py test` (see `my_shop/tests.py`).

## Maintaining this file

Keep this file for knowledge useful to almost every future agent session in this project.
Do not repeat what the codebase already shows; point to the authoritative file or command instead.
Prefer rewriting or pruning existing entries over appending new ones.
When updating this file, preserve this bar for all agents and keep entries concise.
