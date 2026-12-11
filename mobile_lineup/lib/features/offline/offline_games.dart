import 'dart:math';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../catalog/catalog_data.dart';
import 'offline_pack.dart';

/// Offline runs: the server's Timeline / Streak rules (lineup_games/engine) played on the device from the offline
/// pack, answering with the same JSON as the runs endpoints so the game screens work unchanged. Offline runs never
/// count: no record, challenge, jeton, joker, continue or energy (CLAUDE.md rule 8 exception, decided 2026-12-11).
/// Runs live in memory only; their ids start with [prefix].
class OfflineGames {
  static const prefix = 'off-';
  static const target = 9; // timeline line: 1 start + 8 placed
  static const deckSize = 12; // catalog runs, as online (3 spares stay unused offline: no swap)
  static const streakMax = 60;
  static const streakHistory = 8;

  final _runs = <String, _Run>{};
  final _random = Random();
  OfflinePack? pack;

  static bool isOffline(String? runId) => runId != null && runId.startsWith(prefix);

  /// The run being played in [mode], if any (newest).
  Map<String, dynamic>? playing(String mode) {
    final runs = _runs.values.where((r) => r.mode == mode && r.status == 'playing').toList();
    return runs.isEmpty ? null : runs.last.toJson();
  }

  Map<String, dynamic> get(String id) => _run(id).toJson();

  _Run _run(String id) => _runs[id] ?? (throw ApiException('Bu tur artık yok.', code: 'run_not_found'));

  /// [scope]: an offline scope (play category or own deck; `random` = any play category of the pack).
  Map<String, dynamic> start(String mode, RunScope scope) {
    final pack = this.pack;
    if (pack == null || pack.isEmpty) throw ApiException('Çevrimdışı oynanacak deste yok.', code: 'no_offline_pack');
    final id = '$prefix${DateTime.now().microsecondsSinceEpoch}';
    final _Run run;
    if (scope.customDeck != null) {
      final deck = pack.ownDecks.where((d) => d.id == scope.customDeck).firstOrNull ??
          (throw ApiException('Bu deste cihazda yok.', code: 'deck_not_found'));
      final cards = [...deck.cards]..shuffle(_random);
      run = _Run(
        id: id,
        mode: mode,
        attribute: deck.attribute,
        valueKey: '',
        scope: {'custom_deck': deck.id, 'name': deck.name, 'offline': true},
        deck: mode == 'streak' ? cards.take(streakMax).toList() : cards,
        sections: mode == 'streak' ? const [] : _splitSections(cards.length),
        keepAll: true,
      );
    } else {
      var category = scope.category;
      if (scope.random || category == null) {
        final choices = [for (final p in pack.playCategories) if (pack.commonAttributes(p.slug).isNotEmpty) p.slug];
        if (choices.isEmpty) throw ApiException('Çevrimdışı oynanacak deste yok.', code: 'no_offline_pack');
        category = choices[_random.nextInt(choices.length)];
      }
      final attributes = pack.commonAttributes(category);
      if (attributes.isEmpty) throw ApiException('Bu destelerin ortak parametresi yok.', code: 'no_common_attribute');
      final attribute = attributes.where((a) => a.key == scope.attribute).firstOrNull ??
          attributes[_random.nextInt(attributes.length)];
      final decks = pack.decksOf(category);
      final cards = mode == 'streak'
          ? ([for (final d in decks) ...d.cards.where((c) => c.values.containsKey(attribute.key))]..shuffle(_random))
              .take(streakMax)
              .toList()
          : _allocate(decks, attribute.key, deckSize);
      if (cards.length < 2) throw ApiException('Oynamak için yeterli kart yok.', code: 'not_enough_cards');
      final name = pack.playCategories.firstWhere((p) => p.slug == category).name;
      run = _Run(
        id: id,
        mode: mode,
        attribute: attribute,
        valueKey: attribute.key,
        scope: {
          'category': scope.random ? null : category,
          'random': scope.random,
          'attribute': scope.random ? null : attribute.key,
          'name': name,
          'offline': true,
        },
        deck: cards,
        sections: mode == 'streak' ? const [] : [min(target, cards.length)],
        keepAll: true,
      );
    }
    for (final r in _runs.values.where((r) => r.mode == mode && r.status == 'playing')) {
      r.status = 'abandoned';
    }
    _runs[id] = run;
    return run.toJson();
  }

  /// Cards spread evenly over the decks (shuffled), one per subject.
  List<PackCard> _allocate(List<PackDeck> decks, String key, int count) {
    final pools = [
      for (final d in [...decks]..shuffle(_random)) [...d.cards.where((c) => c.values.containsKey(key))]..shuffle(_random),
    ];
    final picked = <PackCard>[];
    final subjects = <String>{};
    while (picked.length < count && pools.any((p) => p.isNotEmpty)) {
      for (final pool in pools) {
        while (pool.isNotEmpty) {
          final card = pool.removeLast();
          if (card.subject.isNotEmpty && !subjects.add(card.subject)) continue;
          picked.add(card);
          break;
        }
        if (picked.length >= count) break;
      }
    }
    return picked..shuffle(_random);
  }

  /// Nearly equal sections of at most 9 cards (25 -> 9, 8, 8).
  static List<int> _splitSections(int cards) {
    final count = max(1, (cards / target).ceil());
    final base = cards ~/ count, extra = cards % count;
    return [for (var i = 0; i < count; i++) base + (i < extra ? 1 : 0)];
  }

  Map<String, dynamic> giveUp(String id) {
    final run = _run(id);
    if (run.status == 'playing') run.status = 'finished';
    return run.toJson();
  }

  /// Timeline move: [slot] = gap index (0 = before the lowest card).
  Map<String, dynamic> place(String id, int slot) {
    final run = _run(id);
    final card = run.current ?? (throw ApiException('Tur bitti.', code: 'run_over'));
    final slots = _validSlots(run, card);
    final correct = slots.contains(slot);
    run.next++;
    run.played.add((card, correct));
    if (correct) {
      run.line.insert(slot, card);
      run.score++;
      if (run.line.length >= run.sections[run.section]) {
        if (run.section + 1 == run.sections.length) {
          run.status = 'won';
        } else {
          run.section++;
          run.line
            ..clear()
            ..add(run.deck[run.next]);
          run.next++;
        }
      } else if (run.next >= run.deck.length) {
        run.status = 'finished';
      }
    } else {
      run.status = 'lost';
      run.missed = card;
    }
    return {
      'result': {'correct': correct, 'slot': slot, 'valid_slots': slots, 'card': run.cardJson(card, revealed: true)},
      'run': run.toJson(),
    };
  }

  List<int> _validSlots(_Run run, PackCard card) {
    final v = run.value(card);
    final line = [for (final c in run.line) run.value(c)];
    return [
      for (var i = 0; i <= line.length; i++)
        if ((i == 0 || compareValues(line[i - 1], v) <= 0) && (i == line.length || compareValues(v, line[i]) <= 0)) i,
    ];
  }

  /// Streak guess: `higher` or `lower`; equal values accept either.
  Map<String, dynamic> guess(String id, String guess) {
    final run = _run(id);
    final card = run.current ?? (throw ApiException('Tur bitti.', code: 'run_over'));
    final order = compareValues(run.value(card), run.value(run.deck[run.open]));
    final relation = order == 0 ? 'equal' : (order > 0 ? 'higher' : 'lower');
    final correct = relation == 'equal' || relation == guess;
    run.played.add((card, correct));
    run.open = run.next;
    run.next++;
    if (correct) run.score++;
    run.status = !correct ? 'lost' : (run.next >= run.deck.length ? 'finished' : 'playing');
    return {
      'result': {'correct': correct, 'guess': guess, 'relation': relation, 'card': run.cardJson(card, revealed: true)},
      'run': run.toJson(),
    };
  }
}

class _Run {
  _Run({
    required this.id,
    required this.mode,
    required this.attribute,
    required this.valueKey,
    required this.scope,
    required this.deck,
    required this.sections,
    required this.keepAll,
  }) {
    if (mode == 'timeline') line.add(deck.first);
  }

  final String id;
  final String mode;
  final PackAttribute attribute;
  final String valueKey;
  final Map<String, dynamic> scope;
  final List<PackCard> deck;
  final List<int> sections;
  final bool keepAll;

  String status = 'playing';
  int score = 0;
  int next = 1;
  int open = 0; // streak
  int section = 0; // timeline
  final line = <PackCard>[];
  PackCard? missed;
  final played = <(PackCard, bool)>[];

  PackValue value(PackCard card) => card.values[valueKey]!;

  PackCard? get current => status == 'playing' && next < deck.length ? deck[next] : null;

  Map<String, dynamic> cardJson(PackCard card, {bool revealed = false}) =>
      card.toJson(value: revealed ? value(card) : null);

  Map<String, dynamic> toJson() {
    final over = status != 'playing';
    final data = <String, dynamic>{
      'id': id,
      'mode': mode,
      'status': status,
      'score': score,
      'continues_used': 0,
      'max_continues': 0,
      'can_continue': false,
      'is_challenge': false,
      'own_deck': true, // no challenge, no single-card report
      'offline': true,
      'jokers_used': 0,
      'jokers_left': 0,
      'swaps_used': 0,
      'swaps_left': 0,
      'can_swap': false,
      'hint': null,
      'scope': scope,
      'attribute': attribute.toJson(),
      'missed': over ? [for (final (c, ok) in played) if (!ok) c.id] : const [],
      'best': 0,
      'new_record': false,
    };
    final current = this.current;
    if (mode == 'streak') {
      final revealed = [deck.first, for (final (c, _) in played) c];
      var history = revealed.sublist(0, revealed.length - 1).reversed.toList();
      if (!over) history = history.take(OfflineGames.streakHistory).toList();
      data.addAll({
        'open': cardJson(deck[open], revealed: true),
        'current': current == null ? null : cardJson(current),
        'history': [for (final c in history) cardJson(c, revealed: true)],
      });
    } else {
      data.addAll({
        'target': sections[section],
        'goal': sections.fold<int>(0, (a, b) => a + b) - sections.length,
        'section': section,
        'sections': sections,
        'line': [for (final c in line) cardJson(c, revealed: true)],
        'current': current == null ? null : cardJson(current),
        'missed_card': missed == null ? null : cardJson(missed!, revealed: true),
        'cards': over && keepAll ? [for (final c in deck.take(next)) cardJson(c, revealed: true)] : const [],
      });
    }
    return data;
  }
}

/// App-wide: offline runs survive leaving the game screen (not an app restart).
final offlineGamesProvider = Provider<OfflineGames>((ref) => OfflineGames());
