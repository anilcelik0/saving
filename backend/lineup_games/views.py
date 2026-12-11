from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import app_permission
from billing.services import coin_balance

from . import catalog, custom_decks, offline, services
from .models import CustomDeck, Run

IsLineupUser = app_permission("lineup")


class StartRunSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=Run.Mode.choices, default=Run.Mode.TIMELINE)
    category = serializers.SlugField(required=False, default="", allow_blank=True,
                                     help_text="Play category (3rd level); with random: the branch to pick from")
    deck = serializers.SlugField(required=False, default="", allow_blank=True,
                                 help_text="No longer playable alone (409 deck_play_removed)")
    random = serializers.BooleanField(required=False, default=False,
                                      help_text="A random play category (below category, or anywhere), paid decks too")
    owned_only = serializers.BooleanField(required=False, default=False,
                                          help_text="With random: only the user's own decks (409 no_owned_decks)")
    attribute = serializers.SlugField(required=False, default="", allow_blank=True,
                                      help_text="With a category / deck: attribute key; empty = a random common one")
    custom_deck = serializers.UUIDField(required=False, allow_null=True, default=None, help_text="Own deck (Plus)")


class MoveSerializer(serializers.Serializer):
    slot = serializers.IntegerField(min_value=0, required=False, help_text="Timeline: gap index (0 = before the first card)")
    guess = serializers.ChoiceField(choices=["higher", "lower"], required=False, help_text="Streak: next card vs open card")


class DailyAttemptSerializer(serializers.Serializer):
    number = serializers.IntegerField(min_value=1, help_text="Puzzle number the order belongs to")
    order = serializers.ListField(child=serializers.CharField(max_length=64), max_length=20,
                                  help_text="Every puzzle card id, lowest value first")


class HomeView(APIView):
    """GET: energy, the runs being played per mode (resume), best streak, timeline wins."""

    permission_classes = [IsLineupUser]

    def get(self, request):
        return Response(services.home_payload(request.user))


class ProfileView(APIView):
    """GET: stats per mode (Timeline wins/best, best streak, daily solved/streak/attempt distribution)."""

    permission_classes = [IsLineupUser]

    def get(self, request):
        return Response(services.profile_payload(request.user))


class RunListView(APIView):
    """
    GET ?mode=: the playing run of that mode (resume) + last finished runs.
    POST {mode, category?, random?, owned_only?, attribute?, custom_deck?}: new run for one energy point; without a category =
    random (409 no_energy, deck_locked, not_play_category, deck_play_removed, no_owned_decks, no_common_attribute, plus_required,
    not_enough_cards).
    """

    permission_classes = [IsLineupUser]

    def get(self, request):
        runs = Run.objects.filter(user=request.user, is_challenge=False).select_related(*services.RUN_RELATED)
        mode = request.query_params.get("mode")
        if mode:
            runs = runs.filter(mode=mode)
        playing = runs.filter(status=Run.Status.PLAYING).first()
        recent = runs.exclude(status=Run.Status.PLAYING)[:10]
        return Response({
            "playing": services.run_payload(playing) if playing else None,
            "recent": [{"id": str(r.pk), "mode": r.mode, "status": r.status, "score": r.score,
                        "attribute": r.attribute_name, "finished_at": r.finished_at} for r in recent],
        })

    def post(self, request):
        data = StartRunSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        run = services.start_run(request.user, v["mode"], v["category"], v["deck"], v["attribute"], v["custom_deck"],
                                 v["random"], v["owned_only"])
        return Response(services.run_payload(run), status=status.HTTP_201_CREATED)


class CatalogView(APIView):
    """GET: the category tree with decks (owned / price), common attributes and the user's records."""

    permission_classes = [IsLineupUser]

    def get(self, request):
        return Response(catalog.payload(request.user))


class OfflinePackView(APIView):
    """GET: owned decks (and Plus own decks) with their values for offline play; ?version=<v> → {"version", "unchanged"};
    always with offline.state (jeton, prices, records)."""

    permission_classes = [IsLineupUser]

    def get(self, request):
        data = offline.pack(request.user)
        if request.query_params.get("version") == data["version"]:
            data = {"version": data["version"], "unchanged": True}
        return Response({**data, **offline.state(request.user)})


class OfflineRunView(APIView):
    """POST: a run played offline ({id, mode, deck, events, play_category, attribute, random | custom_deck}) →
    {"run": the stored run, "coins": balance}. Idempotent on the phone's run id."""

    permission_classes = [IsLineupUser]

    def post(self, request):
        run = offline.upload(request.user, request.data if isinstance(request.data, dict) else {})
        return Response({"run": services.run_payload(run), "coins": coin_balance(request.user),
                         "jokers": services.joker_stock(request.user.pk)})


class CatalogDeckView(APIView):
    """GET: one deck for the store preview: path, attributes, price, owned and its card titles (no values)."""

    permission_classes = [IsLineupUser]

    def get(self, request, slug):
        data = catalog.deck_preview(request.user, slug)
        if data is None:
            raise NotFound("Deste bulunamadı.")
        return Response(data)


class GiftView(APIView):
    """POST: Plus daily jeton gift (409 plus_required / gift_claimed)."""

    permission_classes = [IsLineupUser]

    def post(self, request):
        return Response(services.claim_gift(request.user))


class RunDetailView(APIView):
    permission_classes = [IsLineupUser]

    def get(self, request, pk):
        run = Run.objects.select_related(*services.RUN_RELATED).filter(user=request.user, pk=pk).first()
        if run is None:
            raise NotFound("Tur bulunamadı.", code="run_not_found")
        return Response(services.run_payload(run))


class RunGiveUpView(APIView):
    """POST: end a run stopped by a mistake (no more continues)."""

    permission_classes = [IsLineupUser]

    def post(self, request, pk):
        return Response(services.run_payload(services.give_up(request.user, pk)))


class RunMoveView(APIView):
    """POST {slot} (Timeline: place the current card into a gap) or {guess} (Streak: higher / lower)."""

    permission_classes = [IsLineupUser]

    def post(self, request, pk):
        data = MoveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        slot, guess = data.validated_data.get("slot"), data.validated_data.get("guess")
        run, result = services.play_move(request.user, pk, slot=slot, guess=guess)
        return Response(services.move_payload(run, result, slot=slot, guess=guess))


class DailyView(APIView):
    """
    GET [?number=]: today's puzzle (new one at LINEUP_DAILY_RESET, Istanbul), or a past unlocked one (Plus / jeton), with the user's
    attempts; values, solution and share text once finished.
    """

    permission_classes = [IsLineupUser]

    def get(self, request):
        number = request.query_params.get("number")
        puzzle = services.daily_by_number(request.user, int(number) if number and number.isdigit() else None)
        return Response(services.daily_payload(request.user, puzzle))


class DailyArchiveView(APIView):
    """GET: past puzzles with the user's status and `unlocked` (Plus, or bought with jeton: lineup.archive)."""

    permission_classes = [IsLineupUser]

    def get(self, request):
        return Response({"puzzles": services.daily_archive(request.user)})


class DailyAttemptView(APIView):
    """
    POST {number, order}: one attempt (free, max 5; jeton on a solve of today's puzzle).
    409 daily_expired / daily_over / invalid_order.
    """

    permission_classes = [IsLineupUser]

    def post(self, request):
        data = DailyAttemptSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        play, result, coins = services.submit_daily(request.user, data.validated_data["number"],
                                                    data.validated_data["order"])
        return Response({
            "result": {"marks": list(result.marks), "solved": result.solved, "attempt": len(play.attempts),
                       "coins_earned": coins},
            "daily": services.daily_payload(request.user, play.puzzle, play),
        })


# ---------------------------------------------------------------- own decks (Plus)
class CustomCardSerializer(serializers.Serializer):
    id = serializers.UUIDField(required=False, allow_null=True, help_text="Keep an existing card")
    title = serializers.CharField(max_length=100)
    subtitle = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    value = serializers.CharField(max_length=40, help_text='"1453", "29.05.1453", "12,5"')


class CustomDeckSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60)
    attribute_name = serializers.CharField(max_length=60)
    value_type = serializers.ChoiceField(choices=CustomDeck.ValueType.choices)
    unit = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    lower_label = serializers.CharField(max_length=40)
    higher_label = serializers.CharField(max_length=40)
    cards = CustomCardSerializer(many=True, max_length=custom_decks.MAX_CARDS)


class UsernameSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=30)


class RespondSerializer(serializers.Serializer):
    accept = serializers.BooleanField()


class CustomDeckListView(APIView):
    """GET: own and shared decks. POST: new deck (409 plus_required; 400 cards = unreadable values)."""

    permission_classes = [IsLineupUser]

    def get(self, request):
        return Response(custom_decks.list_payload(request.user))

    def post(self, request):
        data = CustomDeckSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        deck = custom_decks.save(request.user, data.validated_data)
        return Response(custom_decks.detail_payload(request.user, deck.pk), status=status.HTTP_201_CREATED)


class CustomDeckDetailView(APIView):
    """GET: the deck with its cards (owner, or invited: preview). PUT: replace it. DELETE: delete it (owner)."""

    permission_classes = [IsLineupUser]

    def get(self, request, pk):
        return Response(custom_decks.detail_payload(request.user, pk))

    def put(self, request, pk):
        data = CustomDeckSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        custom_decks.save(request.user, data.validated_data, pk)
        return Response(custom_decks.detail_payload(request.user, pk))

    def delete(self, request, pk):
        custom_decks.delete(request.user, pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomDeckInviteView(APIView):
    """POST {username}: invite a Plus player (409 target_not_plus / user_blocked / invite_declined)."""

    permission_classes = [IsLineupUser]

    def post(self, request, pk):
        data = UsernameSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        custom_decks.invite(request.user, pk, data.validated_data["username"])
        return Response(custom_decks.detail_payload(request.user, pk))


class DeckInviteListView(APIView):
    """GET: incoming invites, sent ones, blocked players."""

    permission_classes = [IsLineupUser]

    def get(self, request):
        return Response(custom_decks.invites_payload(request.user))


class DeckInviteDetailView(APIView):
    """POST {accept}: accept or decline (an accepted one can be left). DELETE: the owner takes the access back."""

    permission_classes = [IsLineupUser]

    def post(self, request, pk):
        data = RespondSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        custom_decks.respond(request.user, pk, data.validated_data["accept"])
        return Response(custom_decks.invites_payload(request.user))

    def delete(self, request, pk):
        custom_decks.revoke(request.user, pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class BlockView(APIView):
    """POST {username}: block a player (invites and challenges both ways). DELETE {username}: unblock."""

    permission_classes = [IsLineupUser]

    def post(self, request):
        data = UsernameSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        custom_decks.block(request.user, data.validated_data["username"])
        return Response(custom_decks.invites_payload(request.user))

    def delete(self, request):
        data = UsernameSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        custom_decks.unblock(request.user, data.validated_data["username"])
        return Response(custom_decks.invites_payload(request.user))
