from django.urls import path

from kitchentrace.lineage import views

urlpatterns = [
    path("", views.explorer, name="trace_explorer"),
    path("forward/<int:lot_id>/", views.forward, name="trace_forward"),
    path(
        "backward/session/<int:session_id>/", views.backward_session, name="trace_backward_session"
    ),
    path("backward/meal/<int:meal_id>/", views.backward_meal, name="trace_backward_meal"),
]
