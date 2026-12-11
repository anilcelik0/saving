import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/providers.dart';
import '../../core/api_client.dart';
import '../home/home_data.dart';
import '../offline/offline_games.dart';
import '../offline/offline_sync.dart';
import '../session/session_controller.dart';

/// Coin uses of the server (`billing.registry`, lineup_games/rewards.py). Prices / amounts come from the server.
const spendJoker = 'lineup.joker';
const spendSwap = 'lineup.swap';
const spendContinue = 'lineup.continue';
const spendArchive = 'lineup.archive';
const spendEnergyRefill = 'lineup.energy_refill';
const spendDeck = 'lineup.deck';
const earnAd = 'lineup.ad';

/// Joker kinds (server JokerStock fields) -> their spend keys; packs of 1 / 5 / 10 are `<key>_x<size>`.
const jokerSpends = {'joker': spendJoker, 'swap': spendSwap};
const jokerPackSizes = [1, 5, 10];
String jokerPackKey(String kind, int size) => '${jokerSpends[kind]}_x$size';

/// Jokers the user holds, bought in packs with jeton; a use takes one before any jeton. Never turned back into jeton.
class JokerStock {
  const JokerStock({required this.hint, required this.swap});

  factory JokerStock.fromJson(Object? json) => switch (json) {
        {'joker': final int hint, 'swap': final int swap} => JokerStock(hint: hint, swap: swap),
        _ => none,
      };

  static const none = JokerStock(hint: 0, swap: 0);

  final int hint;
  final int swap;

  int of(String kind) => kind == 'swap' ? swap : hint;

  Map<String, int> toJson() => {'joker': hint, 'swap': swap};
}

/// A store product that buys jeton (`CoinProduct` in admin; the id matches Play Console / RevenueCat).
class CoinPack {
  const CoinPack({required this.productId, required this.coins});

  final String productId;
  final int coins;
}

/// `GET billing/coins/`: balance, prices of spends, amounts of earnings, packs on sale.
class CoinsInfo {
  const CoinsInfo({required this.balance, required this.prices, required this.earnings, required this.packs});

  factory CoinsInfo.fromJson(Map<String, dynamic> json) => CoinsInfo(
        balance: json['balance'] as int,
        prices: (json['prices'] as Map? ?? const {}).cast<String, int>(),
        earnings: (json['earnings'] as Map? ?? const {}).cast<String, int>(),
        packs: [
          for (final p in json['packs'] as List? ?? const [])
            CoinPack(productId: p['product_id'] as String, coins: p['coins'] as int),
        ],
      );

  final int balance;
  final Map<String, int> prices;
  final Map<String, int> earnings;
  final List<CoinPack> packs;

  /// Price of a spend (null = not offered by the server).
  int? price(String key) => prices[key];
}

/// One ledger row of `GET billing/coins/history/` (newest first).
class CoinHistoryEntry {
  const CoinHistoryEntry({required this.amount, required this.balanceAfter, required this.label, required this.at});

  factory CoinHistoryEntry.fromJson(Map<String, dynamic> json) => CoinHistoryEntry(
        amount: json['amount'] as int,
        balanceAfter: json['balance_after'] as int,
        label: json['label'] as String,
        at: DateTime.parse(json['created_at'] as String).toLocal(),
      );

  final int amount;
  final int balanceAfter;
  final String label;
  final DateTime at;
}

final coinsProvider = FutureProvider.autoDispose<CoinsInfo>((ref) async {
  ref.watch(currentUserIdProvider);
  final play = ref.read(offlinePlayProvider); // read before any await: the provider may be disposed meanwhile
  try {
    final data = await ref.watch(apiClientProvider).get('billing/coins/');
    final info = CoinsInfo.fromJson(data as Map<String, dynamic>);
    play.onlineBalance(info.balance);
    return info;
  } on ApiException catch (e) {
    // offline: the balance the device knows of and the prices of the offline jeton uses
    final games = e.statusCode == null ? await play.ready() : null;
    final pack = games?.pack;
    if (games == null || pack == null) rethrow;
    return CoinsInfo(
      balance: games.coins,
      prices: {
        for (final e in OfflineGames.spendNames.entries) e.key: ?pack.prices[e.value],
      },
      earnings: const {},
      packs: const [],
    );
  }
});

final coinHistoryProvider = FutureProvider.autoDispose<List<CoinHistoryEntry>>((ref) async {
  ref.watch(currentUserIdProvider);
  final data = await ref.watch(apiClientProvider).get('billing/coins/history/');
  return [for (final e in data as List) CoinHistoryEntry.fromJson(e as Map<String, dynamic>)];
});

final coinServiceProvider = Provider<CoinService>(CoinService.new);

class CoinService {
  CoinService(this._ref);

  final Ref _ref;

  /// Spends jeton on a registered use (the server checks and applies it atomically); [target] = run id / puzzle
  /// number / deck slug. Returns the use's result (e.g. the joker's hint). Errors: ApiException `not_enough_coins`,
  /// the use's own codes.
  Future<Map<String, dynamic>> spend(String key, {String target = ''}) async {
    if (OfflineGames.isOffline(target)) {
      final result = await _ref.read(offlinePlayProvider).spend(key, target);
      refresh();
      return result;
    }
    final data = await _ref.read(apiClientProvider).post('billing/coins/spend/', data: {'key': key, 'ref': target});
    refresh();
    return (data['result'] as Map?)?.cast<String, dynamic>() ?? const {};
  }

  /// Balance changed somewhere else (purchase, ad, daily puzzle).
  void refresh() {
    _ref.invalidate(coinsProvider);
    _ref.invalidate(coinHistoryProvider);
    _ref.invalidate(homeProvider);
  }
}
