from django.contrib import admin
from erp_framework.sites import erp_admin_site

from .models import Expense, ExpenseTransaction


class ExpenseAdmin(admin.ModelAdmin):
    mcp_description = "An expense type, such as rent or shipping."
    search_fields = ["name"]


erp_admin_site.register(Expense, ExpenseAdmin)


class ExpenseTransactionAdmin(admin.ModelAdmin):
    mcp_description = "A payment of one expense type: its value is money spent."
    list_display = ['number', 'date', 'notes', 'expense', 'value']
    fields = ['number', 'date', 'expense', 'value', 'notes']
    list_filter = ['expense']
    date_hierarchy = 'date'
    search_fields = ['number', 'notes']

erp_admin_site.register(ExpenseTransaction, ExpenseTransactionAdmin)
