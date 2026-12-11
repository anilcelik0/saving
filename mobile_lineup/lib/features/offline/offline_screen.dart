import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import '../catalog/catalog_data.dart';
import '../streak/streak_controller.dart';
import '../timeline/timeline_controller.dart';
import 'offline_pack.dart';
import 'offline_sync.dart';

/// Offline play: the user's own decks downloaded to the device (offline pack). Runs are uploaded when a connection is
/// there and count then (offline_sync.dart).
class OfflineScreen extends ConsumerWidget {
  const OfflineScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final async = ref.watch(offlinePackProvider);
    final pack = async.value;
    return LuPage.list(
      title: 'Çevrimdışı',
      children: [
        const Text(
          'Sahip olduğun desteler cihazına indi; internet olmadan da oynayabilirsin. Enerji harcanmaz; joker ve devam '
          'jetonunla kullanılır. Turların internet gelince kaydedilir: rekorun sayılır, meydan okuma açılır.',
          style: TextStyle(fontSize: 13, color: LU.muted, height: 1.4),
        ),
        const SizedBox(height: 12),
        if (async.isLoading)
          const LinearProgressIndicator()
        else if (pack == null || pack.isEmpty)
          const Panel(
            child: Text(
              'Cihazda deste yok. İnternete bağlıyken mağazadan deste aldığında desteler buraya iner.',
              style: TextStyle(color: LU.muted),
            ),
          )
        else ...[
          PanelGroup(children: [
            ListTile(
              leading: const Icon(Icons.shuffle, color: LU.accent),
              title: const Text('Rastgele', style: TextStyle(fontWeight: FontWeight.w600)),
              subtitle: const Text('Destelerinden rastgele bir kategori'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => _choose(context, ref, pack,
                  const RunScope(random: true, offline: true, name: 'Rastgele'), const []),
            ),
          ]),
          for (final main in {for (final p in pack.playCategories) p.main}) ...[
            SectionTitle(main),
            PanelGroup(children: [
              for (final p in pack.playCategories.where((p) => p.main == main))
                if (pack.commonAttributes(p.slug).isNotEmpty)
                  ListTile(
                    leading: const Icon(Icons.style, color: LU.accent),
                    title: Text(p.name.split(' › ').last, style: const TextStyle(fontWeight: FontWeight.w600)),
                    subtitle: Text('${pack.decksOf(p.slug).length} deste'),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => _choose(context, ref, pack,
                        RunScope(category: p.slug, offline: true, name: p.name), pack.commonAttributes(p.slug)),
                  ),
            ]),
          ],
          if (pack.ownDecks.isNotEmpty) ...[
            const SectionTitle('Kendi destelerin'),
            PanelGroup(children: [
              for (final d in pack.ownDecks)
                ListTile(
                  leading: const Icon(Icons.edit_note, color: LU.accent),
                  title: Text(d.name, style: const TextStyle(fontWeight: FontWeight.w600)),
                  subtitle: Text('${d.cards.length} kart · ${d.attribute.name}'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => _choose(context, ref, pack, RunScope(customDeck: d.id, offline: true, name: d.name), const []),
                ),
            ]),
          ],
        ],
      ],
    );
  }

  Future<void> _choose(BuildContext context, WidgetRef ref, OfflinePack pack, RunScope scope,
      List<PackAttribute> attributes) async {
    final picked = await showModalBottomSheet<(String, String?)>(
      context: context,
      showDragHandle: true,
      builder: (context) => _ModeSheet(title: scope.name, attributes: attributes),
    );
    if (picked == null || !context.mounted) return;
    final (mode, attribute) = picked;
    final chosen = RunScope(
        category: scope.category,
        customDeck: scope.customDeck,
        random: scope.random,
        attribute: attribute,
        offline: true,
        name: scope.name);
    try {
      final id = mode == 'timeline'
          ? (await ref.read(timelineApiProvider).start(scope: chosen)).id
          : (await ref.read(streakApiProvider).start(scope: chosen)).id;
      if (context.mounted) context.push('/offline/$mode?run=$id');
    } on ApiException catch (e) {
      if (context.mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }
}

/// Mode, and the attribute where the decks have several in common (null = random).
class _ModeSheet extends StatefulWidget {
  const _ModeSheet({required this.title, required this.attributes});

  final String title;
  final List<PackAttribute> attributes;

  @override
  State<_ModeSheet> createState() => _ModeSheetState();
}

class _ModeSheetState extends State<_ModeSheet> {
  String? _attribute;

  @override
  Widget build(BuildContext context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(widget.title, style: display(20)),
              if (widget.attributes.length > 1) ...[
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    ChoiceChip(
                      label: const Text('Rastgele'),
                      selected: _attribute == null,
                      onSelected: (_) => setState(() => _attribute = null),
                    ),
                    for (final a in widget.attributes)
                      ChoiceChip(
                        label: Text(a.name),
                        selected: _attribute == a.key,
                        onSelected: (_) => setState(() => _attribute = a.key),
                      ),
                  ],
                ),
              ],
              const SizedBox(height: 16),
              FilledButton.icon(
                onPressed: () => Navigator.pop(context, ('timeline', _attribute)),
                icon: const Icon(Icons.timeline),
                label: const Text('Zaman Çizgisi'),
              ),
              const SizedBox(height: 8),
              OutlinedButton.icon(
                onPressed: () => Navigator.pop(context, ('streak', _attribute)),
                icon: const Icon(Icons.swap_vert),
                label: const Text('Seri'),
              ),
            ],
          ),
        ),
      );
}
