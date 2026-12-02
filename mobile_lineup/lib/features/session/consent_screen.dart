import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import 'google_auth.dart';
import 'legal_dialog.dart';
import 'session_controller.dart';

/// Legal texts to accept: before the first account (Google, else guest), or after a new version is published.
class ConsentScreen extends ConsumerStatefulWidget {
  const ConsentScreen({super.key});

  @override
  ConsumerState<ConsentScreen> createState() => _ConsentScreenState();
}

class _ConsentScreenState extends ConsumerState<ConsentScreen> {
  bool _accepted = false;
  bool _busy = false;

  Future<void> _google(List<String> ids) async {
    setState(() => _busy = true);
    try {
      await ref.read(sessionProvider.notifier).signInWithGoogle(accepted: ids);
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(sessionProvider).value;
    if (session is! SessionNeedsConsent) return const Scaffold();
    final offerGoogle = session.newGuest && session.googleToken == null && ref.read(googleAuthProvider).configured;
    final ready = _accepted && !_busy;
    final accept = ready ? () => ref.read(sessionProvider.notifier).accept() : null;
    return Scaffold(
      appBar: AppBar(title: Text(session.newGuest ? 'Hoş geldin' : 'Güncellenen metinler')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(switch (session) {
            SessionNeedsConsent(googleToken: _?) =>
              'Google hesabınla yeni bir hesap açılacak. Önce aşağıdaki metinleri okuyup onaylaman gerekiyor.',
            SessionNeedsConsent(newGuest: true) => 'Oynamaya başlamadan önce aşağıdaki metinleri okuyup onaylaman gerekiyor.',
            _ => 'Bazı metinler güncellendi. Devam etmek için yeni sürümleri onayla.',
          }),
          const SizedBox(height: 12),
          for (final doc in session.documents)
            Card(
              child: ListTile(
                title: Text(doc.title),
                subtitle: Text('${doc.kindLabel} · sürüm ${doc.version}'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => showLegalDocument(context, ref, doc),
              ),
            ),
          CheckboxListTile(
            value: _accepted,
            onChanged: (value) => setState(() => _accepted = value ?? false),
            title: const Text('Okudum, onaylıyorum'),
            controlAffinity: ListTileControlAffinity.leading,
            contentPadding: EdgeInsets.zero,
          ),
          const SizedBox(height: 8),
          if (offerGoogle) ...[
            FilledButton.icon(
              onPressed: ready ? () => _google([for (final doc in session.documents) doc.id]) : null,
              icon: const Icon(Icons.account_circle),
              label: const Text('Google ile devam et'),
            ),
            const SizedBox(height: 8),
            OutlinedButton(onPressed: accept, child: const Text('Misafir olarak devam et')),
            const SizedBox(height: 4),
            Text('Misafir hesap sadece bu cihazda durur; sonra profilden Google ile kaydedebilirsin.',
                style: Theme.of(context).textTheme.bodySmall, textAlign: TextAlign.center),
          ] else
            FilledButton(onPressed: accept, child: const Text('Devam')),
          if (session.newGuest && session.googleToken == null) ...[
            const SizedBox(height: 16),
            TextButton(
              onPressed: () => context.push('/login'),
              child: const Text('Zaten hesabın var mı? Giriş yap'),
            ),
          ],
        ],
      ),
    );
  }
}
