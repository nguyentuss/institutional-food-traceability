from django.apps import AppConfig
from django.db.backends.signals import connection_created


def enable_sqlite_wal(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        with connection.cursor() as cur:
            cur.execute("PRAGMA journal_mode=WAL;")


class CoreConfig(AppConfig):
    name = "kitchentrace.core"
    label = "core"

    def ready(self):
        connection_created.connect(enable_sqlite_wal, dispatch_uid="kitchentrace.core.wal")
