"""The public read-only MCP server: the shop models, search and the report tools, in English."""

from erp_framework.api import ERPMcpSite, erp_api_site

from my_shop.demo import SHOP_APPS

SHOP_INSTRUCTIONS = """
8. My Shop is a demo office-supplies shop: it sells products to clients (sales), buys stock (purchases) \
and pays expenses (expense transactions). Its data covers the last 12 months."""


class ShopMcpSite(ERPMcpSite):
    """Exposes only the shop apps' models and reports."""

    instructions = ERPMcpSite.instructions + SHOP_INSTRUCTIONS

    def is_exposed(self, model_admin) -> bool:
        """Only the shop apps' admins."""
        return model_admin.model._meta.app_label in SHOP_APPS and super().is_exposed(model_admin)

    def is_report_exposed(self, report_class) -> bool:
        """Every report on a shop model, including the profitability and stock views without an admin."""
        return report_class.get_report_model()._meta.app_label in SHOP_APPS

    def get_language(self, request) -> str:
        """English; MCP clients send no Accept-Language."""
        return "en"


shop_mcp_site = ShopMcpSite(erp_api_site, name="shop_mcp", server_name="my-shop", read_only=True)
