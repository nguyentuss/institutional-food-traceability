from django.urls import path

from kitchentrace.operations import views

urlpatterns = [
    path("receiving/", views.receiving, name="receiving"),
    path("receiving/new/", views.receiving_new, name="receiving_new"),
    path("batches/", views.batches, name="batches"),
    path("batches/new/", views.batch_new, name="batch_new"),
    path("sessions/", views.sessions, name="sessions"),
    path("sessions/new/", views.session_new, name="session_new"),
    path("samples/", views.samples, name="samples"),
    path("samples/new/", views.sample_new, name="sample_new"),
    path("exceptions/", views.exceptions, name="exceptions"),
]
