// Device walkthrough of the jeton / joker / catalog / archive / store flows (10.8g, 11.4) against the backend the build
// points at (API_URL). Not a unit test: it drives the real app on a phone and logs `LUTEST` lines to logcat
// (STEP / PASS / FAIL / SHOT / ISSUE / DONE); tool/device_flow.sh takes a screenshot at every SHOT.
// Every run on a cleared app creates a new guest on that backend.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:lineup/main.dart' as app;

final _issues = <String>[];

void log(String text) => debugPrint('LUTEST $text');

/// Pumps real time for [ms] (network, timers and animations keep running).
Future<void> idle(WidgetTester t, [int ms = 800]) async {
  for (var i = 0; i < ms ~/ 100; i++) {
    await t.pump(const Duration(milliseconds: 100));
  }
}

Future<void> waitFor(WidgetTester t, Finder f, {int seconds = 20}) async {
  final end = DateTime.now().add(Duration(seconds: seconds));
  while (DateTime.now().isBefore(end)) {
    await t.pump(const Duration(milliseconds: 200));
    if (f.evaluate().isNotEmpty) return;
  }
  throw TestFailure('not found within ${seconds}s: ${f.describeMatch(Plurality.one)}');
}

bool has(Finder f) => f.evaluate().isNotEmpty;

/// Asks the host watcher for a screenshot and holds the frame meanwhile.
Future<void> shot(WidgetTester t, String name) async {
  await idle(t, 600);
  log('SHOT $name');
  await idle(t, 2500);
}

Future<void> tapWait(WidgetTester t, Finder f, {int ms = 1200}) async {
  await waitFor(t, f);
  await t.ensureVisible(f.first);
  await idle(t, 200);
  await t.tap(f.first, warnIfMissed: false);
  await idle(t, ms);
}

Future<void> step(String name, Future<void> Function() body) async {
  log('STEP $name');
  try {
    await body();
    log('PASS $name');
  } catch (e) {
    _issues.add('$name: $e');
    log('FAIL $name: ${'$e'.split('\n').take(3).join(' | ')}');
  }
}

/// Every visible text, for the log when something is not where it should be.
String texts() => find
    .byType(Text)
    .evaluate()
    .map((e) => (e.widget as Text).data ?? (e.widget as Text).textSpan?.toPlainText() ?? '')
    .where((s) => s.trim().isNotEmpty)
    .take(40)
    .join(' ¦ ');

/// Closes the top route (a sheet, a dialog or a page) like the system back button.
Future<void> popTop(WidgetTester t) async {
  await t.state<NavigatorState>(find.byType(Navigator).first).maybePop();
  await idle(t, 1200);
}

bool atHome() => has(find.text('Meydan okumalar')) && has(find.text('GÜNLÜK BULMACA', skipOffstage: false)) ||
    has(find.textContaining('GÜNLÜK BULMACA #'));

/// Taps the joker whose label is [label] (it shows "price jeton · n kaldı" below).
Future<void> joker(WidgetTester t, String label) => tapWait(t, find.text(label), ms: 2500);

/// Back to the menu, scrolled to the top (the jeton / profile buttons live in its header).
Future<void> backHome(WidgetTester t) async {
  for (var i = 0; i < 6 && !atHome(); i++) {
    await popTop(t);
  }
  if (!atHome()) throw TestFailure('could not get back home: ${texts()}');
  await t.fling(find.byType(Scrollable).first, const Offset(0, 2000), 4000);
  await idle(t, 1000);
}

const _endTitles = ['Çizgiyi tamamladın!', 'Yanlış yer!', 'Tur bitti', 'Kartlar bitti'];
bool timelineOver() => _endTitles.any((s) => has(find.text(s)));

/// Drags the card in the hand up by [dy] and waits for the server's answer.
Future<void> place(WidgetTester t, double dy) async {
  final hand = find.byKey(const ValueKey('home'));
  await waitFor(t, hand);
  await t.drag(hand, Offset(0, -dy), touchSlopY: 20);
  await idle(t, 600);
  for (var i = 0; i < 40 && has(find.text('Kontrol ediliyor...')); i++) {
    await idle(t, 200);
  }
  await idle(t, 700);
}

/// Plays a Timeline run to its end with moves spread over the line.
Future<void> playTimeline(WidgetTester t, {int maxMoves = 30}) async {
  final drops = [120.0, 220.0, 320.0, 180.0, 400.0, 260.0];
  for (var i = 0; i < maxMoves && !timelineOver(); i++) {
    await place(t, drops[i % drops.length]);
  }
}

bool streakOver() => has(find.textContaining('Yeni tur')) || has(find.textContaining('jetonla devam'));

Future<void> playStreak(WidgetTester t, {int maxGuesses = 40}) async {
  for (var i = 0; i < maxGuesses && !streakOver(); i++) {
    final up = find.widgetWithIcon(FilledButton, Icons.arrow_upward);
    if (!has(up)) break;
    await t.tap(up.first, warnIfMissed: false);
    await idle(t, 1500);
  }
}

/// Ends a run stopped by a mistake (no more continues wanted).
Future<void> endRun(WidgetTester t) async {
  if (has(find.text('Turu bitir'))) await tapWait(t, find.text('Turu bitir'), ms: 1200);
}

/// A Streak run left over from an earlier run (or started by the catalog step): play it out and close its timeline
/// page, so the screen shows the intro (or the end panel) again.
Future<void> finishStreak(WidgetTester t) async {
  if (!has(find.widgetWithIcon(FilledButton, Icons.arrow_upward))) return;
  await playStreak(t);
  await endRun(t);
  await waitFor(t, find.text('Serinin kartları'), seconds: 10);
  await idle(t, 600);
  await tapWait(t, find.widgetWithText(FilledButton, 'Tamam'), ms: 1200);
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('device flow', (t) async {
    final original = FlutterError.onError;
    FlutterError.onError = (details) {
      final text = details.exceptionAsString().split('\n').first;
      _issues.add('flutter error: $text');
      log('ISSUE flutter error: $text');
    };
    try {
      await (await SharedPreferences.getInstance()).setBool('intro_seen', true); // intro: release_flow_test
      app.main();
      await idle(t, 3000);

      await step('consent → guest (or the guest of an earlier run)', () async {
        for (var i = 0; i < 150 && !has(find.text('Okudum, onaylıyorum')) && !has(find.byTooltip('Jeton')); i++) {
          await idle(t, 200);
        }
        await idle(t, 1500);
        if (has(find.text('Okudum, onaylıyorum'))) {
          await shot(t, '01_consent');
          await tapWait(t, find.text('Okudum, onaylıyorum'), ms: 400);
          await tapWait(t, find.widgetWithText(FilledButton, 'Devam'), ms: 2000);
        }
        await waitFor(t, find.byTooltip('Jeton'), seconds: 30);
        await shot(t, '02_home');
        log('home texts: ${texts()}');
      });

      await step('store', () async {
        await backHome(t);
        await tapWait(t, find.byTooltip('Jeton'), ms: 2500);
        await waitFor(t, find.text('Mağaza'));
        await shot(t, '03_store');
        log('store texts: ${texts()}');
        await tapWait(t, find.text('Geçmiş'), ms: 2000);
        await shot(t, '04_store_history');
        log('history texts: ${texts()}');
        await popTop(t);
        await t.scrollUntilVisible(find.text('Line Up Plus'), 300, scrollable: find.byType(Scrollable).first);
        await idle(t, 600);
        await shot(t, '05_store_plus');
        await backHome(t);
      });

      await step('timeline: joker, play, continue with jeton', () async {
        await backHome(t);
        await tapWait(t, find.text('Zaman Çizgisi'), ms: 2000);
        await shot(t, '06_timeline_start');
        await tapWait(t, find.textContaining('Karışık oyna'), ms: 3000);
        await place(t, 300); // the intro: start card onto the empty line
        await shot(t, '07_timeline_board');
        await joker(t, 'Kartı değiştir');
        await waitFor(t, find.textContaining('2 kaldı'));
        await shot(t, '07b_timeline_swapped');
        await joker(t, 'Yerini göster');
        await waitFor(t, find.textContaining('Joker: '));
        await shot(t, '08_timeline_joker');
        log('hint: ${(find.textContaining('Joker: ').evaluate().first.widget as Text).data}');
        await playTimeline(t);
        await shot(t, '09_timeline_end');
        log('end texts: ${texts()}');
        final cont = find.textContaining('jetonla devam et');
        if (has(cont)) {
          await tapWait(t, cont, ms: 3000);
          await shot(t, '10_timeline_continued');
          if (timelineOver()) throw TestFailure('still over after the jeton continue: ${texts()}');
          await playTimeline(t);
          await shot(t, '11_timeline_end2');
          await endRun(t);
          await shot(t, '11b_timeline_given_up');
        } else {
          log('no jeton continue offered (won or cannot continue)');
        }
        await backHome(t);
      });

      await step('streak: joker + play', () async {
        await backHome(t);
        await tapWait(t, find.text('Seri'), ms: 2500);
        if (!has(find.textContaining('Karışık oyna'))) {
          await finishStreak(t);
          await backHome(t);
          await tapWait(t, find.text('Seri'), ms: 2500);
        }
        await tapWait(t, find.textContaining('Karışık oyna'), ms: 3000);
        await waitFor(t, find.widgetWithIcon(FilledButton, Icons.arrow_upward));
        await shot(t, '12_streak_board');
        await joker(t, 'Cevabı göster');
        await waitFor(t, find.textContaining('Joker: sıradaki kart'));
        await shot(t, '13_streak_joker');
        // the first guess by throwing the card up (the swipe), the rest with the buttons
        await t.drag(find.text('????'), const Offset(0, -220), touchSlopY: 20);
        await idle(t, 2000);
        await playStreak(t);
        final streakCont = find.textContaining('jetonla devam et');
        if (has(streakCont)) {
          await shot(t, '13b_streak_mistake');
          await tapWait(t, streakCont, ms: 3000);
          await shot(t, '13c_streak_continued');
          if (streakOver()) throw TestFailure('still over after the jeton continue: ${texts()}');
          await playStreak(t);
        }
        await endRun(t);
        await waitFor(t, find.text('Serinin kartları'), seconds: 10);
        await idle(t, 800);
        await shot(t, '14_streak_timeline');
        log('streak timeline texts: ${texts()}');
        await tapWait(t, find.widgetWithText(FilledButton, 'Tamam'), ms: 1200);
        await shot(t, '14b_streak_end');
        log('streak end texts: ${texts()}');
        await backHome(t);
      });

      await step('catalog: category, locked deck, deck run', () async {
        await backHome(t);
        await tapWait(t, find.text('Seri'), ms: 2500);
        if (!has(find.text('Kategori seçerek oyna'))) {
          await finishStreak(t);
          await backHome(t);
          await tapWait(t, find.text('Seri'), ms: 2500);
        }
        await tapWait(t, find.text('Kategori seçerek oyna'), ms: 3000);
        await waitFor(t, find.text('Deste seç'));
        await idle(t, 1500);
        await shot(t, '15_catalog');
        log('catalog texts: ${texts()}');
        await tapWait(t, find.byIcon(Icons.chevron_right), ms: 1200); // first category
        await shot(t, '16_category');
        await tapWait(t, find.byIcon(Icons.chevron_right), ms: 1200); // its first sub-category
        await shot(t, '17_decks');
        log('decks texts: ${texts()}');
        if (has(find.byIcon(Icons.lock_outline))) {
          await tapWait(t, find.byIcon(Icons.lock_outline), ms: 1200);
          await shot(t, '17b_buy_dialog');
          await tapWait(t, find.text('Vazgeç'), ms: 800);
        }
        await tapWait(t, find.widgetWithIcon(ListTile, Icons.style), ms: 1500); // an owned deck
        if (has(find.text('Rastgele'))) {
          await shot(t, '18_attribute');
          await tapWait(t, find.text('Rastgele'), ms: 4000);
        }
        if (has(find.text('Deste seç'))) throw TestFailure('deck tap did not start a run: ${texts()}');
        await shot(t, '18b_deck_run');
        log('deck run texts: ${texts()}');
        await finishStreak(t); // leave no run behind for the next test run
        await backHome(t);
      });

      await step('own decks page', () async {
        await backHome(t);
        await t.scrollUntilVisible(find.text('Kendi destelerin'), 300, scrollable: find.byType(Scrollable).first);
        await tapWait(t, find.text('Kendi destelerin'), ms: 2500);
        await shot(t, '18c_own_decks');
        log('own decks texts: ${texts()}');
        await backHome(t);
      });

      await step('daily puzzle: attempts', () async {
        await backHome(t);
        await tapWait(t, find.textContaining('GÜNLÜK BULMACA'), ms: 3000);
        await shot(t, '19_daily');
        for (var i = 0; i < 5 && has(find.text('Kontrol et')); i++) {
          await tapWait(t, find.text('Kontrol et'), ms: 2500);
        }
        await shot(t, '20_daily_done');
        log('daily texts: ${texts()}');
      });

      await step('archive: unlock with jeton', () async {
        if (!has(find.byTooltip('Geçmiş bulmacalar'))) {
          await backHome(t);
          await tapWait(t, find.textContaining('GÜNLÜK BULMACA'), ms: 3000);
        }
        await tapWait(t, find.byTooltip('Geçmiş bulmacalar'), ms: 3000);
        await shot(t, '21_archive');
        log('archive texts: ${texts()}');
        final locked = find.byIcon(Icons.lock_outline);
        if (has(locked)) {
          await tapWait(t, locked, ms: 1200);
          await shot(t, '22_archive_dialog');
          await tapWait(t, find.widgetWithText(FilledButton, 'Aç'), ms: 3500);
          await shot(t, '23_archive_opened');
          log('archive opened texts: ${texts()}');
        } else {
          log('no locked archive puzzle');
        }
        await backHome(t);
      });

      await step('profile + challenges', () async {
        await backHome(t);
        await tapWait(t, find.byTooltip('Profil'), ms: 2500);
        await shot(t, '24_profile');
        await t.scrollUntilVisible(find.text('Hesap'), 400, scrollable: find.byType(Scrollable).first);
        await idle(t, 600);
        await shot(t, '25_profile_bottom');
        await backHome(t);
        await tapWait(t, find.text('Meydan okumalar'), ms: 2500);
        await shot(t, '26_challenges');
        await backHome(t);
        await tapWait(t, find.byTooltip('Jeton'), ms: 2500);
        await tapWait(t, find.text('Geçmiş'), ms: 2000);
        await shot(t, '27_history_final');
        log('final history: ${texts()}');
      });
    } finally {
      FlutterError.onError = original;
      for (final issue in _issues) {
        log('ISSUE $issue');
      }
      log('DONE issues=${_issues.length}'); // last line: the host watcher stops here
    }
  }, timeout: const Timeout(Duration(minutes: 20)));
}
