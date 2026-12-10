import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import '../billing/coin_ui.dart';
import '../billing/coins_data.dart';
import '../own_decks/own_decks_data.dart';
import 'catalog_data.dart';

/// Full-screen page: category → play category (3rd level) → attribute, "Rastgele" on top of every list, or an own
/// deck. Decks are bought on the play category page but never played alone. Returns what to play, null when
/// closed; the caller starts the run.
Future<RunScope?> pickScope(BuildContext context, {required String mode}) => Navigator.of(context).push<RunScope>(
      MaterialPageRoute(fullscreenDialog: true, builder: (_) => CatalogPage(mode: mode)),
    );

class CatalogPage extends ConsumerStatefulWidget {
  const CatalogPage({super.key, required this.mode});

  /// timeline | streak (whose records are shown)
  final String mode;

  @override
  ConsumerState<CatalogPage> createState() => _CatalogPageState();
}

class _CatalogPageState extends ConsumerState<CatalogPage> {
  /// Open categories from the root down (slugs: the payload is refetched after a purchase).
  final _path = <String>[];
  bool _busy = false;

  void _back() => _path.isEmpty ? Navigator.of(context).pop() : setState(_path.removeLast);

  /// Asks for the attribute when there are several, then returns the scope.
  Future<void> _choose(List<CatalogAttribute> attributes, RunScope Function(String? attribute) scope) async {
    if (attributes.length == 1) {
      Navigator.of(context).pop(scope(attributes.first.key));
      return;
    }
    final key = await showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('Neye göre sıralansın?'),
        children: [
          for (final a in attributes)
            SimpleDialogOption(
              padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 14),
              onPressed: () => Navigator.pop(context, a.key),
              child: Text(a.name, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
            ),
          SimpleDialogOption(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 14),
            onPressed: () => Navigator.pop(context, ''),
            child: const Text('Rastgele', style: TextStyle(fontSize: 16, color: LU.muted)),
          ),
        ],
      ),
    );
    if (key == null || !mounted) return;
    Navigator.of(context).pop(scope(key.isEmpty ? null : key));
  }

  Future<void> _buy(CatalogDeck deck) async {
    final balance = ref.read(coinsProvider).value?.balance;
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(deck.name),
        content: Text('${deck.cards} kartlık bu desteyi ${deck.price} jetonla al; kalıcı olarak senin olur.'
            '${balance == null ? '' : '\n\nJetonun: $balance'}'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Vazgeç')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: Text('${deck.price} jetonla al')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    setState(() => _busy = true);
    try {
      await ref.read(coinServiceProvider).spend(spendDeck, target: deck.slug);
      ref.invalidate(catalogProvider);
      await ref.read(catalogProvider.future);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('${deck.name} artık senin.')));
      }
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

  /// The open category (null = the root list).
  CatalogCategory? _open(List<CatalogCategory> roots) {
    CatalogCategory? found;
    var level = roots;
    for (final slug in _path) {
      found = level.where((c) => c.slug == slug).firstOrNull;
      if (found == null) return null;
      level = found.children;
    }
    return found;
  }

  @override
  Widget build(BuildContext context) {
    final catalog = ref.watch(catalogProvider);
    ref.watch(coinsProvider); // the buy dialog shows the balance
    final open = catalog.value == null ? null : _open(catalog.value!);
    return PopScope(
      canPop: _path.isEmpty,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _back();
      },
      child: Scaffold(
        body: SafeArea(
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 12, 20, 8),
                child: Row(
                  children: [
                    CircleIconButton(
                      icon: _path.isEmpty ? Icons.close : Icons.chevron_left,
                      tooltip: _path.isEmpty ? 'Kapat' : 'Geri',
                      onPressed: _back,
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(open == null ? 'Kategori seç' : '${open.emoji.isEmpty ? '' : '${open.emoji} '}${open.name}',
                          style: display(20), maxLines: 1, overflow: TextOverflow.ellipsis),
                    ),
                  ],
                ),
              ),
              if (_busy) const LinearProgressIndicator(),
              Expanded(
                child: switch (catalog) {
                  AsyncValue(:final value?) => ListView(
                      padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
                      children: open == null ? _root(value) : _category(open),
                    ),
                  AsyncValue(:final error?) => GameMessage(
                      text: '$error', action: 'Tekrar dene', onAction: () => ref.invalidate(catalogProvider)),
                  _ => const Center(child: CircularProgressIndicator()),
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _root(List<CatalogCategory> roots) => [
        const Text(
          'Bir konu seç ya da rastgele oyna. Konuda aldığın desteler karışık gelir; rastgele oyunda bütün desteler gelir.',
          style: TextStyle(fontSize: 13, color: LU.muted, height: 1.4),
        ),
        const SizedBox(height: 12),
        if (roots.isEmpty)
          const Text('Şu an deste yok.')
        else
          PanelGroup(children: [
            _randomTile(null, roots.fold(0, (n, c) => n + c.decksOwned)),
            for (final c in roots) _categoryTile(c),
          ]),
        const SectionTitle('Kendi destelerin'),
        const _OwnDecks(),
      ];

  /// A random play category below [c] (null = anywhere; a play category = that one): the player picks own decks
  /// ([owned] of them here) or every deck, paid ones too.
  Widget _randomTile(CatalogCategory? c, int owned) => ListTile(
        leading: const Icon(Icons.shuffle, color: LU.accent),
        title: const Text('Rastgele', style: TextStyle(fontWeight: FontWeight.w700)),
        subtitle: Text(c == null
            ? 'Herhangi bir konudan'
            : c.playable
                ? 'Bu konunun destelerinden, rastgele parametreyle'
                : '${c.name} içinden bir konu'),
        trailing: const Icon(Icons.play_arrow),
        onTap: _busy ? null : () => _random(c, owned),
      );

  Future<void> _random(CatalogCategory? c, int owned) async {
    final ownedOnly = await showDialog<bool>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('Hangi destelerle?'),
        children: [
          SimpleDialogOption(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 14),
            onPressed: owned == 0 ? null : () => Navigator.pop(context, true),
            child: Text(owned == 0 ? 'Destelerim · henüz desten yok' : 'Destelerim · $owned deste',
                style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: owned == 0 ? LU.muted : null)),
          ),
          SimpleDialogOption(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 14),
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Tüm desteler', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
          ),
        ],
      ),
    );
    if (ownedOnly == null || !mounted) return;
    Navigator.of(context).pop(RunScope(category: c?.slug, random: true, ownedOnly: ownedOnly, name: 'Rastgele'));
  }

  Widget _categoryTile(CatalogCategory c) => ListTile(
        leading: c.emoji.isEmpty ? null : Text(c.emoji, style: const TextStyle(fontSize: 24)),
        title: Text(c.name, style: const TextStyle(fontWeight: FontWeight.w700)),
        subtitle: Text('${c.decksOwned} / ${c.decksTotal} deste senin'),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => setState(() => _path.add(c.slug)),
      );

  List<Widget> _category(CatalogCategory c) {
    if (!c.playable) {
      return [PanelGroup(children: [_randomTile(c, c.decksOwned), for (final child in c.children) _categoryTile(child)])];
    }
    final best = c.best[widget.mode];
    return [
      // The play category: the owned decks in it together.
      if (c.decksOwned == 0)
        const Text('Bu konuda desten yok. Aşağıdan jetonla deste açabilir ya da rastgele oynayabilirsin.',
            style: TextStyle(fontSize: 13, color: LU.muted, height: 1.4))
      else
        FilledButton.icon(
          onPressed: _busy
              ? null
              : () => _choose(c.attributes, (a) => RunScope(category: c.slug, attribute: a, name: c.name)),
          icon: const Icon(Icons.play_arrow),
          label: Text(
            c.decksOwned == 1 ? 'Oyna · 1 destenden' : 'Oyna · ${c.decksOwned} destenden karışık',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        ),
      if (best != null)
        Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Text('Rekorun: $best', style: const TextStyle(fontSize: 13, color: LU.muted)),
        ),
      const SectionTitle('Desteler'),
      // "Rastgele" as the first row, then the decks, owned first (server order)
      PanelGroup(children: [_randomTile(c, c.decksOwned), for (final d in c.decks) _deckTile(d)]),
    ];
  }

  /// Owned decks are listed; locked ones look passive, with their price to buy. A deck is never played alone.
  Widget _deckTile(CatalogDeck d) {
    final best = d.best[widget.mode];
    final info = ListTile(
      leading: Icon(d.owned ? Icons.style : Icons.lock_outline, color: d.owned ? LU.primary : LU.muted),
      title: Text(d.name, style: const TextStyle(fontWeight: FontWeight.w600)),
      subtitle: Text([
        if (d.topic.isNotEmpty) d.topic,
        '${d.cards} kart',
        d.attributes.map((a) => a.name).join(', '),
        if (best != null) 'rekor $best',
      ].join(' · ')),
      trailing: d.owned
          ? const Icon(Icons.check, color: LU.right)
          : MediaQuery.withClampedTextScaling(
              maxScaleFactor: 1,
              child: FilledButton.tonal(
                style: FilledButton.styleFrom(
                    minimumSize: const Size(0, 40), padding: const EdgeInsets.symmetric(horizontal: 14)),
                onPressed: _busy ? null : () => _buy(d),
                child: Text('${d.price} jeton'),
              ),
            ),
      onTap: d.owned || _busy ? null : () => _buy(d),
    );
    if (d.owned) return info;
    // passive look for the text; the price stays tappable
    return ListTileTheme.merge(textColor: LU.muted, child: info);
  }
}

/// Own and shared decks (Plus) at the end of the root list.
class _OwnDecks extends ConsumerWidget {
  const _OwnDecks();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final decks = ref.watch(ownDecksProvider).value;
    if (decks == null) return const LinearProgressIndicator();
    final playable = [...decks.own, ...decks.shared].where((d) => d.playable).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (playable.isNotEmpty)
          PanelGroup(children: [
            for (final d in playable)
              ListTile(
                leading: const Icon(Icons.style, color: LU.accent),
                title: Text(d.name, style: const TextStyle(fontWeight: FontWeight.w600)),
                subtitle: Text('${d.cards} kart · ${d.attributeName}${d.mine ? '' : ' · ${d.owner}'}'),
                trailing: const Icon(Icons.play_arrow),
                onTap: () => Navigator.of(context).pop(RunScope(customDeck: d.id, name: d.name)),
              ),
          ])
        else
          Text(decks.plus ? 'Henüz oynanabilir desten yok.' : 'Plus ile sınırsız sayıda kendi desteni yapabilirsin.',
              style: const TextStyle(fontSize: 13, color: LU.muted)),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          onPressed: () => context.push(decks.plus ? '/home/decks' : '/home/store'),
          icon: Icon(decks.plus ? Icons.edit_outlined : Icons.workspace_premium),
          label: Text(decks.plus ? 'Destelerini düzenle' : "Plus'a bak"),
        ),
      ],
    );
  }
}
