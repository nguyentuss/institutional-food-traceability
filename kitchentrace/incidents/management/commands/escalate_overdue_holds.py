from typing import Any

from django.core.management.base import BaseCommand

from kitchentrace.incidents.services import HoldService


class Command(BaseCommand):
    help = "Escalate each overdue hold in PENDING or ASSIGNED and print the number"

    def handle(self, *args: Any, **options: Any) -> None:
        self.stdout.write(str(HoldService.escalate_overdue()))
