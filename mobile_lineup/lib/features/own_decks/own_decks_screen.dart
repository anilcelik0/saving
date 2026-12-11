import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/game_ui.dart';
import '../../core/theme.dart';
import '../home/home_data.dart';
import 'own_decks_data.dart';

const _rulesPref = 'own_deck_rules_accepted';

/// Content rules for user-written cards (Play UGC policy): accepted once on this device before the first deck.
Future<bool> acceptDeckRules(BuildContext context) async {
  final prefs = await SharedPreferences.getInstance();
  if (prefs.getBool(_rulesPref) ?? false) return true;
  if (!context.mounted) return false;
  final ok = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: const Text('Deste kuralları'),
      content: const SingleChildScrollView(
        child: Text(
          'Kendi destelerini yalnızca davet ettiğin Plus üyeleri görür. Kartlarında:\n\n'
          '• başka kişilerin kişisel bilgileri (telefon, adres, özel hayat),\n'
          '• hakaret, nefret söylemi, taciz, şiddet ya da cinsel içerik,\n'
          '• yasa dışı içerik ya da başkasına ait telifli metin\n\n'
          'bulunamaz. Şikâyet edilen desteler incelenir; kurallara aykırı desteler kaldırılır, hesap kısıtlanabilir. '
          'İstemediğin kullanıcıları engelleyebilirsin.',
          style: TextStyle(height: 1.4),
        ),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Vazgeç')),
        FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Kabul ediyorum')),
      ],
    ),
  );
  if (ok != true) return false;
  await prefs.setBool(_rulesPref, true);
  return true;
}

/// Own decks (Plus), decks shared by accepted invites, and the way to the invites page.
class OwnDecksScreen extends ConsumerWidget {
  const OwnDecksScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final decks = ref.watch(ownDecksProvider);
    Future<void> open(String route) async {
      await context.push(route);
      ref.invalidate(ownDecksProvider);
      ref.invalidate(homeProvider);
    }

    Widget tile(OwnDeck d) => ListTile(
          leading: Icon(d.hidden ? Icons.visibility_off_outlined : Icons.style, color: d.playable ? LU.accent : LU.muted),
          title: Text(d.name, style: const TextStyle(fontWeight: FontWeight.w600)),
          subtitle: Text([
            '${d.cards} kart',
            d.attributeName,
            if (!d.mine) d.owner,
            if (d.hidden) 'incelemede',
          ].join(' · ')),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => open('/home/decks/${d.id}'),
        );

    return LuPage.list(
      title: 'Kendi destelerin',
      onRefresh: () => ref.refresh(ownDecksProvider.future),
      children: switch (decks) {
        AsyncValue(:final value?) => [
            const Text(
              'Kartları sen yazarsın; sayı ya da tarihe göre sıralanır. Bu turlarda rekor, jeton ve meydan okuma yoktur.',
              style: TextStyle(fontSize: 13, color: LU.muted, height: 1.4),
            ),
            const SizedBox(height: 12),
            if (value.plus)
              FilledButton.icon(
                onPressed: () async {
                  if (await acceptDeckRules(context)) await open('/home/decks/new');
                },
                icon: const Icon(Icons.add),
                label: const Text('Yeni deste'),
              )
            else
              FilledButton.icon(
                onPressed: () => open('/home/store'),
                icon: const Icon(Icons.workspace_premium),
                label: const Text('Plus ile deste yap'),
              ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              onPressed: () => open('/home/deck-invites'),
              icon: const Icon(Icons.mail_outline),
              label: Text(value.invites == 0 ? 'Davetler' : 'Davetler · ${value.invites} yeni'),
            ),
            const SectionTitle('Destelerim'),
            if (value.own.isEmpty)
              const Text('Henüz desten yok.', style: TextStyle(fontSize: 13, color: LU.muted))
            else
              PanelGroup(children: [for (final d in value.own) tile(d)]),
            if (value.shared.isNotEmpty) ...[
              const SectionTitle('Benimle paylaşılanlar'),
              PanelGroup(children: [for (final d in value.shared) tile(d)]),
            ],
            if (!value.plus && (value.own.isNotEmpty || value.shared.isNotEmpty))
              const Padding(
                padding: EdgeInsets.only(top: 8),
                child: Text("Plus bittiği için desteler kilitli; Plus'ı açınca yine oynarsın.",
                    style: TextStyle(fontSize: 13, color: LU.muted)),
              ),
          ],
        AsyncValue(:final error?) => [
            Padding(padding: const EdgeInsets.all(16), child: Text('$error', textAlign: TextAlign.center)),
            OutlinedButton(onPressed: () => ref.invalidate(ownDecksProvider), child: const Text('Tekrar dene')),
          ],
        _ => const [Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))],
      },
    );
  }
}
