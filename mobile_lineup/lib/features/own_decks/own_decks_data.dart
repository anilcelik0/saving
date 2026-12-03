import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../session/session_controller.dart';

/// A Plus player's own deck, or one shared by an accepted invite (read-only).
class OwnDeck {
  const OwnDeck({
    required this.id,
    required this.name,
    required this.cards,
    required this.attributeName,
    required this.valueType,
    required this.owner,
    required this.mine,
    required this.hidden,
    required this.playable,
  });

  factory OwnDeck.fromJson(Map<String, dynamic> json) => OwnDeck(
        id: json['id'] as String,
        name: json['name'] as String,
        cards: json['cards'] as int,
        attributeName: json['attribute_name'] as String,
        valueType: json['value_type'] as String,
        owner: json['owner'] as String,
        mine: json['mine'] as bool,
        hidden: json['hidden'] as bool,
        playable: json['playable'] as bool,
      );

  final String id;
  final String name;
  final int cards;
  final String attributeName;

  /// number | date
  final String valueType;
  final String owner;
  final bool mine;

  /// Closed by a moderator.
  final bool hidden;

  /// Plus is active, the deck is not hidden and has enough cards.
  final bool playable;
}

class OwnDeckList {
  const OwnDeckList({
    required this.plus,
    required this.minCards,
    required this.maxCards,
    required this.own,
    required this.shared,
    required this.invites,
  });

  factory OwnDeckList.fromJson(Map<String, dynamic> json) {
    List<OwnDeck> decks(String key) =>
        [for (final d in json[key] as List) OwnDeck.fromJson(d as Map<String, dynamic>)];
    return OwnDeckList(
      plus: json['plus'] as bool,
      minCards: json['min_cards'] as int,
      maxCards: json['max_cards'] as int,
      own: decks('own'),
      shared: decks('shared'),
      invites: json['invites'] as int,
    );
  }

  final bool plus;
  final int minCards;
  final int maxCards;
  final List<OwnDeck> own;
  final List<OwnDeck> shared;

  /// Invites waiting for an answer.
  final int invites;
}

class OwnCard {
  const OwnCard({required this.id, required this.title, required this.subtitle, required this.value, required this.display});

  factory OwnCard.fromJson(Map<String, dynamic> json) => OwnCard(
        id: json['id'] as String,
        title: json['title'] as String,
        subtitle: json['subtitle'] as String? ?? '',
        value: json['value'] as String,
        display: json['display'] as String,
      );

  final String id;
  final String title;
  final String subtitle;

  /// As typed ("1453", "12,5").
  final String value;

  /// As shown in the game.
  final String display;
}

class DeckInvite {
  const DeckInvite({
    required this.id,
    required this.deckId,
    required this.name,
    required this.owner,
    required this.username,
    required this.status,
    required this.cards,
    required this.attributeName,
  });

  factory DeckInvite.fromJson(Map<String, dynamic> json) => DeckInvite(
        id: json['id'] as String,
        deckId: json['deck'] as String,
        name: json['name'] as String,
        owner: json['owner'] as String,
        username: json['username'] as String,
        status: json['status'] as String,
        cards: json['cards'] as int,
        attributeName: json['attribute_name'] as String,
      );

  final String id;
  final String deckId;
  final String name;
  final String owner;

  /// Who was invited.
  final String username;

  /// pending | accepted | declined | revoked
  final String status;
  final int cards;
  final String attributeName;

  String get statusText => switch (status) {
        'accepted' => 'kabul etti',
        'declined' => 'reddetti',
        'revoked' => 'geri alındı',
        _ => 'bekliyor',
      };
}

/// The whole deck: for its owner, and as a preview for whoever was invited.
class OwnDeckDetail {
  const OwnDeckDetail({
    required this.deck,
    required this.unit,
    required this.lowerLabel,
    required this.higherLabel,
    required this.cards,
    required this.invites,
    this.myInviteId,
    this.myInviteStatus,
  });

  factory OwnDeckDetail.fromJson(Map<String, dynamic> json) => OwnDeckDetail(
        deck: OwnDeck.fromJson(json),
        unit: json['unit'] as String? ?? '',
        lowerLabel: json['lower_label'] as String,
        higherLabel: json['higher_label'] as String,
        cards: [for (final c in json['card_list'] as List) OwnCard.fromJson(c as Map<String, dynamic>)],
        invites: [for (final i in json['invites'] as List) DeckInvite.fromJson(i as Map<String, dynamic>)],
        myInviteId: (json['my_invite'] as Map?)?['id'] as String?,
        myInviteStatus: (json['my_invite'] as Map?)?['status'] as String?,
      );

  final OwnDeck deck;
  final String unit;
  final String lowerLabel;
  final String higherLabel;
  final List<OwnCard> cards;

  /// Owner only.
  final List<DeckInvite> invites;

  /// Someone else's deck: the viewer's own invite (pending | accepted).
  final String? myInviteId;
  final String? myInviteStatus;
}

class DeckInvites {
  const DeckInvites({required this.incoming, required this.sent, required this.blocked});

  factory DeckInvites.fromJson(Map<String, dynamic> json) {
    List<DeckInvite> rows(String key) =>
        [for (final i in json[key] as List) DeckInvite.fromJson(i as Map<String, dynamic>)];
    return DeckInvites(
      incoming: rows('incoming'),
      sent: rows('sent'),
      blocked: [for (final b in json['blocked'] as List) b as String],
    );
  }

  final List<DeckInvite> incoming;
  final List<DeckInvite> sent;

  /// Usernames.
  final List<String> blocked;
}

final ownDecksApiProvider = Provider<OwnDecksApi>((ref) => OwnDecksApi(ref.watch(apiClientProvider)));

/// `/api/v1/lineup/games/decks/`, `deck-invites/`, `blocks/`
class OwnDecksApi {
  OwnDecksApi(this._api);

  static const _base = 'lineup/games';
  final ApiClient _api;

  Future<OwnDeckList> list() async =>
      OwnDeckList.fromJson(await _api.get('$_base/decks/') as Map<String, dynamic>);

  Future<OwnDeckDetail> get(String id) async =>
      OwnDeckDetail.fromJson(await _api.get('$_base/decks/$id/') as Map<String, dynamic>);

  /// [id] null = a new deck.
  Future<OwnDeckDetail> save(String? id, Map<String, Object?> data) async => OwnDeckDetail.fromJson(
      await (id == null ? _api.post('$_base/decks/', data: data) : _api.put('$_base/decks/$id/', data: data))
          as Map<String, dynamic>);

  Future<void> delete(String id) => _api.delete('$_base/decks/$id/');

  Future<void> invite(String id, String username) =>
      _api.post('$_base/decks/$id/invites/', data: {'username': username});

  Future<DeckInvites> invites() async =>
      DeckInvites.fromJson(await _api.get('$_base/deck-invites/') as Map<String, dynamic>);

  Future<void> respond(String inviteId, {required bool accept}) =>
      _api.post('$_base/deck-invites/$inviteId/', data: {'accept': accept});

  /// The owner takes the access back.
  Future<void> revoke(String inviteId) => _api.delete('$_base/deck-invites/$inviteId/');

  Future<void> block(String username) => _api.post('$_base/blocks/', data: {'username': username});

  Future<void> unblock(String username) => _api.delete('$_base/blocks/', data: {'username': username});
}

final ownDecksProvider = FutureProvider.autoDispose<OwnDeckList>((ref) {
  ref.watch(currentUserIdProvider);
  return ref.watch(ownDecksApiProvider).list();
});

final ownDeckProvider = FutureProvider.autoDispose.family<OwnDeckDetail, String>((ref, id) {
  ref.watch(currentUserIdProvider);
  return ref.watch(ownDecksApiProvider).get(id);
});

final deckInvitesProvider = FutureProvider.autoDispose<DeckInvites>((ref) {
  ref.watch(currentUserIdProvider);
  return ref.watch(ownDecksApiProvider).invites();
});
