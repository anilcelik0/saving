// Device walkthrough of the 2026-12-10 changes (run by tool/device_flow.sh with TEST=integration_test/store_flow_test.dart):
// home (Plus badge on the energy bar), the store (design C), "Tüm desteler" (search, chips, preview sheet), the
// catalog's "Rastgele" (Destelerim / Tüm desteler) and the restart icon of a running run. Nothing is bought.
// Layout errors (overflow) are collected as issues.

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:lineup/features/billing/deck_shop.dart';
import 'package:lineup/features/catalog/catalog_page.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:lineup/main.dart' as app;
import 'package:material_ui/material_ui.dart';

import 'phase11_flow_test.dart' show check, go, has, home, idle, intro, issues, log, shot, step, tapWait, texts, waitFor;

var _n = 0;

String _name(String slug) => '${(++_n).toString().padLeft(3, '0')}_$slug';

Future<void> _down(WidgetTester t, String name, {int times = 3}) async {
  for (var i = 0; i < times; i++) {
    final s = find.byType(Scrollable).hitTestable();
    if (!has(s)) return;
    await t.fling(s.first, const Offset(0, -500), 1500);
    await idle(t, 700);
    await shot(t, _name('${name}_$i'));
  }
}

Future<void> _closeSheet(WidgetTester t) async {
  await t.tapAt(const Offset(200, 60));
  await idle(t, 900);
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('store flow', (t) async {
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
      log('home plus badge: ${has(find.text('PLUS'))}');

      await step('store', () async {
        await home(t);
        await go(t, '/home/store', ms: 3500);
        check(has(find.text('Plus')) || has(find.textContaining('Plus')), 'store: Plus card missing');
        await shot(t, _name('store_top'));
        await _down(t, 'store', times: 4);
        log('store texts: ${texts()}');
      });

      await step('store_card_preview', () async {
        await home(t);
        await go(t, '/home/store', ms: 3000);
        final card = find.byType(DeckCard);
        await waitFor(t, card, seconds: 15);
        await t.ensureVisible(card.first);
        await tapWait(t, card.first, ms: 2500);
        await shot(t, _name('preview_from_store'));
        check(has(find.textContaining('KART · DEĞERLER')), 'preview header missing');
        check(has(find.text('? ? ?')), 'preview cards missing');
        log('preview texts: ${texts()}');
        await _closeSheet(t);
      });

      await step('all_decks', () async {
        await home(t);
        await go(t, '/home/store', ms: 3000);
        await t.fling(find.byType(Scrollable).hitTestable().first, const Offset(0, 3000), 5000);
        await idle(t, 800);
        await t.scrollUntilVisible(find.text('Tüm desteler'), 200, scrollable: find.byType(Scrollable).hitTestable().first);
        await tapWait(t, find.text('Tüm desteler'), ms: 3000);
        await shot(t, _name('all_decks'));
        await _down(t, 'all_decks', times: 2);
        await t.fling(find.byType(Scrollable).hitTestable().first, const Offset(0, 6000), 6000);
        await idle(t, 900);
        // search (Turkish letters folded)
        await t.enterText(find.byType(TextField), 'hukumdar');
        await idle(t, 1200);
        await shot(t, _name('search_hukumdar'));
        check(has(find.textContaining('hükümdar')), 'search "hukumdar" found nothing');
        await t.enterText(find.byType(TextField), '');
        await idle(t, 800);
        // a main category chip
        final chip = find.widgetWithText(ChoiceChip, 'Müzik');
        if (has(chip)) {
          await tapWait(t, chip, ms: 1200);
          await shot(t, _name('chip_muzik'));
        } else {
          check(false, 'chip Müzik missing');
        }
        final row = find.byType(ListTile).hitTestable();
        await tapWait(t, row.first, ms: 2500);
        await shot(t, _name('preview_from_list'));
        await _closeSheet(t);
      });

      await step('random', () async {
        await home(t);
        await go(t, '/home/timeline', ms: 3000);
        final restart = find.byTooltip('Yeniden başlat');
        if (!has(find.text('Kategori seçerek oyna')) && has(restart)) {
          log('timeline run in progress: restart it first');
        }
        if (has(find.text('Kategori seçerek oyna'))) {
          await tapWait(t, find.text('Kategori seçerek oyna'), ms: 2500);
          await shot(t, _name('catalog_root'));
          await tapWait(t, find.text('Rastgele').first, ms: 1200);
          await shot(t, _name('random_dialog'));
          check(has(find.text('Hangi destelerle?')), 'random dialog missing');
          await tapWait(t, find.text('Tüm desteler'), ms: 4000);
          await intro(t);
          await shot(t, _name('random_run'));
        }
        if (has(restart)) {
          await tapWait(t, restart, ms: 1200);
          await shot(t, _name('restart_dialog'));
          await tapWait(t, find.widgetWithText(FilledButton, 'Yeniden başlat'), ms: 4000);
          await intro(t);
          await shot(t, _name('restarted_run'));
        } else {
          check(false, 'restart icon missing on a running run');
        }
        log('run texts: ${texts()}');
      });

      await step('catalog_play_category', () async {
        await home(t);
        await go(t, '/home/streak', ms: 3000);
        if (has(find.text('Kategori seçerek oyna'))) {
          await tapWait(t, find.text('Kategori seçerek oyna'), ms: 2500);
          // main > group > play category: the first entries of each list
          for (var i = 0; i < 3; i++) {
            final tiles = find.descendant(of: find.byType(CatalogPage), matching: find.byType(ListTile));
            if (!has(tiles) || tiles.evaluate().length < 2) break;
            await tapWait(t, tiles.at(1), ms: 1500);
            await shot(t, _name('catalog_level${i + 1}'));
          }
          final close = find.byTooltip('Kapat').hitTestable();
          if (has(close)) await tapWait(t, close, ms: 900);
        }
      });
      log('texts at end: ${texts()}');
    } finally {
      FlutterError.onError = original;
      log('ISSUES ${issues.length}: ${issues.join(' || ')}');
      log('DONE');
    }
  });
}
