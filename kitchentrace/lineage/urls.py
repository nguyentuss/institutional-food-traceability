from django.urls import path

from kitchentrace.lineage import views

urlpatterns = [
    path("", views.ExplorerView.as_view(), name="trace_explorer"),
    path("forward/<int:lot_id>/", views.ForwardTraceView.as_view(), name="trace_forward"),
    path(
        "backward/session/<int:session_id>/",
        views.BackwardSessionTraceView.as_view(),
        name="trace_backward_session",
    ),
    path(
        "backward/meal/<int:meal_id>/",
        views.BackwardMealTraceView.as_view(),
        name="trace_backward_meal",
    ),
]
