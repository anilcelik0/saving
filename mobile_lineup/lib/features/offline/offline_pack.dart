import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../billing/coins_data.dart';


/// One card value of the pack: display text, display order and what the rules compare.
class PackValue {
  const PackValue({required this.display, required this.sort, this.number, this.year, this.month, this.day});

  factory PackValue.fromJson(Map<String, dynamic> json) => PackValue(
        display: json['v'] as String,
        sort: (json['s'] as num).toDouble(),
        number: json['n'] == null ? null : double.tryParse(json['n'] as String),
        year: json['y'] as int?,
        month: json['m'] as int?,
        day: json['d'] as int?,
      );

  final String display;
  final double sort;
  final double? number;
  final int? year;
  final int? month;
  final int? day;

  bool get isDate => year != null;

  /// (year,), (year, month) or (year, month, day): the length is the precision.
  List<int> get dateParts => [year!, ?month, if (month != null) ?day];
}

/// -1 / 0 / 1, as the server's engine: dates at the coarser precision of the two (2001 == 3 May 2001), numbers exact.
int compareValues(PackValue a, PackValue b) {
  if (a.isDate) {
    final pa = a.dateParts, pb = b.dateParts;
    final n = pa.length < pb.length ? pa.length : pb.length;
    for (var i = 0; i < n; i++) {
      if (pa[i] != pb[i]) return pa[i] < pb[i] ? -1 : 1;
    }
    return 0;
  }
  return a.number!.compareTo(b.number!).sign;
}

class PackCard {
  const PackCard({
    required this.id,
    required this.title,
    required this.subtitle,
    required this.emoji,
    required this.type,
    required this.details,
    required this.subject,
    required this.values,
  });

  final String id;
  final String title;
  final String subtitle;
  final String emoji;
  final String type;
  final List<String> details;
  final String subject;

  /// attribute key -> value ('' for an own deck's single value).
  final Map<String, PackValue> values;

  /// As the server's card payload; [value] only for a revealed card.
  Map<String, dynamic> toJson({PackValue? value}) => {
        'id': id,
        'title': title,
        'subtitle': subtitle,
        'emoji': emoji,
        'type': type,
        'details': details,
        if (value != null) ...{'value': value.display, 'sort': value.sort},
      };
}

class PackAttribute {
  const PackAttribute({required this.key, required this.name, required this.unit, required this.lower, required this.higher});

  factory PackAttribute.fromJson(String key, Map<String, dynamic> json) => PackAttribute(
        key: key,
        name: json['name'] as String,
        unit: json['unit'] as String? ?? '',
        lower: json['lower_label'] as String,
        higher: json['higher_label'] as String,
      );

  final String key;
  final String name;
  final String unit;
  final String lower;
  final String higher;

  Map<String, dynamic> toJson() =>
      {'key': key, 'name': name, 'unit': unit, 'lower_label': lower, 'higher_label': higher};
}

class PackDeck {
  const PackDeck({required this.slug, required this.name, required this.playCategory, required this.attributes, required this.cards});

  final String slug;
  final String name;
  final String playCategory;
  final List<String> attributes;
  final List<PackCard> cards;
}

class PackPlayCategory {
  const PackPlayCategory({required this.slug, required this.name, required this.main});

  final String slug;

  /// "Tarih › Osmanlı"
  final String name;
  final String main;
}

/// A Plus own deck (or one shared by an accepted invite): one value per card.
class PackOwnDeck {
  const PackOwnDeck({required this.id, required this.name, required this.mine, required this.attribute, required this.cards});

  final String id;
  final String name;
  final bool mine;
  final PackAttribute attribute;
  final List<PackCard> cards;
}

/// Everything the user can play offline (`GET lineup/games/offline/`), kept on the device per user.
class OfflinePack {
  OfflinePack({
    required this.version,
    required this.decks,
    required this.playCategories,
    required this.attributes,
    required this.ownDecks,
    this.coins = 0,
    this.jokers = JokerStock.none,
    this.prices = const {},
    this.records = const {},
  });

  factory OfflinePack.fromJson(Map<String, dynamic> json) {
    PackCard card(Map<String, dynamic> c, Map<String, PackValue> values) => PackCard(
          id: c['id'] as String,
          title: c['title'] as String,
          subtitle: c['subtitle'] as String? ?? '',
          emoji: c['emoji'] as String? ?? '',
          type: c['type'] as String? ?? '',
          details: [for (final d in c['details'] as List? ?? const []) d as String],
          subject: c['subject'] as String? ?? '',
          values: values,
        );
    return OfflinePack(
      version: json['version'] as String,
      coins: json['coins'] as int? ?? 0,
      jokers: JokerStock.fromJson(json['jokers']),
      prices: (json['prices'] as Map? ?? const {}).cast<String, int>(),
      records: {
        for (final e in (json['records'] as Map? ?? const {}).entries)
          e.key as String: (e.value as Map).cast<String, int>(),
      },
      decks: [
        for (final d in json['decks'] as List)
          PackDeck(
            slug: d['slug'] as String,
            name: d['name'] as String,
            playCategory: d['play_category'] as String,
            attributes: [for (final a in d['attributes'] as List) a as String],
            cards: [
              for (final c in d['cards'] as List)
                card(c as Map<String, dynamic>, {
                  for (final e in (c['values'] as Map).entries)
                    e.key as String: PackValue.fromJson(e.value as Map<String, dynamic>),
                }),
            ],
          ),
      ],
      playCategories: [
        for (final p in json['play_categories'] as List)
          PackPlayCategory(slug: p['slug'] as String, name: p['name'] as String, main: p['main'] as String),
      ],
      attributes: {
        for (final e in (json['attributes'] as Map).entries)
          e.key as String: PackAttribute.fromJson(e.key as String, e.value as Map<String, dynamic>),
      },
      ownDecks: [
        for (final d in json['own_decks'] as List)
          PackOwnDeck(
            id: d['id'] as String,
            name: d['name'] as String,
            mine: d['mine'] as bool? ?? true,
            attribute: PackAttribute.fromJson('', d['attribute'] as Map<String, dynamic>),
            cards: [
              for (final c in d['cards'] as List)
                card(c as Map<String, dynamic>, {'': PackValue.fromJson(c['value'] as Map<String, dynamic>)}),
            ],
          ),
      ],
    );
  }

  final String version;

  /// Jeton balance when the pack was fetched (offline spends are taken off it on the device).
  int coins;

  /// Jokers held when the pack was fetched (offline uses are taken off it on the device, before jeton).
  JokerStock jokers;

  /// Offline jeton uses: joker / swap / continue -> price.
  final Map<String, int> prices;

  /// Play category slug -> {mode: best score} (records of runs played there, random ones included).
  final Map<String, Map<String, int>> records;
  final List<PackDeck> decks;
  final List<PackPlayCategory> playCategories;
  final Map<String, PackAttribute> attributes;
  final List<PackOwnDeck> ownDecks;

  bool get isEmpty => decks.isEmpty && ownDecks.isEmpty;

  List<PackDeck> decksOf(String playCategory) => [for (final d in decks) if (d.playCategory == playCategory) d];

  /// Attributes every deck of the play category can be played with.
  List<PackAttribute> commonAttributes(String playCategory) {
    final decks = decksOf(playCategory);
    if (decks.isEmpty) return const [];
    final keys = decks.map((d) => d.attributes.toSet()).reduce((a, b) => a.intersection(b));
    return [for (final k in decks.first.attributes) if (keys.contains(k) && attributes[k] != null) attributes[k]!];
  }
}

/// The stored pack and the offline runs not uploaded yet, per user, in the encrypted store (Android keystore): the
/// pack holds card values before the move, the runs hold jeton spends.
class OfflineStore {
  static const _storage = FlutterSecureStorage();
  static const _pack = 'offline_pack_';
  static const _runs = 'offline_runs_';
  static const _lastUser = 'offline_pack_user';

  static Future<Map<String, dynamic>?> loadJson(String userId) async {
    final raw = await _storage.read(key: '$_pack$userId');
    if (raw == null) return null;
    try {
      return jsonDecode(raw) as Map<String, dynamic>;
    } on Object {
      return null;
    }
  }

  static Future<OfflinePack?> load(String userId) async {
    final json = await loadJson(userId);
    if (json == null) return null;
    try {
      return OfflinePack.fromJson(json);
    } on Object {
      return null; // an older shape: the next sync replaces it
    }
  }

  static Future<String?> lastUser() => _storage.read(key: _lastUser);

  static Future<void> save(String userId, Map<String, dynamic> json) async {
    await _storage.write(key: '$_pack$userId', value: jsonEncode(json));
    await _storage.write(key: _lastUser, value: userId);
    (await SharedPreferences.getInstance()).remove('$_pack$userId'); // plain copy of the first version
  }

  static Future<List<Map<String, dynamic>>> loadRuns(String userId) async {
    final raw = await _storage.read(key: '$_runs$userId');
    if (raw == null) return const [];
    try {
      return (jsonDecode(raw) as List).cast<Map<String, dynamic>>();
    } on Object {
      return const [];
    }
  }

  static Future<void> saveRuns(String userId, List<Map<String, dynamic>> runs) =>
      _storage.write(key: '$_runs$userId', value: jsonEncode(runs));
}
