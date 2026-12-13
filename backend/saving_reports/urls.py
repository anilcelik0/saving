from django.urls import path

from .views import (
    AssistantView, CategoryBreakdownView, CategoryTransactionsView, SummaryPdfLinkView, SummaryPdfView, TrendView,
    WealthView,
)

urlpatterns = [
    path("categories/", CategoryBreakdownView.as_view(), name="report-categories"),
    path("categories/transactions/", CategoryTransactionsView.as_view(), name="report-category-transactions"),
    path("trend/", TrendView.as_view(), name="report-trend"),
    path("wealth/", WealthView.as_view(), name="report-wealth"),
    path("assistant/", AssistantView.as_view(), name="report-assistant"),
    path("summary-pdf/link/", SummaryPdfLinkView.as_view(), name="report-summary-pdf-link"),
    path("summary-pdf/", SummaryPdfView.as_view(), name="report-summary-pdf"),
]
