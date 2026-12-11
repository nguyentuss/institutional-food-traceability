from django.urls import path

from kitchentrace.incidents import views

urlpatterns = [
    path("incidents/", views.IncidentListView.as_view(), name="incident_list"),
    path("incidents/new/", views.IncidentCreateView.as_view(), name="incident_new"),
    path(
        "incidents/new/lots/",
        views.IncidentLotOptionsView.as_view(),
        name="incident_lot_options",
    ),
    path("incidents/<int:pk>/", views.IncidentDetailView.as_view(), name="incident_detail"),
    path(
        "incidents/<int:pk>/transition/",
        views.IncidentTransitionView.as_view(),
        name="incident_transition",
    ),
    path("incidents/<int:pk>/trace/", views.IncidentTraceView.as_view(), name="incident_trace"),
    path("incidents/<int:pk>/holds/", views.HoldListView.as_view(), name="incident_holds"),
    path("incidents/<int:pk>/holds/new/", views.HoldCreateView.as_view(), name="hold_new"),
    path(
        "incidents/<int:pk>/holds/bulk/",
        views.HoldBulkCreateView.as_view(),
        name="hold_bulk_new",
    ),
    path(
        "incidents/<int:pk>/holds/<int:hid>/confirm/",
        views.HoldConfirmView.as_view(),
        name="hold_confirm",
    ),
    path(
        "incidents/<int:pk>/holds/<int:hid>/release/",
        views.HoldReleaseView.as_view(),
        name="hold_release",
    ),
    path(
        "incidents/<int:pk>/holds/<int:hid>/file/",
        views.HoldFileView.as_view(),
        name="hold_file",
    ),
    path("incidents/<int:pk>/notify/", views.NotifyView.as_view(), name="incident_notify"),
]
