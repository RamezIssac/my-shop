from django.conf import settings
from django.core.management.base import BaseCommand

from my_shop.demo import reset_demo


class Command(BaseCommand):
    """Reset the demo by hand: the read-only demo login, its MCP token and a fresh year of shop data."""

    help = "Restore the demo login and MCP token, then replace the shop data with a fresh seed."

    def handle(self, *args, **options):
        """Run the reset and print what it created."""
        summary = reset_demo()
        self.stdout.write(self.style.SUCCESS(f"Demo seeded: {summary}"))
        self.stdout.write(f"Log in with '{settings.DEMO_USERNAME}' / '{settings.DEMO_PASSWORD}'.")
