"""The demo data: a small shop's clients, products and expense types plus a rolling year of documents."""

import datetime
import io
import random
from decimal import Decimal

from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from expense.models import Expense, ExpenseTransaction
from purchase.models import Purchase
from sales.models import Client, Product, Sale

RANDOM_SEED = 2026  # pragma: no mutate
DAYS = 365  # pragma: no mutate
CLIENTS = [
    "Northwind Cafe", "Harbor Books", "Blue Fern Studio", "Atlas Fitness", "Cedar Dental",  # pragma: no mutate
    "Lumen Architects", "Juniper School", "Orbit Coworking", "Maple Bakery",  # pragma: no mutate
]
# name: sale price; purchases cost 55 to 75 percent of it.
PRODUCTS = {
    "Notebook A5": 6, "Gel pen pack": 4, "Desk lamp": 39, "Office chair": 149, "Monitor stand": 45,  # pragma: no mutate
    "Paper ream A4": 7, "Whiteboard": 59, "Label printer": 89, "Backpack": 55,  # pragma: no mutate
}
# Monthly amounts, paid on the 1st; shipping is also paid per parcel on about a third of the days.
EXPENSES = {"Rent": 1800, "Salaries": 2600, "Electricity": 240, "Internet": 60, "Marketing": 300, "Shipping": 120}  # pragma: no mutate
PARCEL_COST = 30  # pragma: no mutate
OPENING_STOCK = 120  # pragma: no mutate


def _money(value) -> Decimal:
    """``value`` rounded to cents."""
    return Decimal(value).quantize(Decimal("0.01"))


def clear_data():
    """Delete every shop document and master record."""
    for model in (Sale, Purchase, ExpenseTransaction, Client, Product, Expense):
        model.objects.all().delete()


def _payments(rng, day, moment, expenses) -> list:
    """The day's expense payments: every monthly amount on the 1st, else a shipping parcel on about 30% of days."""
    if day.day == 1:
        paid = [(expense, EXPENSES[expense.name]) for expense in expenses]
    else:
        shipping = next(expense for expense in expenses if expense.name == "Shipping")
        paid = [(shipping, PARCEL_COST)] if rng.random() < 0.3 else []  # pragma: no mutate
    return [ExpenseTransaction(number=f"E-{day:%Y%m%d}-{expense.name[:3].upper()}", date=moment, expense=expense,
                               value=_money(amount * rng.uniform(0.9, 1.1)))
            for expense, amount in paid]


def seed_data(owner, today=None) -> dict:
    """Create the master records and DAYS of sales, purchases and expense payments ending ``today``."""
    rng = random.Random(RANDOM_SEED)
    today = today or timezone.localdate()
    for name in CLIENTS:
        Client(name=name, owner=owner).save()
    clients = list(Client.objects.order_by("pk"))
    products = Product.objects.bulk_create([Product(name=name) for name in PRODUCTS])
    expenses = Expense.objects.bulk_create([Expense(name=name) for name in EXPENSES])

    sales, purchases, payments = [], [], []
    for offset in range(DAYS, -1, -1):
        day = today - datetime.timedelta(days=offset)
        moment = timezone.make_aware(datetime.datetime.combine(day, datetime.time(12)))  # pragma: no mutate
        stamp = day.strftime("%Y%m%d")
        for i in range(rng.randint(2, 5)):  # pragma: no mutate
            product = rng.choice(products)
            quantity = rng.randint(1, 8)  # pragma: no mutate
            price = _money(PRODUCTS[product.name] * rng.uniform(0.95, 1.1))
            sales.append(Sale(number=f"S-{stamp}-{i + 1}", date=moment, client=rng.choice(clients),
                              product=product, quantity=quantity, price=price, value=quantity * price))
        opening = offset == DAYS  # the first day buys OPENING_STOCK of every product
        for i in range(len(products) if opening else rng.randint(1, 3)):  # pragma: no mutate
            product = products[len(purchases) % len(products)]  # round robin keeps every product in stock
            quantity = OPENING_STOCK if opening else rng.randint(5, 15)  # pragma: no mutate
            price = _money(PRODUCTS[product.name] * rng.uniform(0.55, 0.75))
            purchases.append(Purchase(number=f"P-{stamp}-{i + 1}", date=moment, product=product,
                                      quantity=quantity, price=price, value=quantity * price))
        payments += _payments(rng, day, moment, expenses)
    Sale.objects.bulk_create(sales)
    Purchase.objects.bulk_create(purchases)
    ExpenseTransaction.objects.bulk_create(payments)
    return {"clients": len(clients), "products": len(products), "sales": len(sales),
            "purchases": len(purchases), "expense payments": len(payments)}


def reseed(owner) -> dict:
    """Replace the shop data with a fresh seed and rebuild the MCP search index."""
    with transaction.atomic():
        clear_data()
        summary = seed_data(owner)
    call_command("rebuild_search_index", stdout=io.StringIO())
    return summary
