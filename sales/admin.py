from django.contrib import admin
from erp_framework.admin.admin import EntityAdmin

from .models import Client, Product, Sale
from erp_framework.sites import erp_admin_site

class ClientAdmin(EntityAdmin):
    """Clients, with their MCP description."""

    mcp_description = "A customer the shop sells to; each sale names one client."


class ProductAdmin(admin.ModelAdmin):
    """Products, searchable by name."""

    mcp_description = "An item the shop buys from suppliers and sells to clients."
    search_fields = ["name"]


erp_admin_site.register(Client, ClientAdmin)
erp_admin_site.register(Product, ProductAdmin)


class SaleAdmin(admin.ModelAdmin):
    mcp_description = "A sale of one product to one client: quantity times price gives its value."
    list_display = ["number", "date", "client", "product", "quantity", "price", "value"]
    list_display_links = ["number"]
    list_filter = ["client", "product", "date"]
    search_fields = ["number", "client__name", "product__name"]
    date_hierarchy = "date"
    fields = ["number", "date", "client", "product", "quantity", "price", "value"]
    readonly_fields = ["value"]


erp_admin_site.register(Sale, SaleAdmin)
