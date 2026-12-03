import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import 'own_decks_data.dart';

/// Deck invites: incoming (opened to preview, accept or decline), sent, and blocked players.
class DeckInvitesScreen extends ConsumerWidget {
  const DeckInvitesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final invites = ref.watch(deckInvitesProvider);

    Future<void> guard(Future<void> Function() action) async {
      try {
        await action();
        ref.invalidate(deckInvitesProvider);
      } on ApiException catch (e) {
        if (context.mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      }
    }

    Widget empty(String text) => Text(text, style: const TextStyle(fontSize: 13, color: LU.muted));
    return LuPage.list(
      title: 'Davetler',
      onRefresh: () => ref.refresh(deckInvitesProvider.future),
      children: switch (invites) {
        AsyncValue(:final value?) => [
            const SectionTitle('Gelen davetler'),
            if (value.incoming.isEmpty)
              empty('Bekleyen davet yok.')
            else
              PanelGroup(children: [
                for (final i in value.incoming)
                  ListTile(
                    leading: const Icon(Icons.mail_outline, color: LU.accent),
                    title: Text(i.name, style: const TextStyle(fontWeight: FontWeight.w600)),
                    subtitle: Text('${i.owner} · ${i.cards} kart · ${i.attributeName}'),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () async {
                      await context.push('/home/decks/${i.deckId}');
                      ref.invalidate(deckInvitesProvider);
                    },
                  ),
              ]),
            const SectionTitle('Gönderdiklerin'),
            if (value.sent.isEmpty)
              empty('Henüz kimseyi davet etmedin.')
            else
              PanelGroup(children: [
                for (final i in value.sent)
                  ListTile(
                    title: Text('${i.name} → ${i.username}'),
                    subtitle: Text(i.statusText),
                    trailing: i.status == 'declined'
                        ? null
                        : TextButton(
                            onPressed: () => guard(() => ref.read(ownDecksApiProvider).revoke(i.id)),
                            child: const Text('Geri al'),
                          ),
                  ),
              ]),
            if (value.blocked.isNotEmpty) ...[
              const SectionTitle('Engellediklerin'),
              PanelGroup(children: [
                for (final name in value.blocked)
                  ListTile(
                    leading: const Icon(Icons.block),
                    title: Text(name),
                    trailing: TextButton(
                      onPressed: () => guard(() => ref.read(ownDecksApiProvider).unblock(name)),
                      child: const Text('Kaldır'),
                    ),
                  ),
              ]),
            ],
          ],
        AsyncValue(:final error?) => [
            Padding(padding: const EdgeInsets.all(16), child: Text('$error', textAlign: TextAlign.center)),
            OutlinedButton(onPressed: () => ref.invalidate(deckInvitesProvider), child: const Text('Tekrar dene')),
          ],
        _ => const [Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))],
      },
    );
  }
}
