from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import AuthenticationForm


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = AuthenticationForm
