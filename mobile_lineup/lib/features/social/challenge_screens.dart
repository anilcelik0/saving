import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import 'challenge_data.dart';

String outcomeText(String? outcome) => switch (outcome) {
      'win' => 'Kazandın',
      'lose' => 'Kaybettin',
      'tie' => 'Berabere',
      _ => 'Oynanıyor',
    };

/// " · 2 joker, 1 devam" after a score (nothing without help).
String helpText(int jokers, int continues) {
  final parts = [if (jokers > 0) '$jokers joker', if (continues > 0) '$continues devam'];
  return parts.isEmpty ? '' : ' · ${parts.join(', ')}';
}

/// Incoming, played and sent challenges + join by code.
class ChallengesScreen extends ConsumerStatefulWidget {
  const ChallengesScreen({super.key});

  @override
  ConsumerState<ChallengesScreen> createState() => _ChallengesScreenState();
}

class _ChallengesScreenState extends ConsumerState<ChallengesScreen> {
  final _code = TextEditingController();

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  void _join() {
    final code = _code.text.trim().toUpperCase();
    if (code.length < 4) return;
    context.push('/home/challenges/$code');
  }

  @override
  Widget build(BuildContext context) {
    final lists = ref.watch(challengeListsProvider);
    Widget section(String title, List<ChallengeRow> rows, Widget Function(ChallengeRow) tile, String empty) => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SectionTitle(title),
            if (rows.isEmpty)
              Text(empty, style: const TextStyle(fontSize: 13, color: LU.muted))
            else
              PanelGroup(children: [for (final r in rows) tile(r)]),
          ],
        );
    ListTile row(ChallengeRow r, String subtitle) => ListTile(
          title: Text('${r.modeLabel} · ${r.attribute}', style: const TextStyle(fontWeight: FontWeight.w600)),
          subtitle: Text(subtitle),
          trailing: const Icon(Icons.chevron_right),
          onTap: () async {
            await context.push('/home/challenges/${r.code}');
            ref.invalidate(challengeListsProvider);
          },
        );
    return LuPage.list(
      title: 'Meydan okumalar',
      onRefresh: () => ref.refresh(challengeListsProvider.future),
      children: [
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _code,
                    textCapitalization: TextCapitalization.characters,
                    autocorrect: false,
                    onSubmitted: (_) => _join(),
                    decoration: const InputDecoration(labelText: 'Kodla katıl'),
                  ),
                ),
                const SizedBox(width: 8),
                FilledButton(onPressed: _join, child: const Text('Aç')),
              ],
            ),
            const SizedBox(height: 8),
            const Text('Meydan okumak için bir Zaman Çizgisi ya da Seri turunu bitir, sonra "Arkadaşına meydan oku".',
                style: TextStyle(fontSize: 13, color: LU.muted)),
            switch (lists) {
              AsyncValue(:final value?) => Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    section('Gelen', value.incoming,
                        (r) => row(r, '${r.creator} · hedef ${r.creatorScore}'), 'Sana gönderilen meydan okuma yok.'),
                    section('Oynadıklarım', value.played,
                        (r) => row(r, '${r.creator}: ${r.creatorScore} · sen: ${r.myEntry?.score ?? '-'}'
                            '${helpText(r.myEntry?.jokersUsed ?? 0, r.myEntry?.continuesUsed ?? 0)} · ${outcomeText(r.myEntry?.outcome)}'),
                        'Henüz bir meydan okuma oynamadın.'),
                    section('Gönderdiklerim', value.sent,
                        (r) => row(r, 'skorun ${r.creatorScore} · ${r.entries ?? 0} kişi oynadı'
                            '${r.expired ? ' · süresi doldu' : ''}'),
                        'Henüz meydan okumadın.'),
                  ],
                ),
              AsyncValue(:final error?) => ListTile(
                  leading: const Icon(Icons.error_outline),
                  title: Text('$error'),
                  onTap: () => ref.invalidate(challengeListsProvider),
                ),
              _ => const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
            },
      ],
    );
  }
}

/// One challenge: the creator shares / sends it and sees results; others accept (free) and compare.
class ChallengeScreen extends ConsumerStatefulWidget {
  const ChallengeScreen({super.key, required this.code});

  final String code;

  @override
  ConsumerState<ChallengeScreen> createState() => _ChallengeScreenState();
}

class _ChallengeScreenState extends ConsumerState<ChallengeScreen> {
  final _username = TextEditingController();
  bool _busy = false;

  @override
  void dispose() {
    _username.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _play(Challenge c) => _run(() async {
        final runId = await ref.read(socialApiProvider).accept(c.code);
        ref.invalidate(challengeListsProvider); // no longer a new one, also when the run is left with "Ana menü"
        if (!mounted) return;
        await context.push(c.playRoute(runId));
        ref.invalidate(challengeProvider(widget.code));
      });

  Future<void> _send(Challenge c) => _run(() async {
        final name = _username.text.trim();
        if (name.isEmpty) return;
        await ref.read(socialApiProvider).send(c.code, name);
        _username.clear();
        if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$name kişisine gönderildi.')));
      });

  @override
  Widget build(BuildContext context) {
    final async = ref.watch(challengeProvider(widget.code.toUpperCase()));
    return LuPage(
      title: 'Meydan okuma ${widget.code.toUpperCase()}',
      body: switch (async) {
        AsyncValue(:final value?) => RefreshIndicator(
            onRefresh: () => ref.refresh(challengeProvider(widget.code.toUpperCase()).future),
            child: _body(context, value),
          ),
        AsyncValue(:final error?) => Center(
            child: Padding(padding: const EdgeInsets.all(24), child: Text('$error', textAlign: TextAlign.center)),
          ),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }

  Widget _body(BuildContext context, Challenge c) {
    final mine = c.myEntry;
    final unit = c.mode == 'timeline' ? 'kart' : 'seri';
    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
      children: [
        Text(c.isCreator ? 'Senin meydan okuman' : '${c.creator} sana meydan okuyor', style: display(24)),
        const SizedBox(height: 4),
        Text('${c.modeLabel} · ${c.attribute}', style: const TextStyle(color: LU.muted)),
        const SizedBox(height: 14),
        Panel(
          child: Row(
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Hedef', style: TextStyle(fontSize: 13, color: LU.muted)),
                  Text('${c.creatorScore}', style: display(36, color: LU.accentText)),
                ],
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Text(
                  '$unit${helpText(c.creatorJokers, c.creatorContinues)}\n${c.expired ? 'Süresi doldu' : 'Son gün: '
                      '${c.expiresAt.day}.${c.expiresAt.month}.${c.expiresAt.year} · aynı kartlar, aynı sıra'}',
                  style: const TextStyle(fontSize: 13, color: LU.muted, height: 1.4),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        if (c.isCreator) ...[
          FilledButton.icon(
            onPressed: c.expired ? null : () => SharePlus.instance.share(ShareParams(text: c.shareText)),
            icon: const Icon(Icons.share),
            label: const Text('Linki paylaş'),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _username,
                  autocorrect: false,
                  decoration: const InputDecoration(labelText: 'Kullanıcı adı'),
                ),
              ),
              const SizedBox(width: 8),
              FilledButton(onPressed: _busy || c.expired ? null : () => _send(c), child: const Text('Gönder')),
            ],
          ),
        ] else if (mine == null) ...[
          FilledButton.icon(
            onPressed: _busy || c.expired ? null : () => _play(c),
            icon: const Icon(Icons.play_arrow),
            label: const Text('Kabul et ve oyna (ücretsiz)'),
          ),
        ] else if (!mine.finished) ...[
          FilledButton.icon(
            onPressed: _busy ? null : () => _play(c),
            icon: const Icon(Icons.play_arrow),
            label: Text('Devam et · şu an ${mine.score}'),
          ),
        ] else
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: switch (mine.outcome) {
                'win' => const Color(0xFFDDF5E6),
                'lose' => const Color(0xFFFDE4E4),
                _ => LU.surface,
              },
              borderRadius: BorderRadius.circular(24),
            ),
            child: Row(
              children: [
                const Icon(Icons.emoji_events, color: LU.accent, size: 32),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('${outcomeText(mine.outcome)}!', style: display(22)),
                      Text('Sen ${mine.score}${helpText(mine.jokersUsed, mine.continuesUsed)} – ${c.creator} ${c.creatorScore}'
                          '${helpText(c.creatorJokers, c.creatorContinues)}'),
                    ],
                  ),
                ),
              ],
            ),
          ),
        const SectionTitle('Oynayanlar'),
        if (c.entries.isEmpty)
          const Text('Henüz kimse oynamadı.', style: TextStyle(fontSize: 13, color: LU.muted))
        else
          PanelGroup(children: [
            for (final e in c.entries)
              ListTile(
                leading: Icon(e.finished ? Icons.check_circle_outline : Icons.hourglass_empty),
                title: Text(e.username),
                subtitle: Text(e.finished
                    ? '${e.score} $unit${helpText(e.jokersUsed, e.continuesUsed)} · ${switch (e.outcome) {
                        'win' => c.isCreator ? 'kaybettin' : '${c.creator} kaybetti',
                        'lose' => c.isCreator ? 'kazandın' : '${c.creator} kazandı',
                        _ => 'berabere',
                      }}'
                    : 'oynuyor'),
              ),
          ]),
      ],
    );
  }
}
