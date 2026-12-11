import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:lineup/core/api_client.dart';
import 'package:lineup/features/billing/coins_data.dart';
import 'package:lineup/features/catalog/catalog_data.dart';
import 'package:lineup/features/offline/offline_games.dart';
import 'package:lineup/features/offline/offline_pack.dart';

PackValue n(double v) => PackValue(display: '$v', sort: v, number: v);
PackValue d(int y, [int? m, int? day]) => PackValue(display: '$y', sort: y.toDouble(), year: y, month: m, day: day);

PackCard card(String id, double v, {String subject = ''}) => PackCard(
    id: id, title: id, subtitle: '', emoji: '', type: '', details: const [], subject: subject, values: {'x': n(v)});

OfflinePack packOf(List<PackCard> cards, {int decks = 1}) {
  final per = (cards.length / decks).ceil();
  return OfflinePack(
    version: 't',
    decks: [
      for (var i = 0; i < decks; i++)
        PackDeck(
            slug: 'd$i',
            name: 'D$i',
            playCategory: 'pc',
            attributes: const ['x'],
            cards: cards.skip(i * per).take(per).toList()),
    ],
    playCategories: const [PackPlayCategory(slug: 'pc', name: 'Ana › Oyun', main: 'Ana')],
    coins: 5,
    prices: const {'joker': 1, 'swap': 1, 'continue': 2},
    records: const {'pc': {'timeline': 4}},
    attributes: const {'x': PackAttribute(key: 'x', name: 'X', unit: '', lower: 'az', higher: 'çok')},
    ownDecks: [
      PackOwnDeck(
        id: 'own',
        name: 'Benim',
        mine: true,
        attribute: const PackAttribute(key: '', name: 'Yıl', unit: '', lower: 'eski', higher: 'yeni'),
        cards: [
          for (var i = 0; i < 25; i++)
            PackCard(
                id: 'o$i', title: 'o$i', subtitle: '', emoji: '', type: '', details: const [], subject: '',
                values: {'': n(i.toDouble())}),
        ],
      ),
    ],
  );
}

/// The gap where the current card fits (by its hidden value).
int rightSlot(Map<String, dynamic> run, Map<String, double> values) {
  final v = values[(run['current'] as Map)['id']]!;
  final line = [for (final c in run['line'] as List) values[(c as Map)['id']]!];
  return line.where((x) => x <= v).length;
}

void main() {
  test('dates compare at the coarser precision; numbers exactly', () {
    expect(compareValues(d(2001), d(2001, 5, 3)), 0);
    expect(compareValues(d(2001, 4), d(2001, 5, 3)), -1);
    expect(compareValues(d(-490), d(-480)), -1);
    expect(compareValues(n(3), n(3)), 0);
    expect(compareValues(n(3.5), n(3)), 1);
  });

  test('timeline: 12 cards, 8 right moves win; values only after the move', () {
    final cards = [for (var i = 0; i < 24; i++) card('c$i', i.toDouble())];
    final values = {for (final c in cards) c.id: c.values['x']!.number!};
    final games = OfflineGames()..pack = packOf(cards, decks: 2);
    var run = games.start('timeline', const RunScope(category: 'pc', offline: true));
    expect(run['id'], startsWith(OfflineGames.prefix));
    expect((run['current'] as Map).containsKey('value'), isFalse);
    expect(run['goal'], 8);
    for (var i = 0; i < 8; i++) {
      final out = games.place(run['id'] as String, rightSlot(run, values));
      expect((out['result'] as Map)['correct'], isTrue);
      run = out['run'] as Map<String, dynamic>;
    }
    expect(run['status'], 'won');
    expect(run['score'], 8);
    expect(run['can_continue'], isFalse);
  });

  test('timeline: a mistake stops the run; continue (jeton) puts the card in place and it scores', () {
    final cards = [for (var i = 0; i < 12; i++) card('c$i', i.toDouble())];
    final values = {for (final c in cards) c.id: c.values['x']!.number!};
    final games = OfflineGames()..pack = packOf(cards);
    final run = games.start('timeline', const RunScope(category: 'pc', offline: true));
    final id = run['id'] as String;
    final right = rightSlot(run, values);
    var after = games.place(id, right == 0 ? 1 : 0)['run'] as Map<String, dynamic>;
    expect(after['status'], 'lost');
    expect(after['can_continue'], isTrue);
    expect(games.isClosed(id), isFalse);
    after = games.spend(spendContinue, id)['run'] as Map<String, dynamic>;
    expect(after['status'], 'playing');
    expect(after['score'], 1);
    expect(after['continues_used'], 1);
    expect(games.coins, 3);
    // a second mistake, then "Turu bitir": over, ready for upload
    final r2 = rightSlot(after, values);
    games.place(id, r2 == 0 ? 1 : 0);
    after = games.giveUp(id);
    expect(after['can_continue'], isFalse);
    expect(games.isClosed(id), isTrue);
    expect(games.pendingUploads().single['events'].map((e) => e['t']), ['place', 'continue', 'place', 'give_up']);
  });

  test('jokers: hint once per card, swap skips to a spare, not enough jeton refused', () {
    final cards = [for (var i = 0; i < 12; i++) card('c$i', i.toDouble())];
    final values = {for (final c in cards) c.id: c.values['x']!.number!};
    final games = OfflineGames()..pack = packOf(cards);
    var run = games.start('timeline', const RunScope(category: 'pc', offline: true));
    final id = run['id'] as String;
    run = games.spend(spendJoker, id)['run'] as Map<String, dynamic>;
    expect((run['hint'] as Map)['slots'], [rightSlot(run, values)]);
    expect(() => games.spend(spendJoker, id), throwsA(isA<ApiException>()));
    final before = (run['current'] as Map)['id'];
    run = games.spend(spendSwap, id)['run'] as Map<String, dynamic>;
    expect((run['current'] as Map)['id'], isNot(before));
    expect(run['hint'], isNull);
    expect(run['swaps_left'], 2);
    expect(games.coins, 3);
    games.spend(spendSwap, id);
    games.spend(spendSwap, id);
    expect(games.coins, 1);
    expect(() => games.spend(spendContinue, id), throwsA(isA<ApiException>()));
  });

  test('stored runs are rebuilt by replaying their events', () {
    final cards = [for (var i = 0; i < 12; i++) card('c$i', i.toDouble())];
    final values = {for (final c in cards) c.id: c.values['x']!.number!};
    final pack = packOf(cards);
    final games = OfflineGames()..pack = pack;
    var run = games.start('timeline', const RunScope(category: 'pc', offline: true));
    final id = run['id'] as String;
    games.spend(spendSwap, id);
    run = games.place(id, rightSlot(games.get(id), values))['run'] as Map<String, dynamic>;
    final stored = jsonDecode(jsonEncode(games.toStore())) as List;
    final again = OfflineGames()..pack = pack;
    again.restore(stored.cast<Map<String, dynamic>>());
    final copy = again.get(id);
    expect(copy['score'], run['score']);
    expect(copy['line'], run['line']);
    expect(copy['current'], run['current']);
    expect(again.coins, games.coins);
  });

  test('a new run abandons the one being played; records come from the pack', () {
    final cards = [for (var i = 0; i < 12; i++) card('c$i', i.toDouble())];
    final games = OfflineGames()..pack = packOf(cards);
    final first = games.start('timeline', const RunScope(category: 'pc', offline: true))['id'] as String;
    final second = games.start('timeline', const RunScope(category: 'pc', offline: true));
    expect(games.isClosed(first), isTrue);
    expect(games.pendingUploads().single['abandoned'], isTrue);
    expect(second['best'], 4);
    games.uploaded(first, coins: 9);
    expect(games.pendingUploads(), isEmpty);
    expect(games.coins, 9);
  });

  test('held jokers are used before jeton; the stock follows the server after upload', () {
    final cards = [for (var i = 0; i < 12; i++) card('c$i', i.toDouble())];
    final games = OfflineGames()..pack = (packOf(cards)..jokers = const JokerStock(hint: 1, swap: 0));
    final id = games.start('timeline', const RunScope(category: 'pc', offline: true))['id'] as String;
    final run = games.spend(spendJoker, id)['run'] as Map<String, dynamic>;
    expect(games.coins, 5); // held joker: no jeton
    expect((run['jokers'] as Map)['joker'], 0);
    games.spend(spendSwap, id); // none held: jeton
    expect(games.coins, 4);
    expect(games.jokers.hint, 0);
    games.giveUp(id);
    games.uploaded(id, coins: 4, jokers: const JokerStock(hint: 3, swap: 2));
    expect(games.jokers.hint, 3);
    expect(games.jokers.swap, 2);
  });

  test('ties accept either side', () {
    final cards = [for (var i = 0; i < 12; i++) card('c$i', 5)];
    final games = OfflineGames()..pack = packOf(cards);
    final run = games.start('timeline', const RunScope(category: 'pc', offline: true));
    final out = games.place(run['id'] as String, 0);
    expect((out['result'] as Map)['valid_slots'], [0, 1]);
    expect((out['result'] as Map)['correct'], isTrue);
  });

  test('one card per subject', () {
    final cards = [for (var i = 0; i < 24; i++) card('c$i', i.toDouble(), subject: 's${i % 3}')];
    final games = OfflineGames()..pack = packOf(cards, decks: 2);
    final run = games.start('timeline', const RunScope(category: 'pc', offline: true));
    // only 3 subjects: a 3-card run, line of 3
    expect(run['target'], 3);
  });

  test('own deck: swap moves the card to the end of its section', () {
    final games = OfflineGames()..pack = packOf([for (var i = 0; i < 12; i++) card('c$i', i.toDouble())]);
    var run = games.start('timeline', const RunScope(customDeck: 'own', offline: true));
    final id = run['id'] as String;
    final before = (run['current'] as Map)['id'];
    run = games.spend(spendSwap, id)['run'] as Map<String, dynamic>;
    expect((run['current'] as Map)['id'], isNot(before));
    expect(run['goal'], 22);
  });

  test('own deck of 25 plays in sections 9, 8, 8', () {
    final games = OfflineGames()..pack = packOf([for (var i = 0; i < 12; i++) card('c$i', i.toDouble())]);
    var run = games.start('timeline', const RunScope(customDeck: 'own', offline: true));
    expect(run['sections'], [9, 8, 8]);
    expect(run['goal'], 22);
    final values = {for (var i = 0; i < 25; i++) 'o$i': i.toDouble()};
    while (run['status'] == 'playing') {
      run = games.place(run['id'] as String, rightSlot(run, values))['run'] as Map<String, dynamic>;
    }
    expect(run['status'], 'won');
    expect(run['score'], 22);
    expect((run['cards'] as List).length, 25);
  });

  test('streak: equal accepts either guess; a wrong guess ends it', () {
    final cards = [card('a', 1), card('b', 1), card('c', 3), card('d', 2)];
    final games = OfflineGames()..pack = packOf(cards);
    final run = games.start('streak', const RunScope(category: 'pc', offline: true));
    final id = run['id'] as String;
    var open = ((run['open'] as Map)['sort'] as num).toDouble();
    var current = run;
    var guesses = 0;
    while (current['status'] == 'playing') {
      final hidden = cards.firstWhere((c) => c.id == (current['current'] as Map)['id']).values['x']!.number!;
      final right = hidden >= open ? 'higher' : 'lower';
      final out = games.guess(id, right);
      expect((out['result'] as Map)['correct'], isTrue);
      current = out['run'] as Map<String, dynamic>;
      open = hidden;
      guesses++;
    }
    expect(current['status'], 'finished');
    expect(current['score'], guesses);
  });
}
