import '../offline/offline_games.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import '../home/home_data.dart';
import 'coin_ui.dart';
import 'coins_data.dart';
import 'reward_ads.dart';

/// After a mistake: play on for jeton or a rewarded ad (no ads with Plus), up to [max] times per run, or end the run.
/// The server resumes the run; [onResumed] reloads it.
class ContinueOffer extends ConsumerStatefulWidget {
  const ContinueOffer({
    super.key,
    required this.runId,
    required this.left,
    required this.max,
    required this.onResumed,
    required this.onGiveUp,
  });

  final String runId;

  /// Continues left / allowed in this run.
  final int left;
  final int max;
  final Future<void> Function() onResumed;

  /// "Turu bitir": the player ends the run here (told to the server).
  final Future<void> Function() onGiveUp;

  @override
  ConsumerState<ContinueOffer> createState() => _ContinueOfferState();
}

class _ContinueOfferState extends ConsumerState<ContinueOffer> {
  bool _busy = false;

  Future<void> _guard(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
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

  Future<void> _resumed() async {
    ref.invalidate(homeProvider);
    await widget.onResumed();
  }

  Future<void> _jeton() => _guard(() async {
        await ref.read(coinServiceProvider).spend(spendContinue, target: widget.runId);
        await _resumed();
      });

  Future<void> _ad() => _guard(() async {
        if (await ref.read(rewardAdsProvider).watch(rewardContinue, ref: widget.runId)) {
          await _resumed();
        } else if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('Reklam bitmeden kapatıldı; devam hakkı verilmedi.')),
          );
        }
      });

  @override
  Widget build(BuildContext context) {
    final home = ref.watch(homeProvider).value;
    final plus = home?.plus.active ?? false;
    final noAds = plus || OfflineGames.isOffline(widget.runId); // no ads offline
    final adsLeft = home?.adsLeftToday;
    final ads = ref.read(rewardAdsProvider);
    final coins = ref.watch(coinsProvider).value;
    final price = coins?.price(spendContinue);
    final balance = coins?.balance;
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            ContinueCoins(left: widget.left, max: widget.max),
            const SizedBox(width: 8),
            Flexible(
              child: Text(
                '${widget.left} devam hakkın${balance == null ? '' : ' · $balance jetonun'} var',
                style: const TextStyle(fontSize: 13, color: LU.muted),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        if (price != null)
          FilledButton.icon(
            onPressed: _busy ? null : _jeton,
            icon: _busy
                ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.toll),
            label: Text('$price jetonla devam et'),
          ),
        const SizedBox(height: 6),
        // Ad and "end" share a row: the panel stays short, so the line above it keeps its room.
        Row(
          children: [
            if (!noAds) ...[
              Expanded(
                child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 8)),
                  onPressed: _busy || !ads.available || adsLeft == 0 ? null : _ad,
                  icon: const Icon(Icons.ondemand_video),
                  label: const FittedBox(fit: BoxFit.scaleDown, child: Text('Reklamla')),
                ),
              ),
              const SizedBox(width: 10),
            ],
            Expanded(
              child: TextButton(
                  onPressed: _busy ? null : () => _guard(widget.onGiveUp), child: const Text('Turu bitir')),
            ),
          ],
        ),
        if (!noAds && adsLeft == 0)
          Text('Bugünlük reklam hakkın bitti.',
              textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall),
      ],
    );
  }
}
