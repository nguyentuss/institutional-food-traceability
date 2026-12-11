from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from kitchentrace.accounts.models import Organization
from kitchentrace.evidence.audit import entry_hash_of
from kitchentrace.evidence.models import AuditEntry


class Command(BaseCommand):
    """Usage: manage.py verify_audit_chain [--org ID]
    Recomputes each hash in `seq` order for each organization.
    Prints `ok <org id> <number of entries>` for a good chain.
    Raises CommandError with the organization and the first bad `seq` for a broken chain."""

    help = "Make sure that the audit chain of each organization is intact"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--org", type=int, help="Only this organization id")

    def handle(self, *args: Any, **options: Any) -> None:
        orgs = Organization.objects.order_by("pk")
        if options["org"] is not None:
            orgs = orgs.filter(pk=options["org"])
        for org in orgs:
            count = self.verify_org(org)
            self.stdout.write(f"ok {org.pk} {count}")

    def verify_org(self, org: Organization) -> int:
        prev_hash = ""
        count = 0
        for entry in AuditEntry.objects.filter(org=org).order_by("seq").iterator():
            count += 1
            expected = entry_hash_of(
                prev_hash=prev_hash,
                seq=entry.seq,
                org_id=entry.org_id,
                actor_id=entry.actor_id,
                action=entry.action,
                object_type=entry.object_type,
                object_id=entry.object_id,
                detail=entry.detail,
                incident_id=entry.incident_id,
                timestamp=entry.timestamp,
            )
            if entry.seq != count or entry.prev_hash != prev_hash or entry.entry_hash != expected:
                raise CommandError(f"Audit chain broken: organization {org.pk}, seq {entry.seq}.")
            prev_hash = entry.entry_hash
        return count
