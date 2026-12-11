// Device walkthrough of Phase 11 with a Plus player and a second player ("buddy") played by the host: daily gift, own
// decks (editor, sections, summary, invites, block), deck run won by dragging, challenges both ways, joker / continue
// limits, deck purchase, no jeton, offline, background, deep link, Plus expired. Driven by tool/device_flow2.py, which
// takes the screenshots (`LUTEST SHOT`) and runs the host commands (`LUTEST HOST <n> <command>`).
//
// Define: BUDDY = the second player's username. The host puts files/values.json on the device: {card title: {attribute
// name: sort}} of the demo cards, so the test can answer right or wrong on purpose.

import 'dart:convert';
import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:lineup/core/providers.dart';
import 'package:lineup/features/billing/coins_data.dart';
import 'package:lineup/features/home/home_data.dart';
import 'package:lineup/features/own_decks/own_decks_data.dart';
import 'package:lineup/features/social/challenge_data.dart';
import 'package:lineup/features/streak/streak_controller.dart';
import 'package:lineup/features/streak/streak_models.dart';
import 'package:lineup/features/timeline/timeline_controller.dart';
import 'package:lineup/features/timeline/timeline_models.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:lineup/main.dart' as app;
import 'package:lineup/router.dart';
import 'package:material_ui/material_ui.dart';

const buddy = String.fromEnvironment('BUDDY');
const _only = String.fromEnvironment('ONLY'); // comma separated step keys; empty = all
late final Map<String, dynamic> _values;

/// The card values the host put on the device (files/values.json); other flows call it before using [sortOf].
void loadValues() => _values = jsonDecode(File('$_files/values.json').readAsStringSync()) as Map<String, dynamic>;
const _files = '/data/data/tr.com.appmanager.lineup/files';
final _issues = <String>[];
List<String> get issues => _issues;

void log(String text) => debugPrint('LUTEST $text');

Future<void> idle(WidgetTester t, [int ms = 800]) async {
  for (var i = 0; i < ms ~/ 100; i++) {
    await t.pump(const Duration(milliseconds: 100));
  }
}

bool has(Finder f) => f.evaluate().isNotEmpty;

Future<void> waitFor(WidgetTester t, Finder f, {int seconds = 20}) async {
  final end = DateTime.now().add(Duration(seconds: seconds));
  while (DateTime.now().isBefore(end)) {
    await t.pump(const Duration(milliseconds: 200));
    if (has(f)) return;
  }
  throw TestFailure('not found within ${seconds}s: ${f.describeMatch(Plurality.one)} | on screen: ${texts()}');
}

Future<void> waitTrue(WidgetTester t, bool Function() test, String what, {int seconds = 20}) async {
  final end = DateTime.now().add(Duration(seconds: seconds));
  while (DateTime.now().isBefore(end)) {
    await t.pump(const Duration(milliseconds: 200));
    if (test()) return;
  }
  throw TestFailure('$what not within ${seconds}s | on screen: ${texts()}');
}

void check(bool ok, String what) {
  if (!ok) {
    _issues.add(what);
    log('ISSUE $what');
  }
}

Future<void> shot(WidgetTester t, String name) async {
  await idle(t, 500);
  log('SHOT $name');
  await idle(t, 1800);
}

Future<void> tapWait(WidgetTester t, Finder f, {int ms = 1200}) async {
  await waitFor(t, f);
  await t.ensureVisible(f.first);
  await idle(t, 200);
  await t.tap(f.first, warnIfMissed: false);
  await idle(t, ms);
}

Future<void> scrollTo(WidgetTester t, Finder f) async {
  if (has(f.hitTestable())) return;
  await t.scrollUntilVisible(f, 250, scrollable: find.byType(Scrollable).hitTestable().first, maxScrolls: 30);
  await idle(t, 400);
}

Future<void> step(String key, Future<void> Function() body) async {
  if (_only.isNotEmpty && !_only.split(',').contains(key)) return;
  log('STEP $key');
  try {
    await body();
    log('PASS $key');
  } catch (e) {
    _issues.add('$key: ${'$e'.split('\n').first}');
    log('FAIL $key: ${'$e'.split('\n').take(3).join(' | ')}');
    log('SHOT fail_$key');
    await Future<void>.delayed(const Duration(seconds: 2));
  }
}

String texts() => find
    .byType(Text)
    .hitTestable()
    .evaluate()
    .map((e) => (e.widget as Text).data ?? (e.widget as Text).textSpan?.toPlainText() ?? '')
    .where((s) => s.trim().isNotEmpty)
    .take(40)
    .join(' ¦ ');

var _hostN = 0;

/// Runs a command on the PC and waits until it answers (a file written with run-as).
Future<String> host(WidgetTester t, String command, {int seconds = 60}) async {
  final n = ++_hostN;
  final file = File('$_files/host_$n');
  if (file.existsSync()) file.deleteSync();
  log('HOST $n $command');
  final end = DateTime.now().add(Duration(seconds: seconds));
  var again = DateTime.now().add(const Duration(seconds: 15));
  while (DateTime.now().isBefore(end)) {
    await t.pump(const Duration(milliseconds: 200));
    if (DateTime.now().isAfter(again)) {
      log('HOST $n $command'); // logcat may lose a line; the host runs each number once
      again = end;
    }
    if (file.existsSync()) {
      await idle(t, 300);
      final answer = file.readAsStringSync().trim();
      file.deleteSync();
      if (answer.startsWith('ERR')) throw TestFailure('host $command: $answer');
      return answer;
    }
  }
  throw TestFailure('no host answer: $command');
}

ProviderContainer box(WidgetTester t) => ProviderScope.containerOf(t.element(find.byType(app.LineUpApp)));

Future<void> go(WidgetTester t, String route, {int ms = 2500}) async {
  box(t).read(routerProvider).go(route);
  await idle(t, ms);
}

Future<void> home(WidgetTester t) async {
  // full screen pages (catalog, summary) are on the root navigator
  for (var i = 0; i < 4; i++) {
    final close = find.byTooltip('Kapat').hitTestable();
    if (has(close)) await tapWait(t, close, ms: 800);
    box(t).read(routerProvider).go('/home');
    await idle(t, 1200);
    if (has(find.byType(Scrollable).hitTestable())) {
      await t.fling(find.byType(Scrollable).hitTestable().first, const Offset(0, 2000), 4000);
      await idle(t, 900);
    }
    if (has(find.byTooltip('Jeton').hitTestable())) break;
  }
  box(t).invalidate(homeProvider);
  await idle(t, 1500);
  if (!has(find.byTooltip('Jeton'))) throw TestFailure('not home: ${texts()}');
}

Future<int> coins(WidgetTester t) async {
  box(t).invalidate(coinsProvider);
  return (await box(t).read(coinsProvider.future)).balance;
}

// ---------------------------------------------------------------- timeline

RunState trun(WidgetTester t, [String? id]) => box(t).read(timelineProvider(id)).value!.run!;

double ownValue(GameCard c) => double.parse(RegExp(r'\d+').firstMatch(c.title)!.group(0)!);

double sortOf(GameCard c, RunAttribute a) =>
    c.sort ?? ((_values[c.title] as Map?)?[a.name] as num?)?.toDouble() ?? ownValue(c);

/// The right server slot (gaps from the lowest card) of the card in the hand.
int rightSlot(RunState run) {
  final v = sortOf(run.current!, run.attribute);
  return run.line.where((c) => sortOf(c, run.attribute) < v).length;
}

/// Drags the card in the hand into server slot [slot] with a real gesture.
Future<void> dragTo(WidgetTester t, RunState run, int slot, {String? id}) async {
  final hand = find.byKey(const ValueKey('home'));
  await waitFor(t, hand);
  final line = run.line.reversed.toList(); // top first
  final gap = line.length - slot;
  Rect card(int k) => t.getRect(find.byKey(ValueKey(line[k].id)).first);
  final double y = gap == 0
      ? card(0).top - 20 // well above the top card: the line moves while the card is dragged
      : gap == line.length
          ? card(line.length - 1).bottom + 4
          : (card(gap - 1).center.dy + card(gap).center.dy) / 2;
  final from = t.getCenter(hand);
  final g = await t.startGesture(from);
  await idle(t, 100);
  final dy = (y - from.dy) / 12;
  for (var i = 0; i < 12; i++) {
    await g.moveBy(Offset(0, dy));
    await t.pump(const Duration(milliseconds: 16));
  }
  await idle(t, 200);
  await g.up();
  await idle(t, 500);
  await waitTrue(t, () {
    final v = box(t).read(timelineProvider(id)).value;
    return v != null && !v.busy && !has(find.text('Kontrol ediliyor...'));
  }, 'move answered');
  await idle(t, 600);
}

/// The start card onto the empty line.
Future<void> intro(WidgetTester t) async {
  if (!has(find.text('Kartı buraya sürükle'))) return;
  final hand = find.byKey(const ValueKey('home'));
  await t.drag(hand, const Offset(0, -300), touchSlopY: 20);
  await idle(t, 1200);
}

Future<void> right(WidgetTester t, {String? id}) async {
  final run = trun(t, id);
  final before = run.score;
  await dragTo(t, run, rightSlot(run), id: id);
  final after = trun(t, id);
  if (after.score != before + 1) {
    throw TestFailure('right drag was judged wrong: ${run.current!.title} slot ${rightSlot(run)} line '
        '${run.line.map((c) => '${c.title}=${c.value}').join(', ')}');
  }
}

Future<void> wrong(WidgetTester t, {String? id}) async {
  final run = trun(t, id);
  final good = rightSlot(run);
  await dragTo(t, run, good == 0 ? run.line.length : 0, id: id);
  if (trun(t, id).isPlaying) throw TestFailure('wrong drag did not stop the run');
}

// ------------------------------------------------------------------ streak

StreakRun srun(WidgetTester t, [String? id]) => box(t).read(streakProvider(id)).value!.run!;

Future<void> guess(WidgetTester t, {required bool correct, String? id}) async {
  final run = srun(t, id);
  final open = sortOf(run.open, run.attribute);
  final next = sortOf(run.current!, run.attribute);
  final up = (next >= open) == correct;
  await t.tap(find.widgetWithIcon(FilledButton, up ? Icons.arrow_upward : Icons.arrow_downward).first);
  await idle(t, 400);
  await waitTrue(t, () => box(t).read(streakProvider(id)).value?.busy == false, 'guess answered');
  await idle(t, 700);
}

/// Ties accept either answer: look for a card whose answer can be wrong.
bool canBeWrong(WidgetTester t, [String? id]) {
  final run = srun(t, id);
  return sortOf(run.open, run.attribute) != sortOf(run.current!, run.attribute);
}

Future<void> closeSummary(WidgetTester t) async {
  final ok = find.widgetWithText(FilledButton, 'Tamam').hitTestable();
  if (has(ok)) await tapWait(t, ok, ms: 1000);
}

Future<void> fill(WidgetTester t, String label, String text) async {
  final f = find.widgetWithText(TextField, label);
  await waitFor(t, f);
  await t.ensureVisible(f.first);
  await t.enterText(f.first, text);
  await idle(t, 300);
}

Future<void> addCard(WidgetTester t, String title, String value) async {
  await scrollTo(t, find.text('Kart ekle'));
  await tapWait(t, find.widgetWithText(OutlinedButton, 'Kart ekle'), ms: 800);
  final fields = find.descendant(of: find.byType(AlertDialog), matching: find.byType(TextField));
  await t.enterText(fields.at(0), title);
  await t.enterText(fields.at(1), value);
  await idle(t, 200);
  await tapWait(t, find.widgetWithText(FilledButton, 'Tamam'), ms: 700);
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('phase 11 flow', (t) async {
    final original = FlutterError.onError;
    FlutterError.onError = (details) {
      final text = details.exceptionAsString().split('\n').first;
      _issues.add('flutter error: $text');
      log('ISSUE flutter error: $text');
    };
    var myCode = '';
    try {
      loadValues();
      await (await SharedPreferences.getInstance()).setBool('intro_seen', true); // intro: release_flow_test
      app.main();
      await idle(t, 3000);
      await waitFor(t, find.byTooltip('Jeton'), seconds: 40);
      final me = await box(t).read(apiClientProvider).get('auth/me/');
      final name = me['username'] as String;
      log('me $name');
      await host(t, 'prepare $name'); // Plus + jeton for both players, leftovers removed
      box(t).invalidate(homeProvider);
      box(t).invalidate(coinsProvider);
      await idle(t, 2000);

      await step('plus_home', () async {
        await home(t);
        await shot(t, '01_home_plus');
        if (has(find.text('Günlük hediyen hazır'))) {
          final before = await coins(t);
          await tapWait(t, find.text('Günlük hediyen hazır'), ms: 2500);
          await shot(t, '02_gift_taken');
          check(await coins(t) == before + 5, 'gift did not add 5 jeton (before $before, now ${await coins(t)})');
        } else {
          log('gift already taken today');
        }
        check(!has(find.text('Günlük hediyen hazır')), 'gift tile still there after taking it');
        await scrollTo(t, find.text('Line Up Plus açık'));
        await shot(t, '03_home_plus_bottom');
        await go(t, '/home/store');
        await shot(t, '04_store_plus');
        check(!has(find.text('İzle')), 'ad button shown with Plus');
        await t.fling(find.byType(Scrollable).hitTestable().first, const Offset(0, -1500), 3000);
        await idle(t, 800);
        await shot(t, '05_store_plus_bottom');
      });

      await step('deck_editor', () async {
        await home(t);
        await scrollTo(t, find.text('Kendi destelerin'));
        await tapWait(t, find.text('Kendi destelerin'), ms: 2500);
        await shot(t, '10_own_decks');
        await tapWait(t, find.text('Yeni deste'), ms: 1500);
        await shot(t, '11_editor_new');
        await tapWait(t, find.text('Kaydet'), ms: 800);
        check(has(find.text('Deste adını ve değer adını yaz.')), 'no message for an empty deck name');
        await fill(t, 'Deste adı', 'Test tarihleri');
        await addCard(t, 'Olay 1453', '1453');
        await addCard(t, 'Olay bozuk', 'abc');
        await tapWait(t, find.text('Kaydet'), ms: 2500);
        await shot(t, '12_editor_bad_value');
        log('bad value texts: ${texts()}');
        check(has(find.text('Yeni deste')) && has(find.text('Kaydet')), 'a bad value was saved');
        await scrollTo(t, find.text('Olay bozuk'));
        await tapWait(t, find.text('Olay bozuk'), ms: 800);
        final fields = find.descendant(of: find.byType(AlertDialog), matching: find.byType(TextField));
        await t.enterText(fields.at(0), 'Olay 1923');
        await t.enterText(fields.at(1), '29.10.1923');
        await shot(t, '13_card_dialog');
        await tapWait(t, find.widgetWithText(FilledButton, 'Tamam'), ms: 700);
        await addCard(t, 'Olay 1071', '1071');
        await addCard(t, 'Olay 1299', '1299');
        await addCard(t, 'Olay 1839', '1839');
        await shot(t, '14_editor_full');
        await tapWait(t, find.text('Kaydet'), ms: 3000);
        await waitFor(t, find.text('Test tarihleri'));
        await shot(t, '15_own_decks_one');
        await tapWait(t, find.text('Test tarihleri'), ms: 2500);
        await shot(t, '16_deck_detail');
        // leaving with unsaved changes asks
        await tapWait(t, find.text('Düzenle'), ms: 2000);
        await fill(t, 'Deste adı', 'Test tarihleri 2');
        await tapWait(t, find.byTooltip('Geri'), ms: 1000);
        await shot(t, '17_unsaved_dialog');
        check(has(find.text('Kaydedilmedi')), 'no question for unsaved changes');
        if (has(find.text('Vazgeç'))) await tapWait(t, find.text('Vazgeç'), ms: 600);
        await tapWait(t, find.text('Kaydet'), ms: 2500);
        check(has(find.text('Test tarihleri 2')), 'the edited name is not shown: ${texts()}');
        await shot(t, '18_deck_renamed');
      });

      await step('own_sections', () async {
        // 25 cards: 9 + 8 + 8 (or so), a mistake with a continue, both jokers, summary page
        final api = box(t).read(ownDecksApiProvider);
        final deck = await api.save(null, {
          'name': 'Uzun deste',
          'attribute_name': 'Sayı',
          'value_type': 'number',
          'unit': 'adet',
          'lower_label': 'daha az',
          'higher_label': 'daha çok',
          'cards': [for (var i = 1; i <= 25; i++) {'id': null, 'title': 'Kart $i', 'subtitle': '', 'value': '$i'}],
        });
        await home(t);
        await go(t, '/home/decks/${deck.deck.id}');
        await shot(t, '20_long_deck');
        await tapWait(t, find.text('Zaman Çizgisi'), ms: 3500);
        if (has(find.text('Başlat'))) await tapWait(t, find.text('Başlat'), ms: 3500);
        await shot(t, '21_long_start');
        await intro(t);
        var run = trun(t);
        log('sections ${run.sections} goal ${run.goal} target ${run.target}');
        await tapWait(t, find.text('Yerini göster'), ms: 2500);
        check(trun(t).hintSlots?.contains(rightSlot(trun(t))) ?? false, 'hint is not the right place');
        await shot(t, '22_long_hint');
        await tapWait(t, find.text('Kartı değiştir'), ms: 2500);
        check(trun(t).swapsLeft == 2, 'swap not counted');
        await wrong(t);
        await shot(t, '23_long_mistake');
        final before = trun(t).score;
        await tapWait(t, find.textContaining('jetonla devam et'), ms: 3000);
        check(trun(t).score == before + 1, 'continue did not place / score the missed card');
        await shot(t, '24_long_continued');
        var section = trun(t).section;
        for (var i = 0; i < 40 && trun(t).isPlaying; i++) {
          await intro(t);
          await right(t);
          run = trun(t);
          if (run.section != section && run.isPlaying) {
            section = run.section;
            await shot(t, '25_section_$section');
          }
        }
        await idle(t, 2000);
        check(trun(t).status == 'won', 'long deck not won: ${trun(t).status} ${trun(t).score}/${trun(t).goal}');
        await shot(t, '26_long_summary');
        log('summary texts: ${texts()}');
        await closeSummary(t);
        await shot(t, '27_long_end');
        check(!has(find.text('Arkadaşına meydan oku')), 'own deck run offers a challenge');
      });

      await step('own_streak', () async {
        await home(t);
        await tapWait(t, find.text('Seri'), ms: 2500);
        await tapWait(t, find.text('Kategori seçerek oyna'), ms: 2500);
        await scrollTo(t, find.text('Uzun deste'));
        await shot(t, '30_catalog_own');
        await tapWait(t, find.text('Uzun deste'), ms: 3500);
        await shot(t, '31_own_streak');
        for (var i = 0; i < 4; i++) {
          await guess(t, correct: true);
        }
        check(srun(t).score == 4, 'own streak score ${srun(t).score}');
        await guess(t, correct: false);
        await shot(t, '32_own_streak_mistake');
        await tapWait(t, find.text('Turu bitir'), ms: 2500);
        await shot(t, '33_own_streak_summary');
        await closeSummary(t);
      });

      await step('invite_out', () async {
        await home(t);
        await go(t, '/home/decks');
        await tapWait(t, find.text('Uzun deste'), ms: 2500);
        await fill(t, 'Kullanıcı adı', 'yok-boyle-biri');
        await tapWait(t, find.text('Davet et'), ms: 200);
        await waitFor(t, find.textContaining('oyuncu yok'));
        await shot(t, '40_invite_unknown');
        await fill(t, 'Kullanıcı adı', buddy);
        await tapWait(t, find.text('Davet et'), ms: 2500);
        check(has(find.text('bekliyor')), 'invite not listed as waiting');
        await shot(t, '41_invite_sent');
        log(await host(t, 'buddy_accept_invite'));
        await home(t);
        await go(t, '/home/deck-invites');
        await shot(t, '42_invites_sent');
        check(has(find.text('kabul etti')), 'accepted invite not shown: ${texts()}');
        await tapWait(t, find.text('Geri al'), ms: 2500);
        check(has(find.text('geri alındı')) || !has(find.text('kabul etti')), 'revoke not shown: ${texts()}');
        await shot(t, '43_invite_revoked');
        log(await host(t, 'buddy_lost_deck'));
      });

      await step('invite_in', () async {
        log(await host(t, 'buddy_invites $name'));
        await home(t);
        await scrollTo(t, find.text('Kendi destelerin'));
        check(has(find.text('1 davet')), 'no invite badge on home: ${texts()}');
        await shot(t, '50_home_invite');
        log('notification: ${await host(t, 'notification')}');
        await go(t, '/home/deck-invites');
        await shot(t, '51_invites_in');
        await tapWait(t, find.text('Dost destesi'), ms: 2500);
        await shot(t, '52_invite_preview');
        await tapWait(t, find.text('Kabul et'), ms: 2500);
        await home(t);
        await go(t, '/home/decks');
        check(has(find.text('Dost destesi')), 'shared deck not listed');
        await shot(t, '53_shared_listed');
        await tapWait(t, find.text('Dost destesi'), ms: 2500);
        check(!has(find.text('Düzenle')), 'shared deck can be edited');
        await scrollTo(t, find.text('Bildir'));
        await tapWait(t, find.text('Bildir'), ms: 1200);
        await shot(t, '54_report_dialog');
        await tapWait(t, find.text('Vazgeç'), ms: 800);
        await scrollTo(t, find.textContaining('kişisini engelle'));
        await tapWait(t, find.textContaining('kişisini engelle'), ms: 1200);
        await shot(t, '55_block_dialog');
        await tapWait(t, find.widgetWithText(FilledButton, 'Engelle'), ms: 2500);
        log(await host(t, 'buddy_invite_refused $name'));
        await go(t, '/home/deck-invites');
        await scrollTo(t, find.text('Kaldır'));
        await shot(t, '56_blocked');
        await tapWait(t, find.text('Kaldır'), ms: 2500);
        check(!has(find.text('Engellediklerin')), 'unblock did not clear the list');
      });

      await step('deck_win', () async {
        await home(t);
        await tapWait(t, find.text('Zaman Çizgisi'), ms: 2500);
        if (has(find.text('Yeni tur'))) await go(t, '/home/timeline');
        await tapWait(t, find.text('Kategori seçerek oyna'), ms: 2500);
        await shot(t, '60_catalog');
        await tapWait(t, find.text('Futbol'), ms: 900);
        await tapWait(t, find.text('Galatasaray'), ms: 900);
        await shot(t, '61_galatasaray');
        await tapWait(t, find.widgetWithIcon(ListTile, Icons.style), ms: 1200);
        await shot(t, '62_attribute');
        await tapWait(t, find.text('Kulüpte atılan gol'), ms: 3500);
        await intro(t);
        for (var i = 0; i < 10 && trun(t).isPlaying; i++) {
          await right(t);
        }
        await idle(t, 1000);
        check(trun(t).status == 'won' && trun(t).score == 8, 'deck run: ${trun(t).status} ${trun(t).score}');
        await shot(t, '63_deck_won');
        await tapWait(t, find.text('Arkadaşına meydan oku'), ms: 3000);
        await shot(t, '64_challenge_new');
        await fill(t, 'Kullanıcı adı', buddy);
        await tapWait(t, find.text('Gönder'), ms: 2500);
        await shot(t, '65_challenge_sent');
        final lists = await box(t).read(socialApiProvider).lists();
        myCode = lists.sent.first.code;
        log(await host(t, 'buddy_plays $myCode'));
        await home(t);
        await go(t, '/home/challenges/$myCode');
        await shot(t, '66_challenge_result');
        check(has(find.text(buddy)), 'buddy entry not listed: ${texts()}');
      });

      await step('challenge_in', () async {
        final code = await host(t, 'buddy_challenges $name');
        await home(t);
        box(t).invalidate(challengeListsProvider);
        await idle(t, 1500);
        check(has(find.text('1 yeni')), 'no challenge badge: ${texts()}');
        await shot(t, '70_home_challenge');
        log('notification: ${await host(t, 'notification')}');
        await go(t, '/home/challenges');
        await shot(t, '71_challenges');
        await go(t, '/home/challenges/$code');
        await tapWait(t, find.textContaining('Kabul et ve oyna'), ms: 3500);
        await shot(t, '72_challenge_run');
        final c = await box(t).read(socialApiProvider).get(code);
        final id = c.myEntry!.runId;
        for (var i = 0; i < 2; i++) {
          await guess(t, correct: true, id: id);
        }
        for (var i = 0; i < 8 && srun(t, id).isPlaying; i++) {
          await guess(t, correct: !canBeWrong(t, id), id: id);
        }
        await tapWait(t, find.text('Turu bitir'), ms: 2500);
        await closeSummary(t);
        await shot(t, '73_challenge_end');
        await tapWait(t, find.text('Sonucu gör'), ms: 2500);
        await shot(t, '74_challenge_result');
        check(has(find.textContaining('Kazandın')) || has(find.textContaining('Kaybettin')) || has(find.textContaining('Berabere')),
            'no challenge outcome: ${texts()}');
      });

      await step('limits', () async {
        // streak: 3 hints and 3 swaps at most, 3 continues at most
        await home(t);
        await tapWait(t, find.text('Seri'), ms: 2500);
        await tapWait(t, find.text('Kategori seçerek oyna'), ms: 2500);
        await tapWait(t, find.text('Futbol'), ms: 900);
        await shot(t, '80_category_all');
        await tapWait(t, find.byIcon(Icons.play_arrow).first, ms: 1500); // the whole category
        if (has(find.text('Rastgele'))) await tapWait(t, find.text('Kulüpte atılan gol'), ms: 3500);
        await idle(t, 1500);
        for (var i = 0; i < 3; i++) {
          await tapWait(t, find.text('Kartı değiştir'), ms: 2000);
        }
        check(srun(t).swapsLeft == 0, 'swaps left ${srun(t).swapsLeft}');
        await shot(t, '81_swaps_used');
        final balance = await coins(t);
        await t.tap(find.text('Kartı değiştir').first, warnIfMissed: false);
        await idle(t, 1500);
        check(await coins(t) == balance, 'a 4th swap took jeton');
        for (var i = 0; i < 3; i++) {
          await tapWait(t, find.text('Cevabı göster'), ms: 2000);
          await guess(t, correct: true);
        }
        check(srun(t).hintsLeft == 0, 'hints left ${srun(t).hintsLeft}');
        await shot(t, '82_hints_used');
        var continues = 0;
        for (var i = 0; i < 30; i++) {
          if (srun(t).isPlaying) {
            if (srun(t).current == null) break;
            await guess(t, correct: !canBeWrong(t));
          } else if (srun(t).canContinue) {
            if (continues == 0) await shot(t, '83_continue_offer');
            await tapWait(t, find.textContaining('jetonla devam et'), ms: 2500);
            continues++;
          } else {
            break;
          }
        }
        check(continues == 3, 'continues used $continues (cards may have run out)');
        await idle(t, 1500);
        await shot(t, '84_limits_summary');
        await closeSummary(t);
        await shot(t, '85_limits_end');
        check(!has(find.textContaining('jetonla devam et')), 'a 4th continue is offered');
      });

      await step('buy_deck', () async {
        await home(t);
        await tapWait(t, find.text('Zaman Çizgisi'), ms: 2500);
        if (!has(find.text('Kategori seçerek oyna'))) throw TestFailure('no start buttons: ${texts()}');
        await tapWait(t, find.text('Kategori seçerek oyna'), ms: 2500);
        await tapWait(t, find.text('Futbol'), ms: 900);
        await tapWait(t, find.text('Fenerbahçe'), ms: 900);
        await shot(t, '90_locked');
        final before = await coins(t);
        await tapWait(t, find.text('20 jeton'), ms: 1200);
        await shot(t, '91_buy_dialog');
        await tapWait(t, find.text('20 jetonla al'), ms: 3000);
        await shot(t, '92_bought');
        check(await coins(t) == before - 20, 'deck price not 20');
        check(has(find.byIcon(Icons.style)), 'bought deck is not owned');
        await tapWait(t, find.widgetWithIcon(ListTile, Icons.style), ms: 1500);
        await tapWait(t, find.text('Doğum tarihi'), ms: 3500);
        await intro(t);
        await right(t);
        await shot(t, '93_bought_run');
        await home(t);
        await shot(t, '94_home_playing');
        check(has(find.text('Devam et')), 'the run being played is not offered on home');
      });

      await step('no_jeton', () async {
        await host(t, 'coins $name 0');
        box(t).invalidate(coinsProvider);
        await go(t, '/home/timeline');
        await tapWait(t, find.text('Kartı değiştir'), ms: 1500);
        await shot(t, '95_no_jeton');
        check(has(find.text('Yeterli jetonun yok.')), 'no "not enough jeton" message: ${texts()}');
        await host(t, 'coins $name 60');
        box(t).invalidate(coinsProvider);
      });

      await step('offline', () async {
        await go(t, '/home/timeline');
        await idle(t, 4500); // the snack bar of the step before
        await host(t, 'offline');
        final run = trun(t);
        await dragTo(t, run, rightSlot(run));
        await shot(t, '100_offline_move');
        check(has(find.textContaining('Sunucuya ulaşılamadı')), 'no offline message after a move: ${texts()}');
        check(trun(t).current?.id == run.current?.id, 'the card changed while offline');
        box(t).read(routerProvider).go('/home');
        await idle(t, 1000);
        box(t).invalidate(homeProvider);
        await idle(t, 3000);
        await shot(t, '101_offline_home');
        log('offline home: ${texts()}');
        await go(t, '/home/decks');
        await shot(t, '102_offline_decks');
        check(has(find.text('Tekrar dene')) || has(find.textContaining('ulaşılamadı')), 'own decks offline: ${texts()}');
        await go(t, '/home/daily');
        await shot(t, '103_offline_daily');
        await host(t, 'online');
        await home(t);
        await go(t, '/home/timeline', ms: 3500);
        await right(t);
        await shot(t, '104_online_again');
      });

      await step('background', () async {
        await go(t, '/home/timeline');
        final before = trun(t).score;
        await host(t, 'background 8', seconds: 90);
        await idle(t, 2000);
        check(trun(t).score == before, 'run changed in the background');
        await right(t);
        await shot(t, '110_after_background');
        for (var i = 0; i < 10 && trun(t).isPlaying; i++) {
          await right(t);
        }
        check(trun(t).status == 'won', 'run after background: ${trun(t).status}');
        await shot(t, '111_won_after_background');
      });

      await step('deep_link', () async {
        if (myCode.isEmpty) myCode = (await box(t).read(socialApiProvider).lists()).sent.first.code;
        await home(t);
        await host(t, 'deeplink $myCode', seconds: 90);
        await idle(t, 3000);
        await shot(t, '120_deep_link');
        check(has(find.textContaining(myCode)), 'link did not open the challenge: ${texts()}');
        await home(t);
        await go(t, '/home/challenges');
        await fill(t, 'Kodla katıl', 'YOKKOD');
        await tapWait(t, find.text('Aç'), ms: 2500);
        await shot(t, '121_bad_code');
        log('bad code: ${texts()}');
      });

      await step('plus_off', () async {
        await host(t, 'plus $name off');
        box(t).invalidate(ownDecksProvider);
        await home(t);
        await shot(t, '130_home_no_plus');
        check(!has(find.text('Günlük hediyen hazır')), 'gift without Plus');
        await go(t, '/home/decks');
        await shot(t, '131_decks_locked');
        check(has(find.text('Plus ile deste yap')), 'new deck without Plus');
        await tapWait(t, find.text('Uzun deste'), ms: 2500);
        await shot(t, '132_deck_locked');
        check(has(find.text('Oynamak için Plus gerekir.')), 'own deck playable without Plus: ${texts()}');
        // deleting still works
        await scrollTo(t, find.text('Sil'));
        await tapWait(t, find.widgetWithText(OutlinedButton, 'Sil'), ms: 1000);
        await shot(t, '133_delete_dialog');
        await tapWait(t, find.widgetWithText(FilledButton, 'Sil'), ms: 2500);
        check(!has(find.text('Uzun deste')), 'deleted deck still listed');
      });

      await step('login_errors', () async {
        await home(t);
        await go(t, '/home/login');
        await shot(t, '140_login');
        final fields = find.byType(TextField);
        await t.enterText(fields.at(0), 'yok-boyle-biri');
        await t.enterText(fields.at(1), 'yanlis-sifre-1');
        await t.testTextInput.receiveAction(TextInputAction.done);
        await idle(t, 2500);
        await shot(t, '141_login_error');
        log('login error: ${texts()}');
        await go(t, '/home/profile/claim');
        await tapWait(t, find.widgetWithText(FilledButton, 'Kaydet'), ms: 1000);
        check(has(find.text('Geçerli bir e-posta adresi gir.')), 'claim without email');
        await shot(t, '142_claim');
        await home(t);
      });
    } catch (e) {
      _issues.add('stopped: $e');
      log('FAIL stopped: ${'$e'.split('\n').take(3).join(' | ')}');
    } finally {
      FlutterError.onError = original;
      for (final issue in _issues) {
        log('ISSUE $issue');
      }
      log('DONE issues=${_issues.length}');
    }
  }, timeout: const Timeout(Duration(minutes: 40)));
}
