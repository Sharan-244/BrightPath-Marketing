import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils.crypto import get_random_string

from core.demo import seed_demo_for_workspace
from workspace.models import BusinessProfile

User = get_user_model()


class Command(BaseCommand):
    help = (
        "Idempotently creates or updates a demo small-business workspace with "
        "clearly labelled sample records."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--username",
            default="demo_owner",
            help="Username for the demo workspace owner (default: demo_owner).",
        )
        parser.add_argument(
            "--password",
            default="",
            help="Optional password for newly created demo user (otherwise reads DEMO_USER_PASSWORD or generates a random password).",
        )

    def handle(self, *args, **options):
        username = options["username"].strip() or "demo_owner"
        user, created_user = User.objects.get_or_create(
            username=username,
            defaults={
                "email": f"{username}@example.invalid",
                "first_name": "Demo",
                "last_name": "Owner",
            },
        )
        if created_user:
            password = (
                options["password"].strip()
                or os.environ.get("DEMO_USER_PASSWORD", "").strip()
            )
            generated = False
            if not password:
                password = get_random_string(14)
                generated = True
            user.set_password(password)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Created demo user '{username}'."))
            if generated:
                self.stdout.write(
                    self.style.WARNING(
                        f"Generated one-time password for '{username}': {password}"
                    )
                )
        else:
            self.stdout.write(f"Using existing user '{username}'.")

        workspace, created_ws = BusinessProfile.objects.get_or_create(
            owner=user,
            defaults={
                "name": "Maple Street Bakery (Demo)",
                "business_type": "food_beverage",
                "category": "Artisan Pastries & Coffee",
                "location": "Austin, TX",
                "currency": "USD",
                "timezone": "America/Chicago",
                "primary_goal": "local_foot_traffic",
                "description": "Demo small-business workspace showcasing BrightPath features.",
                "onboarding_completed": True,
                "demo_mode_enabled": True,
            },
        )
        if not created_ws and not workspace.onboarding_completed:
            workspace.onboarding_completed = True
            workspace.save(update_fields=["onboarding_completed", "updated_at"])

        seeded = seed_demo_for_workspace(workspace)
        if seeded:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Seeded clearly labelled sample data for workspace '{workspace.name}'."
                )
            )
        else:
            self.stdout.write(
                f"Sample demo data already present for workspace '{workspace.name}' (no duplicates created)."
            )
