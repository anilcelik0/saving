from django.urls import path
from rest_framework.routers import DefaultRouter

from . import capture_views, views, worker_views

app_name = "saving_budget"

router = DefaultRouter()
router.register("categories", views.CategoryViewSet)
router.register("accounts", views.AccountViewSet)
router.register("transactions", views.TransactionViewSet)
router.register("statements", views.StatementImportViewSet)
router.register("statement-lines", views.StatementLineViewSet)
router.register("category-rules", views.MerchantCategoryRuleViewSet)
router.register("series", views.SeriesViewSet)

urlpatterns = [
    path("summary/", views.SummaryView.as_view(), name="summary"),
    path("plan/", views.PlanView.as_view(), name="plan"),
    path("capture/", capture_views.CaptureView.as_view(), name="capture"),
    path("capture/<uuid:pk>/", capture_views.CaptureDetailView.as_view(), name="capture-detail"),
    path("activity/", views.ActivityView.as_view(), name="activity"),
    path("activity/upcoming/", views.ActivityUpcomingView.as_view(), name="activity-upcoming"),
    path("worker/next/", worker_views.NextJobView.as_view(), name="worker-next"),
    path("worker/<uuid:job_id>/result/", worker_views.JobResultView.as_view(), name="worker-result"),
    *router.urls,
]
