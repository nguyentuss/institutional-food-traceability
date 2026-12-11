from django.urls import path
from django.contrib.auth import views as av
from accounts.views import LoginView

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", av.LogoutView.as_view(next_page="/"), name="logout"),
]
