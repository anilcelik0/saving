import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import '../../core/providers.dart';
import '../home/home_data.dart';
import '../profile/profile_data.dart';
import '../session/link_gate.dart';
import '../session/session_controller.dart';
import 'coins_data.dart';
import 'reward_ads.dart';
import 'store_service.dart';

/// What jeton buys (keys from the server's price list; the server's prices are shown).
const _spendLabels = {
  spendJoker: ('Yer gösterme jokeri', 'Kartın doğru yerini gösterir (turda en çok 3)'),
  spendSwap: ('Kart değiştirme jokeri', 'Kartı başkasıyla değiştirir (turda en çok 3)'),
  spendContinue: ('Devam', 'Yanılınca turu bitirme, devam et (turda en çok 3)'),
  spendEnergyRefill: ('Enerji doldur', 'Enerjin anında dolar'),
  spendArchive: ('Arşiv bulmacası', 'Geçmiş bir günün bulmacasını aç'),
  spendDeck: ('Deste', '12 kartlık bir desteyi kalıcı al (fiyat desteye göre değişebilir)'),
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
    Widget benefit(IconData icon, String title, String text) => ListTile(
          contentPadding: EdgeInsets.zero,
          dense: true,
          leading: Icon(icon, color: LU.accent),
          title: Text(title),
          subtitle: Text(text),
        );

    return LuPage.list(
      title: 'Mağaza',
      onRefresh: () async {
        ref.read(coinServiceProvider).refresh();
        await ref.read(coinsProvider.future);
      },
      children: [
            Container(
              padding: const EdgeInsets.fromLTRB(20, 18, 12, 18),
              decoration: BoxDecoration(color: LU.primary, borderRadius: BorderRadius.circular(24)),
              child: Row(
                children: [
                  const Icon(Icons.toll, size: 36, color: Colors.white),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(switch (coins) {
                          AsyncValue(:final value?) => '${value.balance} jeton',
                          AsyncValue(hasError: true) => 'Bakiye yüklenemedi',
                          _ => '...',
                        }, style: display(28, color: Colors.white)),
                        const Text('Joker, devam, enerji, arşiv ve destelerde kullanılır',
                            style: TextStyle(fontSize: 13, color: Colors.white70)),
                      ],
                    ),
                  ),
                  TextButton(
                    style: TextButton.styleFrom(foregroundColor: Colors.white),
                    onPressed: () => _showHistory(context),
                    child: const Text('Geçmiş'),
                  ),
                ],
              ),
            ),
            section('Jeton kazan'),
            if (!plus) PanelGroup(children: [
            ListTile(
              leading: const Icon(Icons.ondemand_video),
              title: Text('Reklam izle${adAmount == null ? '' : ', +$adAmount jeton'}'),
              subtitle: Text(adsLeft == null ? 'Ödüllü reklam' : 'Bugün $adsLeft reklam hakkın var'),
              trailing: FilledButton.tonal(
                onPressed: _busy || !ads.available || adsLeft == 0 ? null : _watchAd,
                child: const Text('İzle'),
              ),
            ),
            ]),
            if (info?.earnings['lineup.daily_solved'] case final n?)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text(
                    plus
                        ? 'Günlük bulmacayı çöz: +${n + (info?.earnings['lineup.plus_daily_solved'] ?? 0)} jeton · '
                            'her gün hediye: +${info?.earnings['lineup.plus_daily'] ?? 0} jeton'
                        : 'Günlük bulmacayı çöz: +$n jeton',
                    style: theme.textTheme.bodySmall),
              ),
            section('Jeton paketleri'),
            if (info != null && info.packs.isEmpty)
              const Text('Şu an satışta paket yok.')
            else if (info != null)
              PanelGroup(children: [
              for (final pack in info.packs)
                ListTile(
                  leading: const Icon(Icons.toll, color: LU.accent),
                  title: Text('${pack.coins} jeton'),
                  trailing: FilledButton(
                    onPressed: _busy || storePrices?.of(pack.productId) == null
                        ? null
                        : () => _buyPack(pack, info.balance),
                    child: Text(storePrices?.of(pack.productId) ?? '—'),
                  ),
                ),
              ]),
            if (storePrices == null && !prices.isLoading)
              Text(
                prices.hasError ? 'Mağaza fiyatları yüklenemedi: ${prices.error}' : 'Satın alma bu sürümde kapalı.',
                style: theme.textTheme.bodySmall,
              ),
            section('Line Up Plus'),
            Panel(
              padding: const EdgeInsets.all(16),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(plus ? 'Plus açık ✓' : 'Aylık abonelik',
                        style: display(18, color: plus ? LU.right : LU.ink)),
                    benefit(Icons.bolt, 'Sınırsız enerji', 'Zaman Çizgisi ve Seri turları enerji harcamaz.'),
                    benefit(Icons.block, 'Reklamsız', 'Hiçbir yerde reklam çıkmaz.'),
                    benefit(Icons.redeem, 'Daha çok jeton',
                        'Her gün +${info?.earnings['lineup.plus_daily'] ?? 5} jeton hediye, günlük bulmaca jetonu 2 kat.'),
                    benefit(Icons.style, 'Kendi destelerin', 'Sınırsız deste yap, Plus arkadaşlarınla paylaş.'),
                    benefit(Icons.history, 'Bulmaca arşivi', 'Geçmiş günlerin bulmacalarını çöz.'),
                    if (!plus) ...[
                      const SizedBox(height: 8),
                      FilledButton(
                        onPressed: _busy || storePrices?.plus == null ? null : _buyPlus,
                        child: Text(storePrices?.plus == null ? 'Plus' : 'Plus · ${storePrices!.plus} / ay'),
                      ),
                    ],
                    const SizedBox(height: 4),
                    if (plus && home?.plus.expiresAt != null)
                      Text('Dönem sonu: ${home!.plus.expiresAt!.day}.${home.plus.expiresAt!.month}.'
                          '${home.plus.expiresAt!.year}',
                          style: theme.textTheme.bodySmall, textAlign: TextAlign.center),
                    Text(
                      'İptal edilmezse her ay yenilenir. Google Play › Abonelikler bölümünden istediğin an iptal '
                      'edebilirsin; dönem sonuna kadar Plus açık kalır. Desteler jetonla alınır, Plus ile açılmaz.',
                      style: theme.textTheme.bodySmall,
                      textAlign: TextAlign.center,
                    ),
                    if (!plus && storePrices != null)
                      TextButton(
                          onPressed: _busy ? null : _restore, child: const Text('Satın almayı geri yükle')),
                  ],
                ),
            ),
            if (info != null && info.prices.isNotEmpty) ...[
              section('Jetonla neler yapılır'),
              PanelGroup(children: [
              for (final MapEntry(:key, :value) in info.prices.entries)
                if (_spendLabels[key] case (final title, final text))
                  ListTile(
                    dense: true,
                    title: Text(title),
                    subtitle: Text(text),
                    trailing: Text('$value jeton', style: theme.textTheme.titleSmall),
                  ),
              ]),
            ],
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
