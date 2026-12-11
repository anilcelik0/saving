import 'dart:math';

import '../../core/api_client.dart';
import '../billing/coins_data.dart';
import '../catalog/catalog_data.dart';
import 'offline_pack.dart';

/// Offline runs: the server's Timeline / Streak rules (lineup_games/engine) played on the device from the offline
/// pack, answering with the same JSON as the runs endpoints so the game screens work unchanged. Jokers, swaps and
/// continues spend the jeton the device knows of (none can be earned offline); no energy. Every run is its dealt cards
/// plus a list of events: stored on the device ([toStore] / [restore]) and, once over, uploaded to
/// `games/offline/runs/`, where the server replays the events and keeps a normal run (record, challenge).
/// Ids start with [prefix].
class OfflineGames {
  static const prefix = 'off-';
  static const target = 9; // timeline line: 1 start + 8 placed
  static const deckSize = 12; // 9 + 3 spares for the swap joker
  static const streakMax = 60;
  static const streakHistory = 8;
  static const maxContinues = 3;
  static const maxJokers = 3;
  static const maxSwaps = 3;

  /// Server spend keys -> the pack's price names.
  static const spendNames = {spendJoker: 'joker', spendSwap: 'swap', spendContinue: 'continue'};

  final _runs = <String, _Run>{};

  /// Over runs that could not be rebuilt from the current pack: uploaded as they were stored.
  final _raw = <String, Map<String, dynamic>>{};
  final _random = Random();
  OfflinePack? pack;

  static bool isOffline(String? runId) => runId != null && runId.startsWith(prefix);

  /// Jeton the device may still spend: the last known balance minus what offline runs spent since.
  int get coins {
    final spent = [
      for (final r in _runs.values) ...r.events,
      for (final r in _raw.values) ...(r['events'] as List).cast<Map<String, dynamic>>(),
    ].fold<int>(0, (sum, e) => sum + ((e['p'] as int?) ?? 0));
    return max(0, (pack?.coins ?? 0) - spent);
  }

  /// Held jokers the device may still use: the last known stock minus offline uses of it (events marked `s`).
  JokerStock get jokers {
    int used(String kind) => [
          for (final r in _runs.values) ...r.events,
          for (final r in _raw.values) ...(r['events'] as List).cast<Map<String, dynamic>>(),
        ].where((e) => e['t'] == kind && e['s'] == 1).length;
    final stock = pack?.jokers ?? JokerStock.none;
    return JokerStock(hint: max(0, stock.hint - used('joker')), swap: max(0, stock.swap - used('swap')));
  }

  /// The run being played in [mode], if any (newest).
  Map<String, dynamic>? playing(String mode) {
    final runs = _runs.values.where((r) => r.mode == mode && r.status == 'playing' && !r.abandoned).toList();
    return runs.isEmpty ? null : _json(runs.last);
  }

  Map<String, dynamic> get(String id) => _json(_run(id));

  /// Nothing more can happen in the run: it can be uploaded.
  bool isClosed(String id) => _runs[id]?.closed ?? _raw.containsKey(id);

  _Run _run(String id) => _runs[id] ?? (throw ApiException('Bu tur artık yok.', code: 'run_not_found'));

  Map<String, dynamic> _json(_Run run) =>
      {...run.toJson(pack?.records[run.playCategory]?[run.mode] ?? 0), 'jokers': jokers.toJson()};

  // ------------------------------------------------------------------ start
  /// [scope]: an offline scope (play category or own deck; `random` = any play category of the pack).
  Map<String, dynamic> start(String mode, RunScope scope) {
    final pack = this.pack;
    if (pack == null || pack.isEmpty) throw ApiException('Çevrimdışı oynanacak deste yok.', code: 'no_offline_pack');
    final id = '$prefix${DateTime.now().microsecondsSinceEpoch}-${_random.nextInt(1 << 32)}'; // < 40 chars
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
        customDeck: deck.id,
        scope: {'custom_deck': deck.id, 'name': deck.name, 'offline': true},
        deck: cards,
        sections: mode == 'streak' ? const [] : _splitSections(cards.length),
      );
    } else {
      final random = scope.random || scope.category == null;
      var category = scope.category;
      if (random) {
        final choices = [for (final p in pack.playCategories) if (pack.commonAttributes(p.slug).isNotEmpty) p.slug];
        if (choices.isEmpty) throw ApiException('Çevrimdışı oynanacak deste yok.', code: 'no_offline_pack');
        category = choices[_random.nextInt(choices.length)];
      }
      final attributes = pack.commonAttributes(category!);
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
      run = _Run(
        id: id,
        mode: mode,
        attribute: attribute,
        valueKey: attribute.key,
        playCategory: category,
        random: random,
        scope: _catalogScope(pack, category, attribute.key, random),
        deck: cards,
        sections: mode == 'streak' ? const [] : [min(target, cards.length)],
      );
    }
    for (final r in _runs.values.where((r) => r.mode == mode && !r.closed)) {
      r.abandoned = true;
    }
    _runs[id] = run;
    return _json(run);
  }

  static Map<String, dynamic> _catalogScope(OfflinePack pack, String category, String attribute, bool random) => {
        'category': random ? null : category,
        'random': random,
        'attribute': random ? null : attribute,
        'name': pack.playCategories.firstWhere((p) => p.slug == category).name,
        'offline': true,
      };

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

  // ------------------------------------------------------------------ moves
  /// Timeline move: [slot] = gap index (0 = before the lowest card).
  Map<String, dynamic> place(String id, int slot) {
    final run = _run(id);
    final result = _apply(run, {'t': 'place', 'slot': slot, 'ms': run.elapsed()});
    return {'result': result, 'run': _json(run)};
  }

  /// Streak guess: `higher` or `lower`; equal values accept either.
  Map<String, dynamic> guess(String id, String guess) {
    final run = _run(id);
    final result = _apply(run, {'t': 'guess', 'g': guess, 'ms': run.elapsed()});
    return {'result': result, 'run': _json(run)};
  }

  /// "Turu bitir" after a mistake: no more continues.
  Map<String, dynamic> giveUp(String id) {
    final run = _run(id);
    if (run.canContinue) _apply(run, {'t': 'give_up'});
    return _json(run);
  }

  /// A jeton use on an offline run ([spendJoker], [spendSwap], [spendContinue]): `{"run": ...}` as the server's spend.
  Map<String, dynamic> spend(String key, String id) {
    final name = spendNames[key];
    final price = name == null ? null : pack?.prices[name];
    if (name == null || price == null) {
      throw ApiException('Bu işlem için internet gerekiyor.', code: 'online_only');
    }
    final run = _run(id);
    switch (name) {
      case 'joker':
        if (run.status != 'playing') throw ApiException('Bu tur bitti.', code: 'run_over');
        if (run.jokerAt == run.next) throw ApiException('Bu kart için joker zaten kullanıldı.', code: 'joker_used');
        if (run.jokersUsed >= maxJokers) {
          throw ApiException('Bu turdaki yer gösterme jokerlerin bitti.', code: 'joker_limit');
        }
      case 'swap':
        if (run.status != 'playing') throw ApiException('Bu tur bitti.', code: 'run_over');
        if (run.swapsUsed >= maxSwaps) {
          throw ApiException('Bu turdaki kart değiştirme jokerlerin bitti.', code: 'swap_limit');
        }
        if (!run.canSwap) throw ApiException('Değiştirecek kart kalmadı.', code: 'swap_unavailable');
      case 'continue':
        if (!run.canContinue) throw ApiException('Bu tur devam ettirilemez.', code: 'cannot_continue');
    }
    // a held joker first (the server does the same on upload), else jeton
    if (name != 'continue' && jokers.of(name) > 0) {
      _apply(run, {'t': name, 'p': 0, 's': 1});
      return {'run': _json(run)};
    }
    if (coins < price) throw ApiException('Yeterli jetonun yok.', code: 'not_enough_coins');
    _apply(run, {'t': name, 'p': price});
    return {'run': _json(run)};
  }

  /// One event through the rules (live and when a stored run is rebuilt). Move events return the move result.
  Map<String, dynamic>? _apply(_Run run, Map<String, dynamic> event) {
    Map<String, dynamic>? result;
    switch (event['t']) {
      case 'place':
        result = run.place(event['slot'] as int);
      case 'guess':
        result = run.guess(event['g'] as String);
      case 'joker':
        run.joker();
      case 'swap':
        run.swap();
      case 'continue':
        run.resume();
      case 'give_up':
        run.givenUp = true;
      default:
        throw ApiException('Bilinmeyen hamle.', code: 'invalid_event');
    }
    run.events.add(event);
    run.dealtAt = DateTime.now();
    return result;
  }

  // ------------------------------------------------------------------ storage / upload
  /// Every run not uploaded yet, for the device's encrypted store.
  List<Map<String, dynamic>> toStore() => [for (final r in _runs.values) r.toUpload(), ..._raw.values];

  /// Runs stored earlier: rebuilt from the pack by replaying their events. One that no longer fits the pack is kept
  /// for upload when it is over, else dropped.
  void restore(List<Map<String, dynamic>> stored) {
    for (final data in stored) {
      final id = data['id'] as String;
      if (_runs.containsKey(id) || _raw.containsKey(id)) continue;
      try {
        _runs[id] = _rebuild(data);
      } on Object {
        if (data['closed'] == true || data['abandoned'] == true) _raw[id] = {...data, 'closed': true};
      }
    }
  }

  _Run _rebuild(Map<String, dynamic> data) {
    final pack = this.pack!;
    final mode = data['mode'] as String;
    final ids = (data['deck'] as List).cast<String>();
    final customId = data['custom_deck'] as String?;
    final _Run run;
    if (customId != null) {
      final deck = pack.ownDecks.firstWhere((d) => d.id == customId);
      final byId = {for (final c in deck.cards) c.id: c};
      final cards = [for (final i in ids) byId[i]!];
      run = _Run(
        id: data['id'] as String,
        mode: mode,
        attribute: deck.attribute,
        valueKey: '',
        customDeck: customId,
        scope: {'custom_deck': customId, 'name': deck.name, 'offline': true},
        deck: cards,
        sections: mode == 'streak' ? const [] : _splitSections(cards.length),
      );
    } else {
      final category = data['play_category'] as String;
      final key = data['attribute'] as String;
      final random = data['random'] as bool? ?? false;
      final byId = {for (final d in pack.decksOf(category)) for (final c in d.cards) c.id: c};
      final cards = [for (final i in ids) byId[i]!];
      if (cards.any((c) => !c.values.containsKey(key))) throw StateError('value missing');
      run = _Run(
        id: data['id'] as String,
        mode: mode,
        attribute: pack.attributes[key]!,
        valueKey: key,
        playCategory: category,
        random: random,
        scope: _catalogScope(pack, category, key, random),
        deck: cards,
        sections: mode == 'streak' ? const [] : [min(target, cards.length)],
      );
    }
    for (final e in (data['events'] as List).cast<Map<String, dynamic>>()) {
      _apply(run, e);
    }
    run.abandoned = data['abandoned'] as bool? ?? false;
    return run;
  }

  /// Over runs waiting for upload (the body of `POST games/offline/runs/`).
  List<Map<String, dynamic>> pendingUploads() =>
      [for (final r in _runs.values) if (r.closed) r.toUpload(), ..._raw.values];

  /// The server stored the run: forget it here and take the balance the server reported.
  void uploaded(String id, {int? coins, JokerStock? jokers}) {
    _runs.remove(id);
    _raw.remove(id);
    if (coins != null) pack?.coins = coins;
    if (jokers != null) pack?.jokers = jokers;
  }

  /// Another user on the device.
  void clear() {
    _runs.clear();
    _raw.clear();
    pack = null;
  }

  /// The server refused the run (e.g. a deck changed): drop it, its jeton was never taken.
  void dropped(String id) => uploaded(id);
}

class _Run {
  _Run({
    required this.id,
    required this.mode,
    required this.attribute,
    required this.valueKey,
    required this.scope,
    required List<PackCard> deck,
    required this.sections,
    this.playCategory,
    this.customDeck,
    this.random = false,
  })  : deck = [...deck],
        dealt = [for (final c in deck) c.id] {
    if (mode == 'timeline') line.add(deck.first);
  }

  final String id;
  final String mode;
  final PackAttribute attribute;
  final String valueKey;
  final Map<String, dynamic> scope;
  final List<PackCard> deck; // play order (an own deck's swap moves a card to the end of its section)
  final List<String> dealt; // as dealt: the server replays from here
  final List<int> sections;
  final String? playCategory;
  final String? customDeck;
  final bool random;

  String status = 'playing';
  int score = 0;
  int next = 1;
  int open = 0; // streak
  int section = 0; // timeline
  int continuesUsed = 0;
  int jokersUsed = 0;
  int swapsUsed = 0;
  int? jokerAt;
  bool givenUp = false;
  bool abandoned = false;
  final line = <PackCard>[];
  PackCard? missed;
  final played = <(PackCard, bool)>[];
  final events = <Map<String, dynamic>>[];
  DateTime dealtAt = DateTime.now();

  int elapsed() => DateTime.now().difference(dealtAt).inMilliseconds;

  PackValue value(PackCard card) => card.values[valueKey]!;

  PackCard? get current => status == 'playing' && next < deck.length ? deck[next] : null;

  bool get canContinue =>
      !givenUp &&
      status == 'lost' &&
      continuesUsed < OfflineGames.maxContinues &&
      (mode == 'timeline' || next < deck.length);

  /// Nothing more can happen: ready for upload.
  bool get closed => abandoned || (status != 'playing' && !canContinue);

  int get _target => sections[section];
  int get _leftInSection => _target - line.length;
  int get _spare => deck.length - next - (_leftInSection + sections.skip(section + 1).fold<int>(0, (a, b) => a + b));

  bool get canSwap {
    if (current == null || swapsUsed >= OfflineGames.maxSwaps) return false;
    return mode == 'streak' ? next + 1 < deck.length : (_spare > 0 || _leftInSection > 1);
  }

  void _check(bool ok) {
    if (!ok) throw ApiException('Bu hamle yapılamaz.', code: 'invalid_move');
  }

  List<int> validSlots(PackCard card) {
    final v = value(card);
    final values = [for (final c in line) value(c)];
    return [
      for (var i = 0; i <= values.length; i++)
        if ((i == 0 || compareValues(values[i - 1], v) <= 0) && (i == values.length || compareValues(v, values[i]) <= 0))
          i,
    ];
  }

  String relation(PackCard card) {
    final order = compareValues(value(card), value(deck[open]));
    return order == 0 ? 'equal' : (order > 0 ? 'higher' : 'lower');
  }

  void _insert(PackCard card, int slot) {
    line.insert(slot, card);
    score++;
    status = 'playing';
    if (line.length >= _target) {
      if (section + 1 == sections.length) {
        status = 'won';
      } else {
        section++;
        line
          ..clear()
          ..add(deck[next]);
        next++;
      }
    } else if (next >= deck.length) {
      status = 'finished';
    }
  }

  Map<String, dynamic> place(int slot) {
    _check(mode == 'timeline');
    final card = current ?? (throw ApiException('Tur bitti.', code: 'run_over'));
    if (slot < 0 || slot > line.length) throw ApiException('Geçersiz yer.', code: 'invalid_slot');
    final slots = validSlots(card);
    final correct = slots.contains(slot);
    next++;
    played.add((card, correct));
    if (correct) {
      _insert(card, slot);
    } else {
      status = 'lost';
      missed = card;
    }
    return {'correct': correct, 'slot': slot, 'valid_slots': slots, 'card': cardJson(card, revealed: true)};
  }

  Map<String, dynamic> guess(String guess) {
    _check(mode == 'streak' && (guess == 'higher' || guess == 'lower'));
    final card = current ?? (throw ApiException('Tur bitti.', code: 'run_over'));
    final rel = relation(card);
    final correct = rel == 'equal' || rel == guess;
    played.add((card, correct));
    open = next;
    next++;
    if (correct) score++;
    status = !correct ? 'lost' : (next >= deck.length ? 'finished' : 'playing');
    return {'correct': correct, 'guess': guess, 'relation': rel, 'card': cardJson(card, revealed: true)};
  }

  void joker() {
    _check(current != null && jokerAt != next && jokersUsed < OfflineGames.maxJokers);
    jokerAt = next;
    jokersUsed++;
  }

  /// Swap joker: a spare card instead of the current one; without spares (own decks) it goes to the end of its section.
  void swap() {
    _check(canSwap);
    if (mode == 'streak' || _spare > 0) {
      next++;
    } else {
      final end = next + _leftInSection;
      deck.insert(end - 1, deck.removeAt(next));
    }
    swapsUsed++;
    jokerAt = null;
  }

  /// Continue after a mistake: Timeline puts the missed card in its place (it scores), Streak plays on.
  void resume() {
    _check(canContinue);
    continuesUsed++;
    if (mode == 'streak') {
      status = 'playing';
      return;
    }
    final card = missed!;
    missed = null;
    _insert(card, validSlots(card).first);
  }

  Map<String, dynamic> cardJson(PackCard card, {bool revealed = false}) =>
      card.toJson(value: revealed ? value(card) : null);

  Map<String, dynamic>? get _hint {
    final card = current;
    if (card == null || jokerAt != next) return null;
    return mode == 'streak' ? {'answer': relation(card)} : {'slots': validSlots(card)};
  }

  Map<String, dynamic> toJson(int best) {
    final over = status != 'playing';
    final ownDeck = customDeck != null;
    final data = <String, dynamic>{
      'id': id,
      'mode': mode,
      'status': status,
      'score': score,
      'continues_used': continuesUsed,
      'max_continues': OfflineGames.maxContinues,
      'can_continue': canContinue,
      'is_challenge': false,
      'own_deck': ownDeck,
      'offline': true,
      'jokers_used': jokersUsed,
      'jokers_left': max(0, OfflineGames.maxJokers - jokersUsed),
      'swaps_used': swapsUsed,
      'swaps_left': max(0, OfflineGames.maxSwaps - swapsUsed),
      'can_swap': canSwap,
      'hint': _hint,
      'scope': scope,
      'attribute': attribute.toJson(),
      'missed': over ? [for (final (c, ok) in played) if (!ok) c.id] : const [],
      'best': ownDeck ? 0 : max(best, over ? score : 0),
      'new_record': over && !ownDeck && score > 0 && score > best,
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
        'target': _target,
        'goal': sections.fold<int>(0, (a, b) => a + b) - sections.length,
        'section': section,
        'sections': sections,
        'line': [for (final c in line) cardJson(c, revealed: true)],
        'current': current == null ? null : cardJson(current),
        'missed_card': missed == null ? null : cardJson(missed!, revealed: true),
        'cards': over && ownDeck ? [for (final c in deck.take(next)) cardJson(c, revealed: true)] : const [],
      });
    }
    return data;
  }

  Map<String, dynamic> toUpload() => {
        'id': id,
        'mode': mode,
        'deck': dealt,
        'events': events,
        if (customDeck != null) 'custom_deck': customDeck,
        if (playCategory != null) ...{'play_category': playCategory, 'attribute': valueKey, 'random': random},
        'closed': closed,
        'abandoned': abandoned,
      };
}
