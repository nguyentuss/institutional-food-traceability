from django.urls import path

from kitchentrace.operations import views

urlpatterns = [
    path("receiving/", views.DeliveryListView.as_view(), name="receiving"),
    path("receiving/new/", views.DeliveryCreateView.as_view(), name="receiving_new"),
    path("receiving/new/row/", views.DeliveryRowView.as_view(), name="receiving_row"),
    path(
        "receiving/lines/<int:pk>/photo/",
        views.DeliveryLinePhotoView.as_view(),
        name="delivery_line_photo",
    ),
    path("batches/", views.BatchListView.as_view(), name="batches"),
    path("batches/new/", views.BatchCreateView.as_view(), name="batch_new"),
    path("batches/new/lots/", views.BatchLotOptionsView.as_view(), name="batch_lot_options"),
    path("sessions/", views.SessionListView.as_view(), name="sessions"),
    path("sessions/new/", views.SessionCreateView.as_view(), name="session_new"),
    path("samples/", views.SampleListView.as_view(), name="samples"),
    path("samples/new/", views.SampleCreateView.as_view(), name="sample_new"),
    path("exceptions/", views.ExceptionListView.as_view(), name="exceptions"),
    path("exceptions/lots/<int:pk>/code/", views.LotCodeView.as_view(), name="exception_lot_code"),
    path(
        "exceptions/samples/<int:pk>/link/",
        views.SampleLinkView.as_view(),
        name="exception_sample_link",
    ),
    path(
        "exceptions/lines/<int:pk>/settle/",
        views.LineSettleView.as_view(),
        name="exception_line_settle",
    ),
    path(
        "exceptions/deliveries/<int:pk>/duplicate/",
        views.DuplicateResolveView.as_view(),
        name="exception_duplicate",
    ),
    path(
        "exceptions/meals/<int:pk>/batches/",
        views.MealBatchLinkView.as_view(),
        name="exception_meal_batches",
    ),
    path(
        "exceptions/sessions/<int:pk>/counts/",
        views.SessionCountsView.as_view(),
        name="exception_session_counts",
    ),
]
