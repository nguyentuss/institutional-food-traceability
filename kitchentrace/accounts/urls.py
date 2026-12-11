from django.contrib.auth import views as av
from django.urls import path

from kitchentrace.accounts.views import (
    LoginView,
    OtpSetupView,
    OtpVerifyView,
    PasswordChangeView,
    UserCreateView,
    UserListView,
    UserPasswordResetView,
    UserUpdateView,
)

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", av.LogoutView.as_view(next_page="/"), name="logout"),
    path("password/", PasswordChangeView.as_view(), name="password_change"),
    path("otp/setup/", OtpSetupView.as_view(), name="otp_setup"),
    path("otp/verify/", OtpVerifyView.as_view(), name="otp_verify"),
    path("users/", UserListView.as_view(), name="user_list"),
    path("users/new/", UserCreateView.as_view(), name="user_new"),
    path("users/<int:pk>/", UserUpdateView.as_view(), name="user_edit"),
    path(
        "users/<int:pk>/reset-password/",
        UserPasswordResetView.as_view(),
        name="user_reset_password",
    ),
]
