import time

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver


@receiver(user_logged_in)
def store_login_time(sender, request, user, **kwargs):
    now = time.time()
    request.session["kt_login_at"] = now
    request.session["kt_last_seen"] = now
