from typing import Any

from django.apps import AppConfig
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.backends.signals import connection_created


def enable_sqlite_wal(sender: object, connection: BaseDatabaseWrapper, **kwargs: Any) -> None:
    if connection.vendor == "sqlite":
        with connection.cursor() as cur:
            cur.execute("PRAGMA journal_mode=WAL;")


class CoreConfig(AppConfig):
    name = "kitchentrace.core"
    label = "core"

    def ready(self) -> None:
        connection_created.connect(enable_sqlite_wal, dispatch_uid="kitchentrace.core.wal")
