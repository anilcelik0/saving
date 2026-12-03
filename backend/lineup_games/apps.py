from django.apps import AppConfig


class LineupGamesConfig(AppConfig):
    name = "lineup_games"
    verbose_name = "Line Up · Oyunlar"

    def ready(self):
        from .rewards import register

        # rewarded ads (shared billing app): +1 energy, a continue (max 3 per run)
        register()

        from support.registry import register_related_provider

        from .custom_decks import deck_snapshot

        # reporting an own deck someone shared
        register_related_provider("lineup.custom_deck", deck_snapshot)
