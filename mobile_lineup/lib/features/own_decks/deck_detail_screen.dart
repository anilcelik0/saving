import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import '../catalog/catalog_data.dart';
import '../home/energy_widgets.dart';
import '../home/home_data.dart';
import '../streak/streak_controller.dart';
import '../support/card_report_dialog.dart';
import '../timeline/timeline_controller.dart';
import 'own_decks_data.dart';

/// One own / shared deck. Owner: play, edit, invite players, take invites back, delete. Invited player: preview,
/// accept / decline, report, block; after accepting: play, leave.
class DeckDetailScreen extends ConsumerStatefulWidget {
  const DeckDetailScreen({super.key, required this.id});

  final String id;

  @override
  ConsumerState<DeckDetailScreen> createState() => _DeckDetailScreenState();
}

class _DeckDetailScreenState extends ConsumerState<DeckDetailScreen> {
  final _username = TextEditingController();
  bool _busy = false;

  OwnDecksApi get _api => ref.read(ownDecksApiProvider);

  @override
  void dispose() {
    _username.dispose();
    super.dispose();
  }

  void _say(String text) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _guard(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
    } on ApiException catch (e) {
      if (e.code == 'no_energy' && mounted) {
        await showNoEnergyDialog(context, ref);
      } else {
        _say(e.message);
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<bool> _confirm(String title, String text, String action) async =>
      await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text(title),
          content: Text(text),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Vazgeç')),
            FilledButton(onPressed: () => Navigator.pop(context, true), child: Text(action)),
          ],
        ),
      ) ??
      false;

  Future<void> _play(OwnDeck deck, String mode) async {
    final home = ref.read(homeProvider).value;
    if (home?.playing[mode] != null &&
        !await _confirm('Devam eden tur var', 'Yeni tur başlarsa devam eden turun kapanır.', 'Başlat')) {
      return;
    }
    await _guard(() async {
      final scope = RunScope(customDeck: deck.id, name: deck.name);
      if (mode == 'timeline') {
        await ref.read(timelineApiProvider).start(scope: scope);
      } else {
        await ref.read(streakApiProvider).start(scope: scope);
      }
      ref.invalidate(homeProvider);
      if (mounted) await context.push('/home/$mode'); // opens the run being played
    });
  }

  Future<void> _invite() => _guard(() async {
        final name = _username.text.trim();
        if (name.isEmpty) return;
        await _api.invite(widget.id, name);
        _username.clear();
        ref.invalidate(ownDeckProvider(widget.id));
        _say('$name davet edildi.');
      });

  Future<void> _delete(OwnDeck deck) async {
    if (!await _confirm('Deste silinsin mi?', '“${deck.name}” ve kartları kalıcı olarak silinir.', 'Sil')) return;
    await _guard(() async {
      await _api.delete(deck.id);
      if (mounted) context.pop();
    });
  }

  Future<void> _respond(String inviteId, bool accept) => _guard(() async {
        await _api.respond(inviteId, accept: accept);
        ref.invalidate(deckInvitesProvider);
        ref.invalidate(ownDecksProvider);
        ref.invalidate(homeProvider);
        if (!mounted) return;
        _say(accept ? 'Deste eklendi; artık oynayabilirsin.' : 'Davet reddedildi.');
        context.pop();
      });

  Future<void> _leave(OwnDeck deck, String inviteId) async {
    if (!await _confirm('Desteden ayrıl', '“${deck.name}” listenden çıkar; sahibi seni yeniden davet edemez.', 'Ayrıl')) {
      return;
    }
    await _guard(() async {
      await _api.respond(inviteId, accept: false);
      ref.invalidate(ownDecksProvider);
      if (mounted) context.pop();
    });
  }

  Future<void> _block(String owner) async {
    if (!await _confirm('$owner engellensin mi?',
        'Birbirinize deste daveti ve meydan okuma gönderemezsiniz; paylaşılan desteler kapanır.', 'Engelle')) {
      return;
    }
    await _guard(() async {
      await _api.block(owner);
      ref.invalidate(deckInvitesProvider);
      ref.invalidate(ownDecksProvider);
      ref.invalidate(homeProvider);
      if (!mounted) return;
      _say('$owner engellendi.');
      context.pop();
    });
  }

  @override
  Widget build(BuildContext context) {
    final async = ref.watch(ownDeckProvider(widget.id));
    return LuPage(
      title: async.value?.deck.name ?? 'Deste',
      body: switch (async) {
        AsyncValue(:final value?) => ListView(
            padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
            children: _body(context, value),
          ),
        AsyncValue(:final error?) => GameMessage(
            text: '$error', action: 'Tekrar dene', onAction: () => ref.invalidate(ownDeckProvider(widget.id))),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }

  List<Widget> _body(BuildContext context, OwnDeckDetail d) {
    final deck = d.deck;
    final inviteId = d.myInviteId;
    final pending = inviteId != null && d.myInviteStatus == 'pending';
    final decks = ref.watch(ownDecksProvider).value;
    final minCards = decks?.minCards ?? 4;
    final plus = decks?.plus ?? true; // without Plus a deck can only be looked at and deleted
    return [
      Text([
        '${deck.cards} kart',
        deck.attributeName,
        '${d.lowerLabel} / ${d.higherLabel}',
        if (!deck.mine) 'sahibi ${deck.owner}',
      ].join(' · '), style: const TextStyle(color: LU.muted)),
      if (deck.hidden)
        const Padding(
          padding: EdgeInsets.only(top: 8),
          child: Text('Bu deste inceleme nedeniyle kapatıldı.', style: TextStyle(color: LU.wrong)),
        ),
      const SizedBox(height: 12),
      if (_busy) const LinearProgressIndicator(),
      if (pending) ...[
        Row(
          children: [
            Expanded(
              child: FilledButton(
                  onPressed: _busy ? null : () => _respond(inviteId, true), child: const Text('Kabul et')),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: OutlinedButton(
                  onPressed: _busy ? null : () => _respond(inviteId, false), child: const Text('Reddet')),
            ),
          ],
        ),
      ] else ...[
        Row(
          children: [
            Expanded(
              child: FilledButton(
                style: FilledButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 8)),
                onPressed: _busy || !deck.playable ? null : () => _play(deck, 'timeline'),
                child: const FittedBox(fit: BoxFit.scaleDown, child: Text('Zaman Çizgisi')),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: FilledButton(
                onPressed: _busy || !deck.playable ? null : () => _play(deck, 'streak'),
                child: const Text('Seri'),
              ),
            ),
          ],
        ),
        if (!deck.playable && !deck.hidden)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text(
                deck.cards < minCards ? 'Oynamak için en az $minCards kart gerekir.' : 'Oynamak için Plus gerekir.',
                style: const TextStyle(fontSize: 13, color: LU.muted)),
          ),
      ],
      if (deck.mine) ...[
        const SizedBox(height: 8),
        Row(
          children: [
            Expanded(
              child: OutlinedButton.icon(
                onPressed: _busy || !plus
                    ? null
                    : () async {
                        await context.push('/home/decks/${deck.id}/edit');
                        ref.invalidate(ownDeckProvider(widget.id));
                      },
                icon: const Icon(Icons.edit_outlined),
                label: const Text('Düzenle'),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: OutlinedButton.icon(
                onPressed: _busy ? null : () => _delete(deck),
                icon: const Icon(Icons.delete_outline),
                label: const Text('Sil'),
              ),
            ),
          ],
        ),
        const SectionTitle('Paylaş'),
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
            FilledButton(onPressed: _busy || !plus ? null : _invite, child: const Text('Davet et')),
          ],
        ),
        const SizedBox(height: 6),
        const Text('Yalnızca Plus oyuncusu davet edilebilir; desteyi oynar, değiştiremez ve başkasıyla paylaşamaz.',
            style: TextStyle(fontSize: 13, color: LU.muted)),
        if (d.invites.any((i) => i.status != 'revoked')) ...[
          const SizedBox(height: 8),
          PanelGroup(children: [
            for (final i in d.invites)
              if (i.status != 'revoked')
                ListTile(
                  dense: true,
                  leading: const Icon(Icons.person_outline),
                  title: Text(i.username),
                  subtitle: Text(i.statusText),
                  trailing: i.status == 'declined'
                      ? null
                      : TextButton(
                          onPressed: _busy
                              ? null
                              : () => _guard(() async {
                                    await _api.revoke(i.id);
                                    ref.invalidate(ownDeckProvider(widget.id));
                                  }),
                          child: const Text('Geri al'),
                        ),
                ),
          ]),
        ],
      ],
      const SectionTitle('Kartlar'),
      if (d.cards.isEmpty)
        const Text('Henüz kart yok.', style: TextStyle(fontSize: 13, color: LU.muted))
      else
        PanelGroup(children: [
          for (final c in d.cards)
            ListTile(
              dense: true,
              title: Text(c.title, style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: c.subtitle.isEmpty ? null : Text(c.subtitle),
              trailing: Text(c.display, style: display(15, color: LU.primary)),
            ),
        ]),
      if (!deck.mine) ...[
        const SizedBox(height: 12),
        Wrap(
          spacing: 4,
          children: [
            if (inviteId != null && !pending)
              TextButton.icon(
                onPressed: _busy ? null : () => _leave(deck, inviteId),
                icon: const Icon(Icons.logout),
                label: const Text('Desteden ayrıl'),
              ),
            TextButton.icon(
              onPressed: () => showReportDialog(
                context,
                title: 'Desteyi bildir',
                about: '${deck.name} · ${deck.owner}',
                hint: 'Sorun nedir? (ör. uygunsuz içerik)',
                relatedType: 'lineup.custom_deck',
                relatedId: deck.id,
                data: const {'screen': 'own_deck'},
              ),
              icon: const Icon(Icons.flag_outlined),
              label: const Text('Bildir'),
            ),
            TextButton.icon(
              onPressed: _busy ? null : () => _block(deck.owner),
              icon: const Icon(Icons.block),
              label: Text('${deck.owner} kişisini engelle'),
            ),
          ],
        ),
      ],
    ];
  }
}
