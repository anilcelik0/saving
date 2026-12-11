// Device walkthrough of the real catalog (run by tool/device_flow.sh with -t integration_test/catalog_flow_test.dart):
// every category page of the tree with a screenshot, then a few mixed Timeline / Streak runs to see real cards.
// Layout errors (overflow) are collected as issues.

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:lineup/features/catalog/catalog_data.dart';
import 'package:lineup/features/catalog/catalog_page.dart';
import 'package:lineup/features/streak/streak_controller.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:lineup/main.dart' as app;
import 'package:material_ui/material_ui.dart';

import 'phase11_flow_test.dart'
    show box, check, dragTo, go, has, home, idle, intro, issues, log, shot, step, tapWait, texts, trun, waitFor;

var _n = 0;

String _name(String slug) => '${(++_n).toString().padLeft(3, '0')}_$slug';

Future<void> _top(WidgetTester t) async {
  final s = find.byType(Scrollable).hitTestable();
  if (has(s)) {
    await t.fling(s.first, const Offset(0, 3000), 5000);
    await idle(t, 700);
  }
}

Future<void> _reveal(WidgetTester t, Finder f) async {
  await _top(t);
  if (has(f.hitTestable())) return;
  await t.scrollUntilVisible(f, 300, scrollable: find.byType(Scrollable).hitTestable().first, maxScrolls: 60);
  await idle(t, 400);
}

Future<void> _walk(WidgetTester t, List<CatalogCategory> level, int depth) async {
  for (final c in level) {
    // two siblings may share a name (demo "Coğrafya" next to the real one)
    final same = level.takeWhile((x) => x != c).where((x) => x.name == c.name).length;
    final tile = find.widgetWithText(ListTile, c.name).at(same);
    await _reveal(t, tile);
    await tapWait(t, tile, ms: 900);
    check(has(find.text(c.emoji.isEmpty ? c.name : '${c.emoji} ${c.name}')), 'header missing for ${c.slug}');
    await shot(t, _name(c.slug));
    if (c.decks.length > 5) {
      // long deck lists: the end of the page too
      final s = find.byType(Scrollable).hitTestable();
      await t.fling(s.first, const Offset(0, -6000), 6000);
      await idle(t, 800);
      await shot(t, _name('${c.slug}_end'));
    }
    log('CAT ${'  ' * depth}${c.name}: ${c.children.length} sub, ${c.decks.length} decks, '
        '${c.decksOwned}/${c.decksTotal} owned, common ${c.attributes.map((a) => a.name).join('/')}');
    if (c.children.isNotEmpty) await _walk(t, c.children, depth + 1);
    await tapWait(t, find.byTooltip('Geri'), ms: 700);
  }
}

Future<void> _finish(WidgetTester t, String name) async {
  await idle(t, 1200);
  await shot(t, _name('${name}_over'));
  if (has(find.text('Turu bitir'))) await tapWait(t, find.text('Turu bitir'), ms: 2500);
  await shot(t, _name('${name}_summary'));
  for (final label in ['Tamam', 'Ana menü']) {
    final f = find.widgetWithText(FilledButton, label).hitTestable();
    if (has(f)) {
      await tapWait(t, f, ms: 1200);
      break;
    }
  }
}

Future<void> _timeline(WidgetTester t, String name) async {
  await go(t, '/home/timeline');
  if (has(find.textContaining('Karışık oyna'))) await tapWait(t, find.textContaining('Karışık oyna'), ms: 3500);
  await intro(t);
  await shot(t, _name('${name}_start'));
  for (var i = 0; i < 12 && trun(t).isPlaying; i++) {
    final run = trun(t);
    await dragTo(t, run, i.isEven ? 0 : run.line.length);
    await shot(t, _name('${name}_move$i'));
  }
  await _finish(t, name);
}

Future<void> _streak(WidgetTester t, String name) async {
  await go(t, '/home/streak');
  if (has(find.textContaining('Karışık oyna'))) await tapWait(t, find.textContaining('Karışık oyna'), ms: 3500);
  await shot(t, _name('${name}_start'));
  for (var i = 0; i < 12; i++) {
    final run = box(t).read(streakProvider(null)).value?.run;
    if (run == null || !run.isPlaying) break;
    await t.tap(find.widgetWithIcon(FilledButton, i.isEven ? Icons.arrow_upward : Icons.arrow_downward).first);
    await idle(t, 400);
    await waitFor(t, find.byType(Scaffold));
    await idle(t, 1500);
    await shot(t, _name('${name}_guess$i'));
  }
  await _finish(t, name);
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('catalog flow', (t) async {
    final original = FlutterError.onError;
    FlutterError.onError = (details) {
      final text = details.exceptionAsString().split('\n').first;
      issues.add('flutter error: $text');
      log('ISSUE flutter error: $text');
    };
    try {
      await (await SharedPreferences.getInstance()).setBool('intro_seen', true); // intro: release_flow_test
      app.main();
      await idle(t, 3000);
      await waitFor(t, find.byTooltip('Jeton'), seconds: 40);
      await shot(t, _name('home'));

      await step('catalog', () async {
        await home(t);
        final roots = await box(t).read(catalogProvider.future);
        log('CAT roots ${roots.length}');
        pickScope(t.element(find.byTooltip('Jeton')), mode: 'timeline');
        await idle(t, 2500);
        await shot(t, _name('catalog_root'));
        await t.fling(find.byType(Scrollable).hitTestable().first, const Offset(0, -6000), 6000);
        await idle(t, 800);
        await shot(t, _name('catalog_root_end'));
        await _walk(t, roots, 0);
        await tapWait(t, find.byTooltip('Kapat'), ms: 900);
      });

      await step('timeline_a', () async => _timeline(t, 'tl_a'));
      await step('timeline_b', () async => _timeline(t, 'tl_b'));
      await step('streak_a', () async => _streak(t, 'st_a'));
      await step('timeline_c', () async => _timeline(t, 'tl_c'));
      log('texts at end: ${texts()}');
    } finally {
      FlutterError.onError = original;
      log('ISSUES ${issues.length}: ${issues.join(' || ')}');
      log('DONE');
    }
  });
}
