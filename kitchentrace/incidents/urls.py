from django.urls import path

from kitchentrace.incidents import views

urlpatterns = [
    path("incidents/", views.incident_list, name="incident_list"),
    path("incidents/new/", views.incident_new, name="incident_new"),
    path("incidents/<int:pk>/", views.incident_detail, name="incident_detail"),
    path("incidents/<int:pk>/transition/", views.incident_transition, name="incident_transition"),
    path("incidents/<int:pk>/trace/", views.incident_trace, name="incident_trace"),
    path("incidents/<int:pk>/holds/", views.incident_holds, name="incident_holds"),
    path("incidents/<int:pk>/holds/new/", views.hold_new, name="hold_new"),
    path("incidents/<int:pk>/holds/<int:hid>/confirm/", views.hold_confirm, name="hold_confirm"),
    path("incidents/<int:pk>/notify/", views.incident_notify, name="incident_notify"),
]
