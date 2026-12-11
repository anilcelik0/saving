import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../offline/offline_sync.dart';
import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/providers.dart';
import '../../core/theme.dart';
import '../catalog/catalog_data.dart';
import 'coin_ui.dart';
import 'coins_data.dart';

/// A deck as the store lists it: with its main category and play category.
class ShopDeck {
  const ShopDeck({required this.deck, required this.main, required this.play});

  final CatalogDeck deck;
  final String main;
  final String play;
}

/// Every deck of the catalog, flattened (a deck sits under exactly one play category).
final shopDecksProvider = FutureProvider.autoDispose<List<ShopDeck>>((ref) async {
  final roots = await ref.watch(catalogProvider.future);
  final found = <ShopDeck>[];
  void walk(CatalogCategory c, String main) {
    if (c.playable) {
      for (final d in c.decks) {
        found.add(ShopDeck(deck: d, main: main, play: c.name));
      }
    }
    for (final child in c.children) {
      walk(child, main);
    }
  }

  for (final root in roots) {
    walk(root, root.name);
  }
  return found;
});

/// `GET catalog/decks/<slug>/`: the store preview (card titles, no values).
final _previewProvider = FutureProvider.autoDispose.family<Map<String, dynamic>, String>((ref, slug) async {
  final data = await ref.watch(apiClientProvider).get('lineup/games/catalog/decks/$slug/');
  return data as Map<String, dynamic>;
});

/// The deck's bottom sheet: path, attributes, the 12 card titles and the buy button.
Future<void> showDeckPreview(BuildContext context, ShopDeck deck) => showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      backgroundColor: LU.surface,
      builder: (context) => _DeckSheet(deck: deck),
    );

class _DeckSheet extends ConsumerStatefulWidget {
  const _DeckSheet({required this.deck});

  final ShopDeck deck;

  @override
  ConsumerState<_DeckSheet> createState() => _DeckSheetState();
}

class _DeckSheetState extends ConsumerState<_DeckSheet> {
  bool _busy = false;

  Future<void> _buy() async {
    final deck = widget.deck.deck;
    setState(() => _busy = true);
    try {
      await ref.read(coinServiceProvider).spend(spendDeck, target: deck.slug);
      ref.invalidate(offlineSyncProvider); // the new deck goes to the device
      ref.invalidate(catalogProvider);
      if (!mounted) return;
      final messenger = ScaffoldMessenger.of(context);
      Navigator.pop(context);
      messenger.showSnackBar(SnackBar(content: Text('${deck.name} artık senin.')));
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
    final deck = widget.deck.deck;
    final preview = ref.watch(_previewProvider(deck.slug));
    final balance = ref.watch(coinsProvider).value?.balance;
    final data = preview.value;
    final path = (data?['path'] as List?)?.cast<String>() ?? [widget.deck.main, widget.deck.play];
    final cards = (data?['cards'] as List?)?.cast<String>() ?? const <String>[];
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(path.join(' › '), style: const TextStyle(fontSize: 13, color: LU.muted)),
            const SizedBox(height: 2),
            Text(deck.name, style: display(26)),
            const SizedBox(height: 12),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                for (final a in deck.attributes)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(color: LU.primarySoft, borderRadius: BorderRadius.circular(14)),
                    child: Text(a.name,
                        style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: LU.onPrimarySoft)),
                  ),
              ],
            ),
            const SizedBox(height: 16),
            Text('${deck.cards} KART · DEĞERLER OYUNDA AÇILIR',
                style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: LU.muted, letterSpacing: 0.5)),
            const SizedBox(height: 8),
            if (preview.hasError)
              Text('Kartlar yüklenemedi: ${preview.error}', style: const TextStyle(color: LU.wrong))
            else if (data == null)
              const Padding(padding: EdgeInsets.symmetric(vertical: 24), child: LinearProgressIndicator())
            else
              GridView.count(
                crossAxisCount: 3,
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                mainAxisSpacing: 8,
                crossAxisSpacing: 8,
                childAspectRatio: 1.55,
                children: [
                  for (final title in cards)
                    Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: LU.bg,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: LU.line),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(title,
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, height: 1.2)),
                          Text('? ? ?', style: display(13, color: LU.muted)),
                        ],
                      ),
                    ),
                ],
              ),
            const SizedBox(height: 16),
            if (deck.owned)
              const Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(Icons.check_circle, color: LU.right),
                  SizedBox(width: 8),
                  Text('Bu deste sende', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                ],
              )
            else ...[
              const Text(
                'Kalıcı olarak senin olur; kategorisinde kendi destelerinle oynarken kullanılır.',
                style: TextStyle(fontSize: 13, color: LU.muted),
              ),
              const SizedBox(height: 12),
              FilledButton.icon(
                style: FilledButton.styleFrom(backgroundColor: LU.accent, minimumSize: const Size.fromHeight(52)),
                onPressed: _busy ? null : _buy,
                icon: _busy
                    ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.toll),
                label: Text('${deck.price} jetonla al'),
              ),
              if (balance != null)
                Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text('Jetonun: $balance',
                      textAlign: TextAlign.center, style: const TextStyle(fontSize: 12, color: LU.muted)),
                ),
            ],
          ],
        ),
      ),
    );
  }
}

/// Three small cards fanned out: the deck's picture in the store.
class _Fan extends StatelessWidget {
  const _Fan({required this.owned});

  final bool owned;

  @override
  Widget build(BuildContext context) {
    Widget card(double angle) => Transform.rotate(
          angle: angle,
          child: Container(
            width: 22,
            height: 30,
            margin: const EdgeInsets.symmetric(horizontal: 2),
            decoration: BoxDecoration(color: LU.surface, borderRadius: BorderRadius.circular(5)),
          ),
        );
    return Container(
      height: 64,
      decoration: BoxDecoration(
        color: owned ? const Color(0xFFE3F5EA) : LU.accentSoft,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [card(-0.17), card(0), card(0.17)]),
    );
  }
}

/// A deck in the store's 2-column grid ("Yeni desteler").
class DeckCard extends StatelessWidget {
  const DeckCard({super.key, required this.deck});

  final ShopDeck deck;

  @override
  Widget build(BuildContext context) {
    final d = deck.deck;
    return Container(
      decoration: BoxDecoration(color: LU.surface, borderRadius: BorderRadius.circular(20), boxShadow: LU.shadow),
      child: Material(
        type: MaterialType.transparency,
        child: InkWell(
          borderRadius: BorderRadius.circular(20),
          onTap: () => showDeckPreview(context, deck),
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _Fan(owned: d.owned),
                const SizedBox(height: 8),
                SizedBox(
                  height: 38,
                  child: Text(d.name,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15, height: 1.25)),
                ),
                Text('${deck.main} · ${d.cards} kart',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 12, color: LU.muted)),
                const SizedBox(height: 8),
                _PriceChip(deck: d),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _PriceChip extends StatelessWidget {
  const _PriceChip({required this.deck});

  final CatalogDeck deck;

  @override
  Widget build(BuildContext context) => Container(
        height: 34,
        padding: const EdgeInsets.symmetric(horizontal: 12),
        decoration: BoxDecoration(
          color: deck.owned ? const Color(0xFFE3F5EA) : LU.accentSoft,
          borderRadius: BorderRadius.circular(17),
        ),
        // shrinks as a ListTile trailing, fills (centered) in the deck card
        child: Row(
          mainAxisSize: MainAxisSize.min,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(deck.owned ? 'Sende' : '${deck.price} jeton',
                style: TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 13,
                    color: deck.owned ? const Color(0xFF17773F) : LU.onAccentSoft)),
          ],
        ),
      );
}

/// "Tüm desteler": search, main category chips, owned decks first, then the ones for sale.
class DeckShopScreen extends ConsumerStatefulWidget {
  const DeckShopScreen({super.key});

  @override
  ConsumerState<DeckShopScreen> createState() => _DeckShopScreenState();
}

class _DeckShopScreenState extends ConsumerState<DeckShopScreen> {
  String _query = '';
  String? _main;

  static String _fold(String s) => s
      .toLowerCase()
      .replaceAll('ı', 'i')
      .replaceAll('İ', 'i')
      .replaceAll('ş', 's')
      .replaceAll('ğ', 'g')
      .replaceAll('ü', 'u')
      .replaceAll('ö', 'o')
      .replaceAll('ç', 'c');

  Widget _row(ShopDeck s) {
    final d = s.deck;
    return ListTile(
      leading: Container(
        width: 34,
        height: 44,
        decoration: BoxDecoration(
          color: d.owned ? const Color(0xFFE3F5EA) : LU.empty,
          borderRadius: BorderRadius.circular(8),
        ),
        child: d.owned ? const Icon(Icons.check, color: LU.right, size: 20) : null,
      ),
      title: Text(d.name, style: const TextStyle(fontWeight: FontWeight.w600)),
      subtitle: Text('${s.main} › ${s.play} · ${d.cards} kart', maxLines: 1, overflow: TextOverflow.ellipsis),
      trailing: d.owned ? null : _PriceChip(deck: d),
      onTap: () => showDeckPreview(context, s),
    );
  }

  @override
  Widget build(BuildContext context) {
    final decks = ref.watch(shopDecksProvider);
    final all = decks.value ?? const <ShopDeck>[];
    final mains = <String>{for (final s in all) s.main}.toList();
    final q = _fold(_query.trim());
    final shown = [
      for (final s in all)
        if ((_main == null || s.main == _main) &&
            (q.isEmpty || _fold('${s.deck.name} ${s.play} ${s.deck.topic}').contains(q)))
          s,
    ];
    final owned = [for (final s in shown) if (s.deck.owned) s];
    final forSale = [for (final s in shown) if (!s.deck.owned) s];

    Widget chip(String label, String? value) {
      final selected = _main == value;
      return Padding(
        padding: const EdgeInsets.only(right: 8),
        child: ChoiceChip(
          label: Text(label),
          selected: selected,
          showCheckmark: false,
          selectedColor: LU.ink,
          labelStyle: TextStyle(fontWeight: FontWeight.w600, color: selected ? Colors.white : LU.ink),
          onSelected: (_) => setState(() => _main = value),
        ),
      );
    }

    return LuPage.list(
      title: 'Tüm desteler',
      onRefresh: () => ref.refresh(catalogProvider.future),
      children: [
        TextField(
          decoration: const InputDecoration(
            hintText: 'Deste ara',
            prefixIcon: Icon(Icons.search),
          ),
          onChanged: (v) => setState(() => _query = v),
        ),
        const SizedBox(height: 12),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(children: [chip('Tümü', null), for (final m in mains) chip(m, m)]),
        ),
        if (decks.hasError)
          Padding(padding: const EdgeInsets.only(top: 24), child: Text('Desteler yüklenemedi: ${decks.error}'))
        else if (decks.value == null)
          const Padding(padding: EdgeInsets.only(top: 24), child: LinearProgressIndicator())
        else if (shown.isEmpty)
          const Padding(padding: EdgeInsets.only(top: 24), child: Text('Bu aramaya uyan deste yok.'))
        else ...[
          if (owned.isNotEmpty) ...[
            SectionTitle('Sende · ${owned.length}'),
            PanelGroup(children: [for (final s in owned) _row(s)]),
          ],
          if (forSale.isNotEmpty) ...[
            SectionTitle('Satın alınabilir · ${forSale.length}'),
            PanelGroup(children: [for (final s in forSale) _row(s)]),
          ],
        ],
      ],
    );
  }
}
