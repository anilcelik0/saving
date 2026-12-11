// Device walkthrough of the account life cycle: new guest (consent) -> claim -> logout -> login -> freeze -> reopen ->
// deletion -> cancel -> deletion, then a throw-away guest deletes itself. Afterwards the phone's own session is written
// back (kept in memory and, in case the test stops, in files/session_backup.json of the app). Also: no server at start,
// large font. Driven by tool/device_flow2.py --target integration_test/account_flow_test.dart.

import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:lineup/core/providers.dart';
import 'package:lineup/features/session/session_controller.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:lineup/main.dart' as app;
import 'package:material_ui/material_ui.dart';

import 'phase11_flow_test.dart' hide main;

final _backup = File('/data/data/tr.com.appmanager.lineup/files/session_backup.json');

Session session(WidgetTester t) => box(t).read(sessionProvider).value!;

Future<void> fill(WidgetTester t, int field, String text) async {
  await t.enterText(find.byType(TextField).at(field), text);
  await idle(t, 200);
}

Future<void> submit(WidgetTester t, Type button, String label, {int ms = 3500}) async {
  FocusManager.instance.primaryFocus?.unfocus();
  await idle(t, 600);
  await tapWait(t, find.widgetWithText(button, label), ms: ms);
}

Future<void> consent(WidgetTester t, String shotName) async {
  await waitFor(t, find.text('Okudum, onaylıyorum'), seconds: 30);
  await shot(t, shotName);
  final button = t.widget<FilledButton>(find.widgetWithText(FilledButton, 'Devam'));
  check(button.onPressed == null, 'consent can be sent without accepting');
  await tapWait(t, find.byIcon(Icons.chevron_right), ms: 2500);
  await shot(t, '${shotName}_text');
  await tapWait(t, find.text('Kapat'));
  await tapWait(t, find.byType(CheckboxListTile), ms: 600);
  await submit(t, FilledButton, 'Devam');
  await waitFor(t, find.byTooltip('Jeton'), seconds: 30);
}

/// Profile > an account action, confirmed with [password] (null: no password field).
Future<void> accountAction(WidgetTester t, String tile, String button, String? password, String shotName) async {
  await go(t, '/home/profile');
  await scrollTo(t, find.text(tile));
  await tapWait(t, find.text(tile), ms: 1200);
  if (password != null) {
    await t.enterText(find.descendant(of: find.byType(AlertDialog), matching: find.byType(TextField)), password);
    await idle(t, 300);
  }
  await shot(t, shotName);
  await tapWait(t, find.descendant(of: find.byType(AlertDialog), matching: find.text(button)), ms: 4000);
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('account flow', (t) async {
    final original = FlutterError.onError;
    FlutterError.onError = (details) {
      final text = details.exceptionAsString().split('\n').first;
      check(false, 'flutter error: $text');
    };
    final stamp = DateTime.now().millisecondsSinceEpoch ~/ 1000;
    final email = 'lineup-test-$stamp@example.com';
    final username = 'test_$stamp';
    const password = 'Deneme-Sifre-74';
    try {
      await (await SharedPreferences.getInstance()).setBool('intro_seen', true); // intro: release_flow_test
      app.main();
      await idle(t, 3000);
      await waitFor(t, find.byTooltip('Jeton'), seconds: 40);
      final tokens = box(t).read(tokenStoreProvider);
      if (_backup.existsSync()) {
        log('session backup of a stopped test found');
      } else {
        _backup.writeAsStringSync(jsonEncode({
          'access': tokens.access,
          'refresh': tokens.refresh,
          'username': tokens.guestUsername,
          'password': tokens.guestPassword,
          'account': tokens.account,
        }));
      }
      final saved = jsonDecode(_backup.readAsStringSync()) as Map<String, dynamic>;
      log('kept session of ${saved['username'] ?? saved['account']}');
      if (saved['username'] == null) throw TestFailure('not a guest: stop, nothing changed');

      // The phone's session is only forgotten on the device, never deleted on the server.
      await tokens.clearAll();
      box(t).invalidate(sessionProvider);
      box(t).read(sessionProvider);

      await step('new_guest', () async {
        await consent(t, '200_consent');
        await shot(t, '201_new_home');
        final me = (session(t) as SessionReady).user;
        check(me.isGuest && me.username != saved['username'], 'not a new guest: ${me.username}');
        log('new guest ${me.username}');
      });

      await step('claim', () async {
        await go(t, '/home/profile/claim');
        await shot(t, '210_claim');
        await fill(t, 1, email);
        await fill(t, 2, password);
        await fill(t, 3, 'baska');
        await submit(t, FilledButton, 'Kaydet', ms: 800);
        check(has(find.text('Şifreler aynı değil.')), 'different passwords accepted');
        await fill(t, 2, '12345678');
        await fill(t, 3, '12345678');
        await submit(t, FilledButton, 'Kaydet');
        await shot(t, '211_weak_password');
        check(session(t) is SessionReady && (session(t) as SessionReady).user.isGuest, 'weak password accepted');
        log('weak: ${texts()}');
        await fill(t, 0, 'guest-abc');
        await fill(t, 2, password);
        await fill(t, 3, password);
        await submit(t, FilledButton, 'Kaydet');
        await shot(t, '212_bad_username');
        log('bad username: ${texts()}');
        await fill(t, 0, username);
        await submit(t, FilledButton, 'Kaydet');
        await shot(t, '213_claimed');
        final me = (session(t) as SessionReady).user;
        check(!me.isGuest && me.email == email && me.username == username, 'claim: ${me.username} ${me.isGuest}');
        check(!tokens.hasGuestCredentials, 'guest credentials kept after claim');
        await go(t, '/home/profile');
        await shot(t, '214_profile_registered');
        check(!has(find.text('Hesabını kaydet')), 'claim offered to a registered account');
      });

      await step('logout_login', () async {
        await scrollTo(t, find.text('Çıkış yap'));
        await shot(t, '220_profile_account');
        await tapWait(t, find.text('Çıkış yap'), ms: 3000);
        await waitFor(t, find.widgetWithText(FilledButton, 'Giriş yap'));
        check(has(find.text(email)), 'login name not filled');
        await fill(t, 1, 'yanlis-sifre-1');
        await submit(t, FilledButton, 'Giriş yap');
        await shot(t, '221_wrong_password');
        check(session(t) is SessionNeedsLogin, 'wrong password accepted');
        await fill(t, 0, username);
        await fill(t, 1, password);
        await submit(t, FilledButton, 'Giriş yap');
        await waitFor(t, find.byTooltip('Jeton'), seconds: 30);
        check((session(t) as SessionReady).user.username == username, 'login with the username');
        await shot(t, '222_logged_in');
      });

      await step('freeze', () async {
        await accountAction(t, 'Hesabı dondur', 'Dondur', 'yanlis-sifre-1', '230_freeze_dialog');
        await shot(t, '231_freeze_wrong_password');
        check(session(t) is SessionReady, 'frozen with a wrong password');
        await idle(t, 4000);
        await accountAction(t, 'Hesabı dondur', 'Dondur', password, '232_freeze_dialog');
        await waitFor(t, find.widgetWithText(FilledButton, 'Giriş yap'));
        await fill(t, 0, email);
        await fill(t, 1, password);
        await submit(t, FilledButton, 'Giriş yap');
        await waitFor(t, find.text('Hesabımı yeniden aç'));
        await shot(t, '233_frozen');
        await tapWait(t, find.text('Hesabımı yeniden aç'), ms: 3000);
        await waitFor(t, find.byTooltip('Jeton'), seconds: 30);
      });

      await step('delete_cancel', () async {
        await accountAction(t, 'Hesabı sil', 'Sil', password, '240_delete_dialog');
        await waitFor(t, find.text('Okudum, onaylıyorum'), seconds: 30);
        await shot(t, '241_after_delete');
        await tapWait(t, find.text('Zaten hesabın var mı? Giriş yap'), ms: 1500);
        await fill(t, 0, email);
        await fill(t, 1, password);
        await submit(t, FilledButton, 'Giriş yap');
        await waitFor(t, find.text('Hesabımı yeniden aç'));
        await shot(t, '242_deletion_pending');
        await tapWait(t, find.text('Hesabımı yeniden aç'), ms: 3000);
        await waitFor(t, find.byTooltip('Jeton'), seconds: 30);
        await accountAction(t, 'Hesabı sil', 'Sil', password, '243_delete_dialog'); // leaves no test account
        await waitFor(t, find.text('Okudum, onaylıyorum'), seconds: 30);
      });

      await step('guest_delete', () async {
        await consent(t, '250_consent');
        final name = (session(t) as SessionReady).user.username;
        await accountAction(t, 'Hesabı sil', 'Sil', null, '251_guest_delete');
        await waitFor(t, find.text('Okudum, onaylıyorum'), seconds: 30);
        log('guest $name deleted');
      });

      await step('restore', () async {
        await tokens.clearAll();
        await tokens.saveGuest(username: saved['username'], password: saved['password']); // guest login, no old tokens
        box(t).invalidate(sessionProvider);
        box(t).read(sessionProvider);
        await waitFor(t, find.byTooltip('Jeton'), seconds: 40);
        final me = (session(t) as SessionReady).user;
        check(me.username == saved['username'], 'restored ${me.username}');
        if (me.username == saved['username']) _backup.deleteSync();
        await home(t);
        await shot(t, '260_restored');
      });

      await step('no_server', () async {
        await host(t, 'offline');
        box(t).invalidate(sessionProvider);
        box(t).read(sessionProvider);
        await waitFor(t, find.text('Tekrar dene'), seconds: 40);
        await shot(t, '270_no_server');
        await host(t, 'online');
        await tapWait(t, find.text('Tekrar dene'), ms: 3000);
        await waitFor(t, find.byTooltip('Jeton'), seconds: 30);
      });

      await step('large_font', () async {
        // MIUI refuses `settings put`: the test sets the scale itself
        t.platformDispatcher.textScaleFactorTestValue = 1.3;
        try {
          await idle(t, 2000);
          await home(t);
          await shot(t, '280_home');
          await go(t, '/home/store');
          await shot(t, '281_store');
          await go(t, '/home/decks');
          await shot(t, '282_decks');
          await go(t, '/home/profile');
          await shot(t, '283_profile');
          await go(t, '/home/daily');
          await shot(t, '284_daily');
          await go(t, '/home/timeline');
          if (has(find.text('Kategori seçerek oyna'))) {
            await tapWait(t, find.text('Kategori seçerek oyna'), ms: 2500);
            await tapWait(t, find.text('Futbol'), ms: 900);
            await tapWait(t, find.text('Galatasaray'), ms: 900);
            await shot(t, '285_catalog');
            await tapWait(t, find.text('Galatasaray 1'), ms: 1200);
            await tapWait(t, find.text('Kulüpte atılan gol'), ms: 4000);
          }
          await shot(t, '286_timeline');
        } finally {
          t.platformDispatcher.clearTextScaleFactorTestValue();
          await idle(t, 1000);
        }
        await home(t);
      });

      await step('streak_left_open', () async {
        // a run in progress for the cold start check of the normal build
        await go(t, '/home/streak', ms: 3000);
        if (has(find.text('Karışık oyna'))) await tapWait(t, find.text('Karışık oyna'), ms: 3000);
        await shot(t, '290_streak');
      });
    } catch (e) {
      check(false, 'stopped: ${'$e'.split('\n').take(3).join(' | ')}');
    } finally {
      FlutterError.onError = original;
      log('DONE issues=${issues.length}');
    }
  }, timeout: const Timeout(Duration(minutes: 30)));
}
