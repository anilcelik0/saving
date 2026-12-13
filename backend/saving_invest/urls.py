from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AssetViewSet, DepositViewSet, FundEntryViewSet, FundViewSet, ManualEntryViewSet, ManualInvestmentViewSet,
    PortfolioView, TradeViewSet,
)

router = DefaultRouter()
router.register("assets", AssetViewSet, basename="asset")
router.register("trades", TradeViewSet, basename="trade")
router.register("deposits", DepositViewSet, basename="deposit")
router.register("manual", ManualInvestmentViewSet, basename="manual-investment")
router.register("manual-entries", ManualEntryViewSet, basename="manual-entry")
router.register("funds", FundViewSet, basename="fund")
router.register("fund-entries", FundEntryViewSet, basename="fund-entry")

urlpatterns = [
    path("portfolio/", PortfolioView.as_view(), name="invest-portfolio"),
    *router.urls,
]
