import 'package:flutter_test/flutter_test.dart';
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

  test('timeline: a wrong place stops the run without a continue', () {
    final cards = [for (var i = 0; i < 12; i++) card('c$i', i.toDouble())];
    final values = {for (final c in cards) c.id: c.values['x']!.number!};
    final games = OfflineGames()..pack = packOf(cards);
    final run = games.start('timeline', const RunScope(category: 'pc', offline: true));
    final right = rightSlot(run, values);
    final out = games.place(run['id'] as String, right == 0 ? 1 : 0);
    final after = out['run'] as Map<String, dynamic>;
    expect((out['result'] as Map)['correct'], isFalse);
    expect(after['status'], 'lost');
    expect(after['can_continue'], isFalse);
    expect(after['missed_card'], isNotNull);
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
