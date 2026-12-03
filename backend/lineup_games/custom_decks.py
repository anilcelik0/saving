"""
Own decks (Plus): typed cards with one compared value, outside the catalog (no category, no 12 rule). Played by the
owner and by Plus players who accepted an in-app invite (read-only, never shared on, no links). No jeton, records or
challenges come out of them. Reports go through support ("lineup.custom_deck"); a moderator can hide a deck.
"""

import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from rest_framework.exceptions import NotFound, ValidationError

from lineup_cards import importer, values
from notifications.services import notify

from .errors import GameConflict
from .models import CustomCard, CustomDeck, DeckInvite, Run, UserBlock

MIN_CARDS = 4  # below that a game makes no sense
MAX_CARDS = 200  # technical limit; the number of decks is not limited
MAX_DECIMALS = 4
MAX_NUMBER = Decimal(10) ** 15


def _plus(user) -> bool:
    from .services import plus_until

    return plus_until(user) is not None


def require_plus(user) -> None:
    if not _plus(user):
        raise GameConflict("Kendi destelerin Plus'a özel.", code="plus_required")


def _own(user, deck_id) -> CustomDeck:
    deck = CustomDeck.objects.filter(owner=user, pk=deck_id).first()
    if deck is None:
        raise NotFound("Deste bulunamadı.", code="deck_not_found")
    return deck


def accessible(user) -> Q:
    """Decks the user may play: own ones and accepted invites."""
    return Q(owner=user) | Q(invites__user=user, invites__status=DeckInvite.Status.ACCEPTED)


def playable(user, deck_id) -> CustomDeck:
    """The deck for a new run (Plus, access, not hidden, enough cards)."""
    require_plus(user)
    deck = CustomDeck.objects.filter(accessible(user), pk=deck_id).distinct().first()
    if deck is None:
        raise NotFound("Deste bulunamadı.", code="deck_not_found")
    if deck.is_hidden:
        raise GameConflict("Bu deste inceleme nedeniyle kapatıldı.", code="deck_hidden")
    if deck.cards.count() < MIN_CARDS:
        raise GameConflict(f"Oynamak için en az {MIN_CARDS} kart gerekir.", code="not_enough_cards")
    return deck


# ---------------------------------------------------------------- editing
def _parse(value_type: str, raw) -> dict:
    """A typed value ("1453", "29.05.1453", "12,5") as CustomCard fields; ValueError (Turkish) when unclear."""
    if value_type == CustomDeck.ValueType.DATE:
        try:
            year, month, day = importer.parse_date(raw)
        except ValueError:
            raise ValueError(f"“{raw}” tarih olarak anlaşılamadı (ör. 1453, 29.05.1453, MÖ için -1200).") from None
        problems = values.date_problems(year, month, day)
        if problems:
            raise ValueError(" ".join(problems))
        return {"number": None, "year": year, "month": month, "day": day}
    try:
        number = importer.parse_number(raw)
    except (ValueError, ArithmeticError):
        raise ValueError(f"“{raw}” sayı olarak anlaşılamadı (ör. 12 ya da 12,5).") from None
    if not number.is_finite() or abs(number) >= MAX_NUMBER:
        raise ValueError("Sayı çok büyük.")
    if values.decimal_places_of(number) > MAX_DECIMALS:
        raise ValueError(f"En fazla {MAX_DECIMALS} ondalık.")
    return {"number": number, "year": None, "month": None, "day": None}


@transaction.atomic
def save(user, data: dict, deck_id=None) -> CustomDeck:
    """Create, or replace the deck's settings and cards (cards sent with their id keep it, missing ones are deleted)."""
    require_plus(user)
    deck = _own(user, deck_id) if deck_id else CustomDeck(owner=user)
    for key in ("name", "attribute_name", "unit", "lower_label", "higher_label", "value_type"):
        setattr(deck, key, data[key])
    rows, errors = [], []
    for number, card in enumerate(data["cards"], start=1):
        try:
            rows.append((card, _parse(deck.value_type, card["value"])))
        except ValueError as e:
            errors.append(f"{number}. kart ({card['title']}): {e}")
    if errors:
        raise ValidationError({"cards": errors[:10]})
    deck.save()
    stored = {str(c.pk): c for c in deck.cards.all()}
    keep = set()
    for order, (card, value) in enumerate(rows):
        known = stored.get(str(card.get("id") or ""))
        row = known if known is not None and str(known.pk) not in keep else CustomCard(deck=deck)
        row.title, row.subtitle, row.order = card["title"], card.get("subtitle", ""), order
        for key, v in value.items():
            setattr(row, key, v)
        row.save()
        keep.add(str(row.pk))
    deck.cards.exclude(pk__in=keep).delete()
    # a run on the old cards could not go on
    Run.objects.filter(custom_deck=deck, status=Run.Status.PLAYING).update(status=Run.Status.ABANDONED)
    return deck


def delete(user, deck_id) -> None:
    _own(user, deck_id).delete()


# ---------------------------------------------------------------- payloads
def _summary(deck: CustomDeck, user, plus: bool) -> dict:
    cards = deck.cards.count()
    return {
        "id": str(deck.pk), "name": deck.name, "cards": cards, "attribute_name": deck.attribute_name,
        "value_type": deck.value_type, "owner": deck.owner.username, "mine": deck.owner_id == user.pk,
        "hidden": deck.is_hidden, "playable": plus and not deck.is_hidden and cards >= MIN_CARDS,
    }


def list_payload(user) -> dict:
    plus = _plus(user)
    own = CustomDeck.objects.filter(owner=user).select_related("owner")
    shared = (CustomDeck.objects.filter(invites__user=user, invites__status=DeckInvite.Status.ACCEPTED)
              .select_related("owner").distinct())
    return {
        "plus": plus, "min_cards": MIN_CARDS, "max_cards": MAX_CARDS,
        "own": [_summary(d, user, plus) for d in own],
        "shared": [_summary(d, user, plus) for d in shared],
        "invites": DeckInvite.objects.filter(user=user, status=DeckInvite.Status.PENDING).count(),
    }


def detail_payload(user, deck_id) -> dict:
    """The whole deck: for its owner, and for whoever was invited (preview before accepting)."""
    deck = (CustomDeck.objects.filter(Q(owner=user) | Q(invites__user=user, invites__status__in=[
        DeckInvite.Status.PENDING, DeckInvite.Status.ACCEPTED]), pk=deck_id).select_related("owner").distinct().first())
    if deck is None:
        raise NotFound("Deste bulunamadı.", code="deck_not_found")
    mine = deck.invites.filter(user=user).first()
    return {
        **_summary(deck, user, _plus(user)), "unit": deck.unit, "lower_label": deck.lower_label,
        "higher_label": deck.higher_label,
        "card_list": [{"id": str(c.pk), "title": c.title, "subtitle": c.subtitle, "value": c.input_value(),
                       "display": c.display()} for c in deck.cards.all()],
        "my_invite": {"id": str(mine.pk), "status": mine.status} if mine else None,
        "invites": [_invite_row(i) for i in deck.invites.select_related("user", "deck__owner")]
        if deck.owner_id == user.pk else [],
    }


# ---------------------------------------------------------------- invites
def _invite_row(invite: DeckInvite) -> dict:
    return {"id": str(invite.pk), "deck": str(invite.deck_id), "name": invite.deck.name,
            "owner": invite.deck.owner.username, "username": invite.user.username, "status": invite.status,
            "cards": invite.deck.cards.count(), "attribute_name": invite.deck.attribute_name,
            "created_at": invite.created_at.isoformat()}


def blocked(a, b) -> bool:
    """One of the two blocked the other."""
    return UserBlock.objects.filter(Q(user=a, blocked=b) | Q(user=b, blocked=a)).exists()


def _player(user, username: str):
    target = get_user_model().objects.filter(app_id=user.app_id, username=(username or "").strip().lower(),
                                             is_active=True).first()
    if target is None:
        raise NotFound("Bu kullanıcı adıyla bir oyuncu yok.", code="user_not_found")
    return target


@transaction.atomic
def invite(user, deck_id, username: str) -> DeckInvite:
    require_plus(user)
    deck = _own(user, deck_id)
    target = _player(user, username)
    if target.pk == user.pk:
        raise GameConflict("Kendini davet edemezsin.", code="own_deck")
    if deck.is_hidden or deck.cards.count() < MIN_CARDS:
        raise GameConflict(f"Davet için destede en az {MIN_CARDS} kart olmalı.", code="not_enough_cards")
    if blocked(user, target):
        raise GameConflict("Bu oyuncu davet edilemiyor.", code="user_blocked")
    if not _plus(target):
        raise GameConflict("Deste yalnızca Plus oyuncusuyla paylaşılabilir.", code="target_not_plus")
    row, created = DeckInvite.objects.select_for_update().get_or_create(deck=deck, user=target)
    if not created:
        if row.status == DeckInvite.Status.DECLINED:
            raise GameConflict("Bu oyuncu daveti reddetti.", code="invite_declined")
        if row.status == DeckInvite.Status.REVOKED:
            row.status = DeckInvite.Status.PENDING
            row.save(update_fields=["status", "updated_at"])
            created = True
    if created:
        notify(target, "Deste daveti", f"{user.username} seninle bir deste paylaştı: {deck.name}",
               data={"type": "deck_invite", "id": str(row.pk)})
    return row


def invites_payload(user) -> dict:
    base = DeckInvite.objects.select_related("deck__owner", "user")
    return {
        "incoming": [_invite_row(i) for i in base.filter(user=user, status=DeckInvite.Status.PENDING)],
        "sent": [_invite_row(i) for i in base.filter(deck__owner=user).exclude(status=DeckInvite.Status.REVOKED)[:50]],
        "blocked": list(UserBlock.objects.filter(user=user).values_list("blocked__username", flat=True)),
    }


@transaction.atomic
def respond(user, invite_id, accept: bool) -> DeckInvite:
    """Accept or decline; declining an accepted invite leaves the deck."""
    row = (DeckInvite.objects.select_for_update(of=("self",)).select_related("deck__owner", "user")
           .filter(user=user, pk=invite_id).first())
    if row is None or row.status == DeckInvite.Status.REVOKED:
        raise NotFound("Davet bulunamadı.", code="invite_not_found")
    if accept:
        require_plus(user)
        if row.status == DeckInvite.Status.DECLINED:
            raise GameConflict("Bu daveti reddettin.", code="invite_declined")
    row.status = DeckInvite.Status.ACCEPTED if accept else DeckInvite.Status.DECLINED
    row.save(update_fields=["status", "updated_at"])
    return row


def revoke(user, invite_id) -> None:
    """The owner takes the access back."""
    if not DeckInvite.objects.filter(pk=invite_id, deck__owner=user).update(status=DeckInvite.Status.REVOKED):
        raise NotFound("Davet bulunamadı.", code="invite_not_found")


@transaction.atomic
def block(user, username: str) -> None:
    """No more invites or challenges between the two; shared decks are closed both ways."""
    target = _player(user, username)
    if target.pk == user.pk:
        raise GameConflict("Kendini engelleyemezsin.", code="own_block")
    UserBlock.objects.get_or_create(user=user, blocked=target)
    DeckInvite.objects.filter(deck__owner=target, user=user).update(status=DeckInvite.Status.DECLINED)
    DeckInvite.objects.filter(deck__owner=user, user=target).update(status=DeckInvite.Status.REVOKED)


def unblock(user, username: str) -> None:
    UserBlock.objects.filter(user=user, blocked__username=(username or "").strip().lower(),
                             blocked__app_id=user.app_id).delete()


def deck_snapshot(user, object_id: str):
    """support.registry provider "lineup.custom_deck": for its owner and whoever was invited."""
    try:
        pk = uuid.UUID(str(object_id))
    except ValueError:
        return None
    deck = (CustomDeck.objects.filter(Q(owner=user) | Q(invites__user=user), pk=pk)
            .select_related("owner").distinct().first())
    if deck is None:
        return None
    return {"name": deck.name, "owner": deck.owner.username, "attribute": deck.attribute_name, "hidden": deck.is_hidden,
            "cards": [f"{c.title} ({c.subtitle}): {c.display()}" for c in deck.cards.all()]}
