import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../billing/coin_ui.dart';
import '../billing/coins_data.dart';
import '../session/session_controller.dart';

/// What a run is narrowed to (`POST runs/` attribute / type / tag). Topics are free, tags need a jeton unlock
/// (for good) or Plus.
class RunFilter {
  const RunFilter({required this.difficulty, required this.attribute, this.type, this.tag, this.tagName});

  /// The filter of a run payload (`filter`: type / tag / tag_name), null for an unfiltered run.
  static RunFilter? ofRun(Map<String, dynamic> run) => switch (run['filter']) {
        {'type': final String? type, 'tag': final String? tag, 'tag_name': final String? tagName} => RunFilter(
            difficulty: run['difficulty'] as String? ?? 'normal',
            attribute: (run['attribute'] as Map)['key'] as String,
            type: type,
            tag: tag,
            tagName: tagName,
          ),
        _ => null,
      };

  final String difficulty;
  final String attribute;
  final String? type;
  final String? tag;

  /// Display name of [tag].
  final String? tagName;

  Map<String, String> get params => {'attribute': attribute, 'type': ?type, 'tag': ?tag};
}

class FilterTag {
  const FilterTag({required this.slug, required this.name, required this.cards, required this.unlocked, this.best});

  factory FilterTag.fromJson(Map<String, dynamic> json) => FilterTag(
        slug: json['slug'] as String,
        name: json['name'] as String,
        cards: json['cards'] as int,
        unlocked: json['unlocked'] as bool,
        best: json['best'] as int?,
      );

  final String slug;
  final String name;
  final int cards;
  final bool unlocked;

  /// The user's record with this tag (tag runs keep their own records).
  final int? best;
}

class FilterTopic {
  const FilterTopic(
      {required this.attribute, required this.type, required this.label, required this.cards, required this.tags});

  factory FilterTopic.fromJson(Map<String, dynamic> json) => FilterTopic(
        attribute: json['attribute'] as String,
        type: json['type'] as String?,
        label: json['label'] as String,
        cards: json['cards'] as int,
        tags: [for (final t in json['tags'] as List) FilterTag.fromJson(t as Map<String, dynamic>)],
      );

  final String attribute;
  final String? type;
  final String label;
  final int cards;
  final List<FilterTag> tags;
}

/// `GET runs/filters/?mode=&difficulty=`: only choices with enough cards for that mode / difficulty.
final runFiltersProvider =
    FutureProvider.autoDispose.family<List<FilterTopic>, (String, String)>((ref, key) async {
  ref.watch(currentUserIdProvider);
  final (mode, difficulty) = key;
  final data = await ref.watch(apiClientProvider).get('lineup/games/runs/filters/',
      query: {'mode': mode, 'difficulty': difficulty});
  return [for (final t in data['topics'] as List) FilterTopic.fromJson(t as Map<String, dynamic>)];
});

/// Bottom sheet: (Timeline: difficulty,) topic, optional tag. A locked tag is bought on the spot. Returns the
/// chosen filter (the caller starts the run), null when dismissed.
Future<RunFilter?> pickRunFilter(BuildContext context, {required String mode}) => showModalBottomSheet<RunFilter>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (context) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.75,
        maxChildSize: 0.95,
        builder: (context, scroll) => _FilterSheet(mode: mode, scroll: scroll),
      ),
    );

class _FilterSheet extends ConsumerStatefulWidget {
  const _FilterSheet({required this.mode, required this.scroll});

  final String mode;
  final ScrollController scroll;

  @override
  ConsumerState<_FilterSheet> createState() => _FilterSheetState();
}

class _FilterSheetState extends ConsumerState<_FilterSheet> {
  String _difficulty = 'normal';
  bool _busy = false;

  bool get _timeline => widget.mode == 'timeline';

  void _choose(FilterTopic topic, [FilterTag? tag]) => Navigator.pop(
        context,
        RunFilter(difficulty: _difficulty, attribute: topic.attribute, type: topic.type, tag: tag?.slug),
      );

  /// Locked tag: confirm, spend jeton (open for good), then play it.
  Future<void> _unlock(FilterTopic topic, FilterTag tag) async {
    final price = ref.read(coinsProvider).value?.price(spendFilter);
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('${tag.name} filtresi'),
        content: Text('${price == null ? 'Jetonla' : '$price jetonla'} bu filtreyi kalıcı olarak aç. '
            'Plus alırsan bütün filtreler açılır.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Vazgeç')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Aç ve oyna')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    setState(() => _busy = true);
    try {
      await ref.read(coinServiceProvider).spend(spendFilter, target: tag.slug);
      ref.invalidate(runFiltersProvider);
      if (mounted) _choose(topic, tag);
    } on ApiException catch (e) {
      if (!mounted) return;
      if (e.code == 'not_enough_coins') {
        showNotEnoughCoins(context);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final topics = ref.watch(runFiltersProvider((widget.mode, _timeline ? _difficulty : 'normal')));
    final price = ref.watch(coinsProvider).value?.price(spendFilter);
    return ListView(
      controller: widget.scroll,
      padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
      children: [
        Text('Konu seç', style: display(22)),
        const SizedBox(height: 4),
        Text(
          'Konular ücretsiz. Kilitli filtreleri ${price == null ? 'jetonla' : '$price jetonla'} kalıcı açabilirsin; '
          'filtreli turların rekoru ayrı tutulur.',
          style: const TextStyle(fontSize: 13, color: LU.muted),
        ),
        if (_timeline) ...[
          const SizedBox(height: 12),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'easy', label: Text('Kolay')),
              ButtonSegment(value: 'normal', label: Text('Normal')),
              ButtonSegment(value: 'hard', label: Text('Zor')),
            ],
            selected: {_difficulty},
            onSelectionChanged: (s) => setState(() => _difficulty = s.first),
          ),
        ],
        const SizedBox(height: 12),
        if (_busy) const LinearProgressIndicator(),
        switch (topics) {
          AsyncValue(:final value?) when value.isEmpty =>
            const Padding(padding: EdgeInsets.all(16), child: Text('Bu seviyede seçilebilecek konu yok.')),
          AsyncValue(:final value?) => Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final topic in value)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.fromLTRB(4, 4, 4, 10),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          ListTile(
                            title: Text(topic.label, style: const TextStyle(fontWeight: FontWeight.w700)),
                            subtitle: Text('${topic.cards} kart'),
                            trailing: const Icon(Icons.play_arrow),
                            onTap: _busy ? null : () => _choose(topic),
                          ),
                          if (topic.tags.isNotEmpty)
                            Padding(
                              padding: const EdgeInsets.symmetric(horizontal: 12),
                              child: Wrap(
                                spacing: 8,
                                runSpacing: 4,
                                children: [
                                  for (final tag in topic.tags)
                                    ActionChip(
                                      avatar: Icon(tag.unlocked ? Icons.play_arrow : Icons.lock_outline, size: 18),
                                      label: Text(tag.best == null ? tag.name : '${tag.name} · rekor ${tag.best}'),
                                      onPressed: _busy
                                          ? null
                                          : () => tag.unlocked ? _choose(topic, tag) : _unlock(topic, tag),
                                    ),
                                ],
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
          AsyncValue(:final error?) => Padding(padding: const EdgeInsets.all(16), child: Text('$error')),
          _ => const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
        },
      ],
    );
  }
}
