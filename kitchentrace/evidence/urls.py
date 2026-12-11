from django.urls import path

from kitchentrace.evidence import views

urlpatterns = [
    path("evidence/", views.EvidenceListView.as_view(), name="evidence_list"),
    path("evidence/new/", views.EvidenceCreateView.as_view(), name="evidence_new"),
    path("evidence/<int:pk>/file/", views.EvidenceFileView.as_view(), name="evidence_file"),
    path("incidents/<int:pk>/report/", views.DossierView.as_view(), name="incident_report"),
    path("audit/", views.AuditListView.as_view(), name="audit_list"),
]
