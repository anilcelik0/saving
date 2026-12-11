// Device walkthrough before the first release build (run by tool/device_flow2.py OUT --target
// integration_test/release_flow_test.dart): Kum theme screens, the game rules of a Timeline run (12 cards, line of 9,
// show-place joker places the card by itself, swap, continue puts the missed card in place) and of a Streak run, the
// own deck rules dialog, username change, card preview, joker packs (held jokers used before jeton), offline play
// with a held joker and jeton swap / continue and the upload when back online, and the launcher icon.

import 'dart:math';

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:lineup/core/providers.dart';
import 'package:lineup/features/billing/coins_data.dart';
import 'package:lineup/features/catalog/catalog_data.dart';
import 'package:lineup/features/home/home_data.dart';
import 'package:lineup/features/offline/offline_sync.dart';
import 'package:lineup/features/streak/streak_controller.dart';
import 'package:lineup/features/timeline/timeline_controller.dart';
import 'package:lineup/main.dart' as app;
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'phase11_flow_test.dart'
    show
        box,
        canBeWrong,
        check,
        closeSummary,
        coins,
        go,
        guess,
        has,
        home,
        host,
        idle,
        intro,
        issues,
        loadValues,
        log,
        right,
        scrollTo,
        shot,
        srun,
        step,
        tapWait,
        texts,
        trun,
        waitFor,
        waitTrue,
        wrong;

/// Show-place joker: the place lights up, then the card goes there by itself and scores.
Future<void> autoJoker(WidgetTester t, {String? id}) async {
  final before = trun(t, id);
  await tapWait(t, find.byTooltip('Yerini göster'), ms: 300);
  await waitTrue(t, () {
    final v = box(t).read(timelineProvider(id)).value;
    return v != null && !v.busy && v.run!.score == before.score + 1;
  }, 'joker card placed by itself', seconds: 15);
  await idle(t, 700);
  final after = trun(t, id);
  check(after.hintsLeft == before.hintsLeft - 1, 'joker not counted (${before.hintsLeft} -> ${after.hintsLeft})');
  check(after.line.any((c) => c.id == before.current!.id) || after.section > before.section,
      'the joker card is not on the line');
}

/// Taps [card] text: the preview opens with the whole card; a tap anywhere closes it.
Future<void> preview(WidgetTester t, Finder card, String name) async {
  await tapWait(t, card, ms: 900);
  check(has(find.text('Kapatmak için dokun')), 'card preview did not open ($name)');
  await shot(t, name);
  await t.tapAt(const Offset(40, 120));
  await idle(t, 800);
  check(!has(find.text('Kapatmak için dokun')), 'card preview did not close ($name)');
}

/// Swap, a right move, a mistake and a jeton continue, then right moves to the end: checks the Timeline rules.
Future<void> playTimelineRules(WidgetTester t, String prefix, {String? id}) async {
  var run = trun(t, id);
  check(run.goal == 8 && run.target == 9, 'line rules: goal ${run.goal}, target ${run.target} (want 8 / 9)');
  await autoJoker(t, id: id);
  await shot(t, '${prefix}_1_joker_placed');
  final swapFrom = trun(t, id).current!.id;
  await tapWait(t, find.byTooltip('Kartı değiştir'), ms: 2000);
  run = trun(t, id);
  check(run.current!.id != swapFrom && run.swapsLeft == 2, 'swap: same card or not counted (${run.swapsLeft} left)');
  await right(t, id: id);
  final scoreBefore = trun(t, id).score;
  await wrong(t, id: id);
  await shot(t, '${prefix}_2_continue_offer');
  check(trun(t, id).canContinue, 'no continue after a mistake');
  await tapWait(t, find.textContaining('jetonla devam et'), ms: 3000);
  run = trun(t, id);
  check(run.score == scoreBefore + 1 && run.continuesUsed == 1,
      'continue did not place / score the missed card (score $scoreBefore -> ${run.score})');
  for (var i = 0; i < 12 && trun(t, id).isPlaying && trun(t, id).current != null; i++) {
    await right(t, id: id);
  }
  run = trun(t, id);
  await idle(t, 1500);
  await shot(t, '${prefix}_3_end');
  check(run.status == 'won' && run.score == 8 && run.line.length == 9,
      'end: ${run.status}, score ${run.score}, line ${run.line.length} (want won / 8 / 9)');
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('release flow', (t) async {
    final original = FlutterError.onError;
    FlutterError.onError = (details) {
      final text = details.exceptionAsString().split('\n').first;
      issues.add('flutter error: $text');
      log('ISSUE flutter error: $text');
    };
    try {
      loadValues();
      await (await SharedPreferences.getInstance()).remove('intro_seen'); // first launch: the intro opens by itself
      app.main();
      await idle(t, 3000);
      await step('intro', () async {
        await waitFor(t, find.text("Line Up'a hoş geldin"), seconds: 40);
        await shot(t, '00_intro_1');
        for (var i = 2; i <= 5; i++) {
          await tapWait(t, find.widgetWithText(FilledButton, 'İleri'), ms: 700);
          await shot(t, '00_intro_$i');
        }
        await tapWait(t, find.widgetWithText(FilledButton, 'Başla'), ms: 1500);
        check(!has(find.text('Jokerler ve desteler')), 'intro did not close');
        check((await SharedPreferences.getInstance()).getBool('intro_seen') == true, 'intro not remembered');
      });
      await waitFor(t, find.byTooltip('Jeton'), seconds: 40);
      var me = await box(t).read(apiClientProvider).get('auth/me/') as Map<String, dynamic>;
      var name = me['username'] as String;
      log('me $name guest=${me['is_guest']}');
      log('decks unlocked: ${await host(t, 'prepare_release $name')}');
      box(t).invalidate(homeProvider);
      box(t).invalidate(offlineSyncProvider);
      final pack = await box(t).read(offlineSyncProvider.future);
      log('offline pack: ${pack?.decks.length} decks, ${pack?.coins} jeton, prices ${pack?.prices}');
      check((pack?.decks.length ?? 0) >= 4, 'offline pack not downloaded');

      await step('theme', () async {
        await home(t);
        await shot(t, '01_home');
        await go(t, '/home/store');
        await shot(t, '02_store');
        await go(t, '/home/profile');
        await shot(t, '03_profile');
      });

      await step('timeline_rules', () async {
        await home(t);
        await go(t, '/home/timeline'); // the screen keeps the run's provider alive
        await box(t).read(timelineProvider(null).notifier).start(scope: const RunScope(random: true, name: 'Rastgele'));
        await idle(t, 3000);
        await intro(t);
        await shot(t, '10_timeline_start');
        await preview(t, find.textContaining(trun(t).line.first.title), '10a_preview_line_card');
        await preview(t, find.textContaining(trun(t).current!.title).last, '10b_preview_hand_card');
        await playTimelineRules(t, '11_timeline');
        check(has(find.textContaining('meydan oku')), 'no challenge button online');
        await closeSummary(t);
      });

      await step('streak_rules', () async {
        await home(t);
        await go(t, '/home/streak');
        await box(t).read(streakProvider(null).notifier).start(scope: const RunScope(random: true, name: 'Rastgele'));
        await idle(t, 3000);
        await shot(t, '20_streak_start');
        await preview(t, find.textContaining(srun(t).current!.title).last, '20a_preview_streak_card');
        await tapWait(t, find.byTooltip('Cevabı göster'), ms: 2000);
        check(srun(t).hintsLeft == 2, 'streak hint not counted');
        await shot(t, '21_streak_hint');
        await guess(t, correct: true);
        await guess(t, correct: true);
        for (var i = 0; i < 10 && srun(t).isPlaying && !canBeWrong(t); i++) {
          await guess(t, correct: true);
        }
        final score = srun(t).score;
        await guess(t, correct: false);
        check(!srun(t).isPlaying && srun(t).score == score, 'a wrong guess did not stop the streak / changed the score');
        await shot(t, '22_streak_mistake');
        await tapWait(t, find.text('Turu bitir'), ms: 2500);
        await shot(t, '23_streak_end');
        await closeSummary(t);
      });

      await step('deck_rules', () async {
        await (await SharedPreferences.getInstance()).remove('own_deck_rules_accepted');
        await home(t);
        await go(t, '/home/decks');
        await tapWait(t, find.text('Yeni deste'), ms: 1200);
        check(has(find.text('Deste kuralları')), 'no rules dialog before the first deck');
        await shot(t, '30_deck_rules');
        await tapWait(t, find.text('Vazgeç'), ms: 1000);
        check(!has(find.text('Kart ekle')), 'editor opened after "Vazgeç"');
        await tapWait(t, find.text('Yeni deste'), ms: 1200);
        await tapWait(t, find.text('Kabul ediyorum'), ms: 2000);
        check(has(find.text('Kart ekle')), 'editor did not open after accepting: ${texts()}');
        await shot(t, '31_deck_editor');
        await go(t, '/home/decks');
        await tapWait(t, find.text('Yeni deste'), ms: 2000);
        check(!has(find.text('Deste kuralları')), 'rules asked again after accepting');
        await go(t, '/home/decks');
      });

      await step('username', () async {
        if (me['is_guest'] == true) {
          // a guest saves the account first (username change is for saved accounts)
          final tag = Random().nextInt(1 << 30);
          await go(t, '/home/profile/claim');
          final fields = find.byType(TextField);
          await t.enterText(fields.at(1), 'lineup.devtest.$tag@example.invalid');
          await t.enterText(fields.at(2), 'Deneme-Cihaz-2026');
          await t.enterText(fields.at(3), 'Deneme-Cihaz-2026');
          await idle(t, 300);
          await tapWait(t, find.widgetWithText(FilledButton, 'Kaydet'), ms: 3500);
          log('account saved as lineup.devtest.$tag@example.invalid / Deneme-Cihaz-2026');
        }
        await go(t, '/home/profile');
        await scrollTo(t, find.text('Kullanıcı adı'));
        await tapWait(t, find.text('Kullanıcı adı'), ms: 1000);
        await t.enterText(find.descendant(of: find.byType(AlertDialog), matching: find.byType(TextField)), 'ab');
        await tapWait(t, find.widgetWithText(FilledButton, 'Kaydet'), ms: 2500);
        await shot(t, '40_username_invalid');
        log('invalid name answer: ${texts()}');
        final wanted = 'cihaz_${Random().nextInt(99999)}';
        await scrollTo(t, find.text('Kullanıcı adı'));
        await tapWait(t, find.text('Kullanıcı adı'), ms: 1000);
        await t.enterText(find.descendant(of: find.byType(AlertDialog), matching: find.byType(TextField)), wanted);
        await tapWait(t, find.widgetWithText(FilledButton, 'Kaydet'), ms: 3000);
        await shot(t, '41_username_changed');
        me = await box(t).read(apiClientProvider).get('auth/me/') as Map<String, dynamic>;
        check(me['username'] == wanted, 'username not changed: ${me['username']}');
        name = me['username'] as String;
      });

      await step('jokers', () async {
        await home(t);
        final before = await coins(t);
        final price = (await box(t).read(coinsProvider.future)).price(jokerPackKey('joker', 5));
        check(price != null, 'no joker pack price');
        await go(t, '/home/store');
        await scrollTo(t, find.text('Jokerler'));
        await shot(t, '45_store_jokers');
        await tapWait(t, find.text('× 5').first, ms: 3000);
        box(t).invalidate(homeProvider);
        final stock = (await box(t).read(homeProvider.future)).jokers;
        check(stock.hint == 5 && stock.swap == 0, 'stock ${stock.hint}/${stock.swap} (want 5/0)');
        check(await coins(t) == before - (price ?? 0), 'pack cost ${before - await coins(t)} (want $price)');
        await shot(t, '46_store_jokers_bought');
        await home(t);
        await idle(t, 1500);
        final device = box(t).read(offlinePlayProvider).games.jokers;
        check(device.hint == 5, 'offline stock on the device ${device.hint} (want 5)');
      });

      await step('offline', () async {
        await home(t);
        final online = await coins(t);
        await host(t, 'offline');
        await idle(t, 17000); // an open keep-alive connection outlives `adb reverse --remove` (idle timeout 15 s)
        box(t).invalidate(homeProvider);
        await idle(t, 4000);
        await shot(t, '50_offline_home');
        await tapWait(t, find.text('Çevrimdışı oyna'), ms: 2000);
        await shot(t, '51_offline_list');
        await tapWait(t, find.textContaining(RegExp(r'^\d+ deste$')).first, ms: 1200);
        await shot(t, '52_offline_mode');
        await tapWait(t, find.widgetWithText(FilledButton, 'Zaman Çizgisi'), ms: 3000);
        final id = box(t).read(offlinePlayProvider).games.playing('timeline')!['id'] as String;
        log('offline run $id');
        await intro(t);
        await shot(t, '53_offline_run');
        check(await coins(t) == online, 'offline balance ${await coins(t)} != online $online');
        await playTimelineRules(t, '54_offline', id: id);
        final spent = online - await coins(t);
        check(spent == 2, 'offline jeton spent $spent (want 2: swap, continue; the joker was held)');
        check(box(t).read(offlinePlayProvider).games.jokers.hint == 4, 'held joker not taken offline');
        check(!has(find.textContaining('meydan oku')), 'challenge offered for an offline run before upload');
        await host(t, 'online');
        await home(t);
        box(t).invalidate(offlineSyncProvider);
        await box(t).read(offlineSyncProvider.future);
        await idle(t, 2000);
        final stored = await host(t, 'offline_runs $name');
        log('server: $stored');
        check(stored.contains('timeline won score=8 jokers=1 swaps=1 continues=1'), 'offline run on the server: $stored');
        check(stored.contains('stock=4/0'), 'server stock after upload: $stored');
        check(await coins(t) == online - 2, 'server balance ${await coins(t)} (want ${online - 2})');
        await shot(t, '55_back_online_home');
      });

      await step('icon', () async {
        await host(t, 'launcher 60_launcher');
        await idle(t, 2000);
        await home(t);
      });
    } catch (e) {
      issues.add('stopped: $e');
      log('FAIL stopped: ${'$e'.split('\n').take(3).join(' | ')}');
    } finally {
      await host(t, 'online').catchError((_) => '');
      FlutterError.onError = original;
      for (final issue in issues) {
        log('ISSUE $issue');
      }
      log('DONE issues=${issues.length}');
    }
  }, timeout: const Timeout(Duration(minutes: 30)));
}
