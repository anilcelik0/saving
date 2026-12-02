import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/providers.dart';
import '../billing/coin_ui.dart';
import '../billing/coins_data.dart';
import '../session/session_controller.dart';

class ArchiveEntry {
  const ArchiveEntry({required this.number, required this.date, required this.attribute, required this.status,
      required this.solvedIn, required this.unlocked});

  factory ArchiveEntry.fromJson(Map<String, dynamic> json) => ArchiveEntry(
        number: json['number'] as int,
        date: DateTime.parse(json['date'] as String),
        attribute: json['attribute'] as String,
        status: json['status'] as String,
        solvedIn: json['solved_in'] as int?,
        unlocked: json['unlocked'] as bool? ?? true,
      );

  final int number;
  final DateTime date;
  final String attribute;

  /// new | playing | won | lost
  final String status;
  final int? solvedIn;

  /// Plus, or bought with jeton (`lineup.archive`); a locked puzzle is bought before it opens.
  final bool unlocked;
}

/// `GET daily/archive/`: every past puzzle; [ArchiveEntry.unlocked] says which can be played.
final archiveProvider = FutureProvider.autoDispose<List<ArchiveEntry>>((ref) async {
  ref.watch(currentUserIdProvider);
  final data = await ref.watch(apiClientProvider).get('lineup/games/daily/archive/');
  return [for (final p in data['puzzles'] as List) ArchiveEntry.fromJson(p as Map<String, dynamic>)];
});

/// Past daily puzzles: open with Plus, or one by one for jeton (kept for good). Solving one later does not count
/// for the daily streak and earns no jeton.
class ArchiveScreen extends ConsumerWidget {
  const ArchiveScreen({super.key});

  Future<void> _open(BuildContext context, WidgetRef ref, ArchiveEntry p) async {
    if (!p.unlocked) {
      final price = ref.read(coinsProvider).value?.price(spendArchive);
      final ok = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text('#${p.number} bulmacası'),
          content: Text('Bu bulmacayı ${price == null ? 'jetonla' : '$price jetonla'} aç. '
              'Plus alırsan bütün arşiv açılır.'),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Vazgeç')),
            TextButton(
              onPressed: () {
                Navigator.pop(context, false);
                context.push('/home/store');
              },
              child: const Text('Plus'),
            ),
            FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Aç')),
          ],
        ),
      );
      if (ok != true || !context.mounted) return;
      try {
        await ref.read(coinServiceProvider).spend(spendArchive, target: '${p.number}');
      } on ApiException catch (e) {
        if (!context.mounted) return;
        if (e.code == 'not_enough_coins') {
          showNotEnoughCoins(context);
        } else {
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
        }
        return;
      }
    }
    if (!context.mounted) return;
    await context.push('/home/archive/${p.number}');
    ref.invalidate(archiveProvider);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final archive = ref.watch(archiveProvider);
    final price = ref.watch(coinsProvider).value?.price(spendArchive);
    return LuPage(
      title: 'Geçmiş bulmacalar',
      body: switch (archive) {
        AsyncValue(:final error?) => Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Padding(padding: const EdgeInsets.all(24), child: Text('$error', textAlign: TextAlign.center)),
                FilledButton(onPressed: () => ref.invalidate(archiveProvider), child: const Text('Tekrar dene')),
              ],
            ),
          ),
        AsyncValue(:final value?) when value.isEmpty => const Center(child: Text('Henüz geçmiş bulmaca yok.')),
        AsyncValue(:final value?) => RefreshIndicator(
            onRefresh: () => ref.refresh(archiveProvider.future),
            child: ListView(
              padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
              children: [
                PanelGroup(children: [
                for (final p in value)
                  ListTile(
                    leading: p.unlocked
                        ? Text(switch (p.status) {
                            'won' => '🟩',
                            'lost' => '🟥',
                            'playing' => '🟨',
                            _ => '⬜',
                          }, style: const TextStyle(fontSize: 22))
                        : const Icon(Icons.lock_outline),
                    title: Text('#${p.number} · ${p.attribute}'),
                    subtitle: Text('${p.date.day}.${p.date.month}.${p.date.year}'
                        '${p.solvedIn != null ? ' · ${p.solvedIn}. denemede çözüldü' : ''}'),
                    trailing: p.unlocked
                        ? const Icon(Icons.chevron_right)
                        : Text(price == null ? 'Kilitli' : '$price jeton'),
                    onTap: () => _open(context, ref, p),
                  ),
                ]),
              ],
            ),
          ),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }
}
