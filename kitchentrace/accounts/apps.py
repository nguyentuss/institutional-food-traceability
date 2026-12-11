from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "kitchentrace.accounts"
    label = "accounts"

    def ready(self) -> None:
        from kitchentrace.accounts import signals  # noqa: F401
