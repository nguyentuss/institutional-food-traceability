from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from kitchentrace.accounts.models import Organization
from kitchentrace.accounts.services import UserAdminService
from kitchentrace.core.enums import Role
from kitchentrace.core.errors import DomainError


class Command(BaseCommand):
    help = "Create an organization for a new name and its first ORG_ADMIN user."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--org", required=True, help="Name of the organization.")
        parser.add_argument("--username", required=True, help="User name of the admin.")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            with transaction.atomic():
                org, _ = Organization.objects.get_or_create(name=options["org"])
                user, password = UserAdminService(org=org, actor=None).create_user(
                    username=options["username"], role=Role.ORG_ADMIN
                )
        except DomainError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"Organization: {org.name}")
        self.stdout.write(f"User: {user.username}")
        self.stdout.write(f"Temporary password (shown one time): {password}")
