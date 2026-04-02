from django.urls import path

from . import views

app_name = "estimator"

urlpatterns = [
    path("", views.DashboardView.as_view(), name="dashboard"),
    path("new/", views.EstimateCreateView.as_view(), name="create"),
    path("<int:pk>/", views.EstimateDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.EstimateUpdateView.as_view(), name="edit"),
    path("<int:pk>/delete/", views.EstimateDeleteView.as_view(), name="delete"),
    path("<int:pk>/duplicate/", views.DuplicateEstimateView.as_view(), name="duplicate"),
    path("<int:pk>/pdf/", views.EstimatePdfView.as_view(), name="pdf"),
    path("<int:pk>/email-pdf/", views.EstimateEmailPdfView.as_view(), name="email_pdf"),
    path("api/preview/", views.EstimatePreviewApiView.as_view(), name="api_preview"),
]
