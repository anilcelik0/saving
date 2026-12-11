from django.urls import path

from .views import (
    BlockView, CatalogDeckView, CatalogView, OfflinePackView, OfflineRunView, CustomDeckDetailView, CustomDeckInviteView, CustomDeckListView, DailyArchiveView,
    DailyAttemptView, DailyView, DeckInviteDetailView, DeckInviteListView, GiftView, HomeView, ProfileView,
    RunDetailView, RunGiveUpView, RunListView, RunMoveView,
)

app_name = "lineup_games"

urlpatterns = [
    path("home/", HomeView.as_view(), name="home"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("catalog/", CatalogView.as_view(), name="catalog"),
    path("offline/", OfflinePackView.as_view(), name="offline-pack"),
    path("offline/runs/", OfflineRunView.as_view(), name="offline-runs"),
    path("catalog/decks/<slug:slug>/", CatalogDeckView.as_view(), name="catalog-deck"),
    path("gift/", GiftView.as_view(), name="gift"),
    path("daily/", DailyView.as_view(), name="daily"),
    path("daily/attempts/", DailyAttemptView.as_view(), name="daily-attempts"),
    path("daily/archive/", DailyArchiveView.as_view(), name="daily-archive"),
    path("runs/", RunListView.as_view(), name="runs"),
    path("runs/<uuid:pk>/", RunDetailView.as_view(), name="run-detail"),
    path("runs/<uuid:pk>/moves/", RunMoveView.as_view(), name="run-moves"),
    path("runs/<uuid:pk>/give-up/", RunGiveUpView.as_view(), name="run-give-up"),
    path("decks/", CustomDeckListView.as_view(), name="custom-decks"),
    path("decks/<uuid:pk>/", CustomDeckDetailView.as_view(), name="custom-deck-detail"),
    path("decks/<uuid:pk>/invites/", CustomDeckInviteView.as_view(), name="custom-deck-invite"),
    path("deck-invites/", DeckInviteListView.as_view(), name="deck-invites"),
    path("deck-invites/<uuid:pk>/", DeckInviteDetailView.as_view(), name="deck-invite-detail"),
    path("blocks/", BlockView.as_view(), name="blocks"),
]
