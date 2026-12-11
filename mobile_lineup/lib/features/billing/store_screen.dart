import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:go_router/go_router.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import '../../core/providers.dart';
import '../catalog/catalog_data.dart';
import '../home/home_data.dart';
import '../profile/profile_data.dart';
import '../session/link_gate.dart';
import '../session/session_controller.dart';
import 'coins_data.dart';
import 'deck_shop.dart';
import 'reward_ads.dart';
import 'store_service.dart';

/// What jeton buys (keys from the server's price list), for the store's footer line.
const _spendLabels = {
  spendDeck: 'Deste',
  spendJoker: 'yer gösterme',
  spendSwap: 'kart değiştirme',
  spendContinue: 'devam',
  spendEnergyRefill: 'enerji doldur',
  spendArchive: 'arşiv bulmacası',
};

/// Store prices of this device; null = purchases are off in this build.
final _storePricesProvider = FutureProvider.autoDispose<StorePrices?>((ref) async {
  final store = ref.read(storeServiceProvider);
  final userId = ref.watch(currentUserIdProvider);
  if (!store.available || userId == null) return null;
  final coins = await ref.watch(coinsProvider.future);
  return store.prices(userId, coins.packs);
});

/// Jeton balance, ways to earn, packs and Plus. Purchases need a registered account ([ensureAccount]); the server
/// credits them from RevenueCat's webhook, so after a purchase the screen waits for the new balance.
class StoreScreen extends ConsumerStatefulWidget {
  const StoreScreen({super.key});

  @override
  ConsumerState<StoreScreen> createState() => _StoreScreenState();
}

class _StoreScreenState extends ConsumerState<StoreScreen> {
  bool _busy = false;

  void _say(String text) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _guard(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
    } on ApiException catch (e) {
      _say(e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  /// Polls the server until the webhook has applied the purchase (true) or gives up (false).
  Future<bool> _waitForServer(bool Function(CoinsInfo coins, HomeInfo home) done) async {
    for (var i = 0; i < 8; i++) {
      await Future<void>.delayed(const Duration(seconds: 2));
      ref.read(coinServiceProvider).refresh();
      final coins = await ref.read(coinsProvider.future);
      final home = await ref.read(homeProvider.future);
      if (done(coins, home)) return true;
    }
    return false;
  }

  Future<void> _buyPack(CoinPack pack, int balance) => _guard(() async {
        if (!await ensureAccount(context, ref)) return;
        final userId = ref.read(currentUserIdProvider);
        if (userId == null || !await ref.read(storeServiceProvider).buyPack(userId, pack.productId)) return;
        final done = await _waitForServer((coins, _) => coins.balance >= balance + pack.coins);
        _say(done
            ? '+${pack.coins} jeton hesabına yazıldı.'
            : 'Ödeme alındı; jetonların birkaç dakika içinde hesabına yazılır.');
      });

  Future<void> _buyPlus() => _guard(() async {
        if (!await ensureAccount(context, ref)) return;
        final userId = ref.read(currentUserIdProvider);
        if (userId == null || !await ref.read(storeServiceProvider).buyPlus(userId)) return;
        final done = await _waitForServer((_, home) => home.plus.active);
        ref.invalidate(profileProvider);
        _say(done ? 'Plus açıldı. İyi oyunlar!' : 'Ödeme alındı; Plus birkaç dakika içinde açılır.');
      });

  Future<void> _restore() => _guard(() async {
        final userId = ref.read(currentUserIdProvider);
        if (userId == null) return;
        if (!await ref.read(storeServiceProvider).restore(userId)) {
          _say('Bu Google hesabında etkin Plus aboneliği bulunamadı.');
          return;
        }
        final done = await _waitForServer((_, home) => home.plus.active);
        ref.invalidate(profileProvider);
        _say(done ? 'Plus aboneliğin geri yüklendi.' : 'Abonelik bulundu; Plus birkaç dakika içinde açılır.');
      });

  /// A joker pack: jeton -> held jokers (the server adds them; they never turn back into jeton).
  Future<void> _buyJokers(String kind, int size) => _guard(() async {
        await ref.read(coinServiceProvider).spend(jokerPackKey(kind, size));
        _say('$size joker eklendi.');
      });

  Future<void> _watchAd() => _guard(() async {
        final granted = await ref.read(rewardAdsProvider).watch(rewardCoin);
        ref.read(coinServiceProvider).refresh();
        if (!granted) _say('Reklam bitmeden kapatıldı; jeton verilmedi.');
      });

  /// Debug builds only: the DEBUG-only server endpoints give jeton / Plus without a store.
  Future<void> _dev(String path, Map<String, Object> data) => _guard(() async {
        await ref.read(apiClientProvider).post(path, data: data);
        ref.read(coinServiceProvider).refresh();
        ref.invalidate(profileProvider);
      });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final coins = ref.watch(coinsProvider);
    final home = ref.watch(homeProvider).value;
    final prices = ref.watch(_storePricesProvider);
    final storePrices = prices.value;
    final plus = home?.plus.active ?? false;
    final info = coins.value;
    final adAmount = info?.earnings[earnAd];
    final adsLeft = home?.adsLeftToday;
    final ads = ref.read(rewardAdsProvider);

    Widget section(String text) => SectionTitle(text);
    final decks = ref.watch(shopDecksProvider).value;
    final fresh = [...?decks]..sort((a, b) {
        if (a.deck.owned != b.deck.owned) return a.deck.owned ? 1 : -1;
        return b.deck.added.compareTo(a.deck.added);
      });

    Widget perk(String big, String text) => Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.08), borderRadius: BorderRadius.circular(16)),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(big, style: display(18, color: const Color(0xFFF59A52))),
              const SizedBox(height: 2),
              Text(text, style: const TextStyle(fontSize: 13, height: 1.3, color: Color(0xE6FFFFFF))),
            ],
          ),
        );

    return LuPage.list(
      title: 'Mağaza',
      trailing: _BalanceChip(
        balance: info?.balance,
        onTap: () => _showHistory(context),
      ),
      onRefresh: () async {
        ref.read(coinServiceProvider).refresh();
        ref.invalidate(catalogProvider);
        await ref.read(coinsProvider.future);
      },
      children: [
        // Line Up Plus first (design "C", 2026-12-10)
        Container(
          padding: const EdgeInsets.fromLTRB(20, 22, 20, 18),
          decoration: BoxDecoration(color: LU.ink, borderRadius: BorderRadius.circular(28)),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text.rich(
                      const TextSpan(children: [
                        TextSpan(text: 'Line Up '),
                        TextSpan(text: 'Plus', style: TextStyle(color: Color(0xFFF59A52))),
                      ]),
                      style: display(26, color: Colors.white),
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                    decoration: BoxDecoration(
                      border: Border.all(color: Colors.white38),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Text(plus ? 'Açık' : 'Aylık',
                        style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600)),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              // two rows of two; heights follow the text (large font settings)
              for (final (i, row) in [
                [
                  perk('∞ enerji', 'Turlar enerji harcamaz'),
                  perk('Reklamsız', 'Hiçbir yerde reklam yok'),
                ],
                [
                  perk('+${info?.earnings['lineup.plus_daily'] ?? 5} jeton', 'Her gün hediye, bulmaca 2 kat'),
                  perk('Kendi deste', 'Yap, Plus arkadaşınla paylaş'),
                ],
              ].indexed) ...[
                if (i > 0) const SizedBox(height: 10),
                IntrinsicHeight(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [Expanded(child: row[0]), const SizedBox(width: 10), Expanded(child: row[1])],
                  ),
                ),
              ],
              const SizedBox(height: 14),
              if (!plus)
                FilledButton(
                  style: FilledButton.styleFrom(
                    backgroundColor: LU.accent,
                    disabledBackgroundColor: Colors.white24,
                    disabledForegroundColor: Colors.white70,
                    minimumSize: const Size.fromHeight(50),
                  ),
                  onPressed: _busy || storePrices?.plus == null ? null : _buyPlus,
                  child: Text(storePrices?.plus == null ? "Plus'a geç" : "Plus'a geç · ${storePrices!.plus} / ay"),
                )
              else if (home?.plus.test ?? false)
                const Text('Kapalı test süresince Plus herkese açık ve jetonun bitmez. Teşekkürler!',
                    textAlign: TextAlign.center, style: TextStyle(color: Colors.white, fontSize: 14))
              else if (home?.plus.expiresAt case final end?)
                Text('Dönem sonu: ${end.day}.${end.month}.${end.year}',
                    textAlign: TextAlign.center, style: const TextStyle(color: Colors.white, fontSize: 14)),
              const SizedBox(height: 8),
              if (!(home?.plus.test ?? false))
              const Text(
                "İptal edilmezse her ay yenilenir; Google Play › Abonelikler'den istediğin an iptal edebilirsin. "
                'Desteler jetonla alınır, Plus ile açılmaz.',
                textAlign: TextAlign.center,
                style: TextStyle(color: Colors.white70, fontSize: 12),
              ),
              if (!plus && storePrices != null)
                TextButton(
                  style: TextButton.styleFrom(foregroundColor: Colors.white),
                  onPressed: _busy ? null : _restore,
                  child: const Text('Satın almayı geri yükle'),
                ),
            ],
          ),
        ),
        Padding(
          padding: const EdgeInsets.only(top: 14, bottom: 4),
          child: Row(
            children: [
              Expanded(child: Text('Yeni desteler', style: display(17))),
              TextButton(onPressed: () => context.push('/home/store/decks'), child: const Text('Tüm desteler')),
            ],
          ),
        ),
        if (decks == null)
          const LinearProgressIndicator()
        else
          GridView.count(
            crossAxisCount: 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 12,
            crossAxisSpacing: 12,
            mainAxisExtent: 200,
            children: [for (final d in fresh.take(4)) DeckCard(deck: d)],
          ),
        section('Jokerler'),
        PanelGroup(children: [
          for (final (kind, emoji, name) in const [
            ('joker', '💡', 'Yerini / cevabı göster'),
            ('swap', '🔄', 'Kartı değiştir'),
          ])
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      Text(emoji, style: const TextStyle(fontSize: 26)),
                      const SizedBox(width: 12),
                      Expanded(child: Text(name, style: const TextStyle(fontWeight: FontWeight.w700))),
                      Text('elinde ${home?.jokers.of(kind) ?? 0}', style: const TextStyle(color: LU.muted)),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      for (final (i, size) in jokerPackSizes.indexed) ...[
                        if (i > 0) const SizedBox(width: 8),
                        Expanded(
                          child: OutlinedButton(
                            onPressed: _busy || info?.price(jokerPackKey(kind, size)) == null
                                ? null
                                : () => _buyJokers(kind, size),
                            style: OutlinedButton.styleFrom(padding: const EdgeInsets.symmetric(vertical: 8)),
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Text('× $size', style: const TextStyle(fontWeight: FontWeight.w700)),
                                Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    const Icon(Icons.toll, size: 14, color: LU.accent),
                                    const SizedBox(width: 3),
                                    Text('${info?.price(jokerPackKey(kind, size)) ?? '—'}'),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        ),
                      ],
                    ],
                  ),
                ],
              ),
            ),
        ]),
        Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Text('Önce elindeki joker kullanılır, bitince jetonla alınır. Jokerler jetona geri çevrilmez.',
              textAlign: TextAlign.center, style: theme.textTheme.bodySmall),
        ),
        section('Jeton al'),
        PanelGroup(children: [
          if (info != null)
            for (final pack in info.packs)
              ListTile(
                leading: const Icon(Icons.toll, color: LU.accent, size: 28),
                title: Text('${pack.coins} jeton', style: const TextStyle(fontWeight: FontWeight.w700)),
                trailing: FilledButton(
                  onPressed: _busy || storePrices?.of(pack.productId) == null ? null : () => _buyPack(pack, info.balance),
                  child: Text(storePrices?.of(pack.productId) ?? '—'),
                ),
              ),
          if (!plus)
            ListTile(
              leading: const Icon(Icons.ondemand_video, color: LU.onPrimarySoft, size: 28),
              title: Text('+${adAmount ?? 1} jeton', style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text(adsLeft == null ? 'Reklam izle' : 'Reklam izle · bugün $adsLeft hakkın var'),
              trailing: FilledButton.tonal(
                onPressed: _busy || !ads.available || adsLeft == 0 ? null : _watchAd,
                child: const Text('İzle'),
              ),
            ),
          if (info?.earnings['lineup.daily_solved'] case final n?)
            ListTile(
              leading: const Icon(Icons.calendar_today, color: LU.accentText, size: 26),
              title: Text('+${plus ? n + (info?.earnings['lineup.plus_daily_solved'] ?? 0) : n} jeton',
                  style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: const Text('Günlük bulmacayı çöz'),
            ),
        ]),
        if (info != null && info.packs.isEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text('Şu an satışta jeton paketi yok.', style: theme.textTheme.bodySmall),
          )
        else if (storePrices == null && !prices.isLoading)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text(
              prices.hasError ? 'Mağaza fiyatları yüklenemedi: ${prices.error}' : 'Satın alma bu sürümde kapalı.',
              style: theme.textTheme.bodySmall,
            ),
          ),
        if (info != null && info.prices.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 14),
            child: Text(
              '${[
                for (final MapEntry(:key, value: label) in _spendLabels.entries)
                  if (info.prices[key] case final price?) '$label $price',
              ].join(' · ')} jeton',
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall,
            ),
          ),
        if (!kReleaseMode) ...[
          const Divider(height: 32),
          Text('Geliştirme (yalnızca debug)', style: theme.textTheme.titleSmall),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            children: [
              OutlinedButton(
                onPressed: _busy ? null : () => _dev('billing/dev/coins/', {'amount': 10}),
                child: const Text('+10 jeton'),
              ),
              OutlinedButton(
                onPressed: _busy ? null : () => _dev('billing/dev/entitlements/', {'key': 'plus', 'days': plus ? 0 : 30}),
                child: Text(plus ? "Plus'ı kapat" : "Plus'ı aç (30 gün)"),
              ),
            ],
          ),
        ],
      ],
    );
  }

  void _showHistory(BuildContext context) => showModalBottomSheet<void>(
        context: context,
        showDragHandle: true,
        builder: (context) => Consumer(
          builder: (context, ref, _) => switch (ref.watch(coinHistoryProvider)) {
            AsyncValue(:final value?) when value.isEmpty =>
              const Padding(padding: EdgeInsets.all(24), child: Text('Henüz jeton hareketi yok.')),
            AsyncValue(:final value?) => ListView(
                shrinkWrap: true,
                children: [
                  for (final e in value)
                    ListTile(
                      dense: true,
                      title: Text(e.label),
                      subtitle: Text('${e.at.day}.${e.at.month}.${e.at.year} · bakiye ${e.balanceAfter}'),
                      trailing: Text(
                        e.amount > 0 ? '+${e.amount}' : '${e.amount}',
                        style: TextStyle(
                          fontWeight: FontWeight.w700,
                          color: e.amount > 0 ? Colors.green.shade700 : Theme.of(context).colorScheme.error,
                        ),
                      ),
                    ),
                ],
              ),
            AsyncValue(:final error?) => Padding(padding: const EdgeInsets.all(24), child: Text('$error')),
            _ => const Padding(padding: EdgeInsets.all(24), child: LinearProgressIndicator()),
          },
        ),
      );
}

/// Jeton balance in the store's header; opens the history.
class _BalanceChip extends StatelessWidget {
  const _BalanceChip({required this.balance, required this.onTap});

  final int? balance;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Tooltip(
        message: 'Jeton geçmişi',
        child: Material(
          color: LU.surface,
          shape: const StadiumBorder(),
          child: InkWell(
            customBorder: const StadiumBorder(),
            onTap: onTap,
            child: Container(
              height: 44,
              padding: const EdgeInsets.symmetric(horizontal: 14),
              decoration: const ShapeDecoration(shape: StadiumBorder(), shadows: LU.shadow),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.toll, size: 20, color: LU.accent),
                  const SizedBox(width: 6),
                  Text(balance == null ? '…' : '$balance', style: display(16, color: LU.ink)),
                ],
              ),
            ),
          ),
        ),
      );
}
