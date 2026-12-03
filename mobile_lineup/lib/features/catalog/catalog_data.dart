import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/providers.dart';
import '../session/session_controller.dart';

/// What a run is narrowed to (`POST runs/` category / deck / attribute / custom_deck). Nothing = mixed play.
class RunScope {
  const RunScope({this.category, this.deck, this.customDeck, this.attribute, this.name = ''});

  /// The scope of a run payload, null for a mixed run ("Yeni tur" plays it again).
  static RunScope? ofRun(Map<String, dynamic> run) => switch (run['scope']) {
        final Map<String, dynamic> s => RunScope(
            category: s['category'] as String?,
            deck: s['deck'] as String?,
            customDeck: s['custom_deck'] as String?,
            attribute: s['attribute'] as String?,
            name: s['name'] as String? ?? '',
          ),
        _ => null,
      };

  final String? category;
  final String? deck;

  /// An own deck (Plus).
  final String? customDeck;

  /// Attribute key; null = the server picks one of the common ones.
  final String? attribute;

  /// Display name.
  final String name;

  Map<String, String> get params =>
      {'category': ?category, 'deck': ?deck, 'custom_deck': ?customDeck, 'attribute': ?attribute};
}

class CatalogAttribute {
  const CatalogAttribute({required this.key, required this.name});

  factory CatalogAttribute.fromJson(Map<String, dynamic> json) =>
      CatalogAttribute(key: json['key'] as String, name: json['name'] as String);

  final String key;
  final String name;
}

List<CatalogAttribute> _attributes(Map<String, dynamic> json) =>
    [for (final a in json['attributes'] as List) CatalogAttribute.fromJson(a as Map<String, dynamic>)];

Map<String, int> _best(Map<String, dynamic> json) => (json['best'] as Map? ?? const {}).cast<String, int>();

/// A deck of 12 cards: owned (bought for good, or free) or locked with its price in jeton.
class CatalogDeck {
  const CatalogDeck({
    required this.slug,
    required this.name,
    required this.cards,
    required this.price,
    required this.owned,
    required this.attributes,
    required this.best,
  });

  factory CatalogDeck.fromJson(Map<String, dynamic> json) => CatalogDeck(
        slug: json['slug'] as String,
        name: json['name'] as String,
        cards: json['cards'] as int,
        price: json['price'] as int,
        owned: json['owned'] as bool,
        attributes: _attributes(json),
        best: _best(json),
      );

  final String slug;
  final String name;
  final int cards;
  final int price;
  final bool owned;
  final List<CatalogAttribute> attributes;

  /// mode -> the user's record on this deck.
  final Map<String, int> best;
}

class CatalogCategory {
  const CatalogCategory({
    required this.slug,
    required this.name,
    required this.emoji,
    required this.decksTotal,
    required this.decksOwned,
    required this.attributes,
    required this.best,
    required this.children,
    required this.decks,
  });

  factory CatalogCategory.fromJson(Map<String, dynamic> json) => CatalogCategory(
        slug: json['slug'] as String,
        name: json['name'] as String,
        emoji: json['emoji'] as String? ?? '',
        decksTotal: json['decks_total'] as int,
        decksOwned: json['decks_owned'] as int,
        attributes: _attributes(json),
        best: _best(json),
        children: [for (final c in json['children'] as List) CatalogCategory.fromJson(c as Map<String, dynamic>)],
        decks: [for (final d in json['decks'] as List) CatalogDeck.fromJson(d as Map<String, dynamic>)],
      );

  final String slug;
  final String name;
  final String emoji;
  final int decksTotal;
  final int decksOwned;

  /// Common to the owned decks below (empty = the category cannot be played as a whole).
  final List<CatalogAttribute> attributes;
  final Map<String, int> best;
  final List<CatalogCategory> children;
  final List<CatalogDeck> decks;
}

/// `GET catalog/`: the category tree.
final catalogProvider = FutureProvider.autoDispose<List<CatalogCategory>>((ref) async {
  ref.watch(currentUserIdProvider);
  final data = await ref.watch(apiClientProvider).get('lineup/games/catalog/');
  return [for (final c in data['categories'] as List) CatalogCategory.fromJson(c as Map<String, dynamic>)];
});
