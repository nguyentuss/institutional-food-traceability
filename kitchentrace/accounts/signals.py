import time
from typing import Any

from django.contrib.auth.signals import user_logged_in
from django.db.models import Model
from django.dispatch import receiver
from django.http import HttpRequest


@receiver(user_logged_in)
def store_login_time(sender: type[Model], request: HttpRequest, user: Model, **kwargs: Any) -> None:
    now = time.time()
    request.session["kt_login_at"] = now
    request.session["kt_last_seen"] = now
