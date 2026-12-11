// Play Store screenshots (run by tool/device_flow2.py OUT --target integration_test/store_shots_test.dart), framed
// afterwards by tool/frame_store_shots.py: home, a Timeline run with the card being dragged, the card preview, a Streak
// run, the daily puzzle and the deck shop.

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:lineup/core/providers.dart';
import 'package:lineup/features/catalog/catalog_data.dart';
import 'package:lineup/features/streak/streak_controller.dart';
import 'package:lineup/features/timeline/timeline_controller.dart';
import 'package:lineup/features/timeline/timeline_models.dart';
import 'package:lineup/main.dart' as app;
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'phase11_flow_test.dart'
    show box, go, guess, has, home, host, idle, intro, issues, loadValues, log, right, rightSlot, shot, srun, step, tapWait,
        trun, waitFor;

/// The card in hand held over its right gap (cards spread), screenshot, then dropped.
Future<void> holdOverGap(WidgetTester t, String name) async {
  final run = trun(t);
  final hand = find.byKey(const ValueKey('home'));
  final line = run.line.reversed.toList(); // top first
  final gap = line.length - rightSlot(run);
  Rect card(int k) => t.getRect(find.byKey(ValueKey(line[k].id)).first);
  final double y = gap == 0
      ? card(0).top - 20
      : gap == line.length
          ? card(line.length - 1).bottom + 4
          : (card(gap - 1).center.dy + card(gap).center.dy) / 2;
  // sent as device events: the test binding draws no pointer crosshair over them (it would show in the screenshot)
  final binding = t.binding;
  binding.shouldPropagateDevicePointerEvents = true;
  void send(PointerEvent e) => binding.handlePointerEventForSource(e, source: TestBindingEventSource.device);
  const pointer = 4242;
  var at = t.getCenter(hand);
  send(PointerDownEvent(pointer: pointer, position: at));
  await idle(t, 100);
  final dy = (y - at.dy) / 12;
  for (var i = 0; i < 12; i++) {
    at = at.translate(0, dy);
    send(PointerMoveEvent(pointer: pointer, position: at, delta: Offset(0, dy)));
    await t.pump(const Duration(milliseconds: 16));
  }
  await idle(t, 600);
  await shot(t, name);
  send(PointerUpEvent(pointer: pointer, position: at));
  binding.shouldPropagateDevicePointerEvents = false;
  await idle(t, 2500);
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('store screenshots', (t) async {
    try {
      loadValues();
      await (await SharedPreferences.getInstance()).setBool('intro_seen', true);
      app.main();
      await idle(t, 4000);
      if (has(find.text('Okudum, onaylıyorum'))) {
        // new legal text versions: accept them once
        await tapWait(t, find.text('Okudum, onaylıyorum'), ms: 500);
        await tapWait(t, find.widgetWithText(FilledButton, 'Devam'), ms: 3000);
      }
      await waitFor(t, find.byTooltip('Jeton'), seconds: 40);
      final me = await box(t).read(apiClientProvider).get('auth/me/') as Map<String, dynamic>;
      final categories = (await host(t, 'prepare_release ${me['username']}')).split(',');
      log('play categories: $categories');

      await step('home', () async {
        await home(t);
        await shot(t, 's1_home');
      });

      await step('timeline', () async {
        await home(t);
        await go(t, '/home/timeline');
        await box(t).read(timelineProvider(null).notifier).start(scope: RunScope(category: categories.first));
        await idle(t, 3000);
        await intro(t);
        for (var i = 0; i < 4 && trun(t).isPlaying; i++) {
          await right(t);
        }
        await holdOverGap(t, 's2_timeline');
        final GameCard card = trun(t).line[trun(t).line.length ~/ 2];
        await tapWait(t, find.textContaining(card.title).first, ms: 900);
        await shot(t, 's3_preview');
        await t.tapAt(const Offset(40, 120));
        await idle(t, 800);
      });

      await step('streak', () async {
        await home(t);
        await go(t, '/home/streak');
        await box(t).read(streakProvider(null).notifier).start(scope: const RunScope(random: true, name: 'Rastgele'));
        await idle(t, 3000);
        for (var i = 0; i < 3 && srun(t).isPlaying; i++) {
          await guess(t, correct: true);
        }
        await idle(t, 1500);
        await shot(t, 's4_streak');
      });

      await step('daily', () async {
        await home(t);
        await go(t, '/home/daily');
        await idle(t, 2000);
        await shot(t, 's5_daily');
      });

      await step('decks', () async {
        await home(t);
        await go(t, '/home/store/decks');
        await idle(t, 2500);
        await shot(t, 's6_decks');
      });
    } catch (e) {
      issues.add('stopped: $e');
      log('FAIL stopped: ${'$e'.split('\n').take(3).join(' | ')}');
    } finally {
      for (final issue in issues) {
        log('ISSUE $issue');
      }
      log('DONE issues=${issues.length}');
    }
  }, timeout: const Timeout(Duration(minutes: 15)));
}
