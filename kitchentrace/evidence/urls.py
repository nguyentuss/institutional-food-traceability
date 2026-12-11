from django.urls import path

from kitchentrace.evidence import views

urlpatterns = [
    path("evidence/", views.evidence_list, name="evidence_list"),
    path("evidence/new/", views.evidence_new, name="evidence_new"),
    path("incidents/<int:pk>/report/", views.dossier, name="incident_report"),
    path("audit/", views.audit_list, name="audit_list"),
]
