import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import 'google_auth.dart';
import 'session_controller.dart';

/// Adds Google to the signed-in account (a guest becomes a regular account, same progress) and says what happened.
/// True when the device is now on a registered account.
Future<bool> linkGoogle(BuildContext context, WidgetRef ref) async {
  final before = ref.read(currentUserIdProvider);
  final messenger = ScaffoldMessenger.of(context);
  try {
    final outcome = await ref.read(sessionProvider.notifier).signInWithGoogle();
    if (outcome == null) return false;
    final switched = ref.read(currentUserIdProvider) != before;
    messenger.showSnackBar(SnackBar(
      content: Text(switch (outcome) {
        'claimed' => 'Hesabın Google ile kaydedildi; ilerlemen korunuyor.',
        _ when switched => 'Bu Google hesabının kayıtlı bir hesabı vardı; o hesaba geçildi.',
        _ => 'Google hesabın bağlandı.',
      }),
    ));
  } on ApiException catch (e) {
    messenger.showSnackBar(SnackBar(content: Text(e.message)));
  }
  final session = ref.read(sessionProvider).value;
  return session is SessionReady && !session.user.isGuest;
}

/// Before any purchase: a guest saves its account first (bought jeton lives on the account; a lost guest can't get
/// it back from the store). True when the user is (or just became) a registered account.
Future<bool> ensureAccount(BuildContext context, WidgetRef ref) async {
  final session = ref.read(sessionProvider).value;
  if (session is SessionReady && !session.user.isGuest) return true;
  final google = ref.read(googleAuthProvider).configured;
  final choice = await showDialog<String>(
    context: context,
    builder: (context) => AlertDialog(
      title: const Text('Önce hesabını kaydet'),
      content: const Text('Satın aldıkların hesabına yazılır. Misafir hesap uygulama silinince ya da telefon '
          'değişince kaybolur; satın almadan önce hesabını kaydet. İlerlemen korunur.'),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Vazgeç')),
        TextButton(onPressed: () => Navigator.pop(context, 'email'), child: const Text('E-posta ile')),
        if (google) FilledButton(onPressed: () => Navigator.pop(context, 'google'), child: const Text('Google ile')),
      ],
    ),
  );
  if (!context.mounted) return false;
  switch (choice) {
    case 'google':
      return linkGoogle(context, ref);
    case 'email':
      await context.push('/home/profile/claim');
      final after = ref.read(sessionProvider).value;
      return after is SessionReady && !after.user.isGuest;
    default:
      return false;
  }
}
