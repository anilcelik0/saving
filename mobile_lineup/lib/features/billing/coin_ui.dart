import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
import 'coins_data.dart';

/// A spend was refused for lack of jeton: say so and offer the store.
void showNotEnoughCoins(BuildContext context) {
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
    content: const Text('Yeterli jetonun yok.'),
    persist: false, // with an action Flutter keeps it until tapped: it would cover the next screens' buttons
    action: SnackBarAction(label: 'Mağaza', onPressed: () => context.push('/home/store')),
  ));
}

/// The two jokers of a run side by side: show the place / the answer, swap the card. Each shows its price and how
/// many are left in the run; hidden when the server has no price.
class JokerBar extends StatelessWidget {
  const JokerBar({
    super.key,
    required this.hintLeft,
    required this.hintUsed,
    required this.swapsLeft,
    required this.canSwap,
    required this.busy,
    required this.onHint,
    required this.onSwap,
    this.hintLabel = 'Yerini göster',
  });

  final String hintLabel;
  final int hintLeft;

  /// The hint was already bought for this card.
  final bool hintUsed;
  final int swapsLeft;

  /// False also when no other card is left to swap with.
  final bool canSwap;
  final bool busy;
  final VoidCallback onHint;
  final VoidCallback onSwap;

  @override
  Widget build(BuildContext context) => Row(
        children: [
          Expanded(
            child: _JokerButton(
              spend: spendJoker,
              icon: Icons.lightbulb_outline,
              label: hintLabel,
              left: hintLeft,
              onPressed: busy || hintUsed || hintLeft == 0 ? null : onHint,
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: _JokerButton(
              spend: spendSwap,
              icon: Icons.swap_horiz,
              label: 'Kartı değiştir',
              left: swapsLeft,
              onPressed: busy || !canSwap ? null : onSwap,
            ),
          ),
        ],
      );
}

class _JokerButton extends ConsumerWidget {
  const _JokerButton(
      {required this.spend, required this.icon, required this.label, required this.left, required this.onPressed});

  final String spend;
  final IconData icon;
  final String label;
  final int left;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final price = ref.watch(coinsProvider).value?.price(spend);
    if (price == null) return const SizedBox.shrink();
    return OutlinedButton(
      style: OutlinedButton.styleFrom(
        foregroundColor: LU.accentText,
        side: BorderSide(color: onPressed == null ? LU.line : LU.accent, width: 1.5),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        padding: const EdgeInsets.symmetric(horizontal: 10),
        minimumSize: const Size(0, 44),
      ),
      onPressed: onPressed,
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(icon, size: 18),
          const SizedBox(width: 6),
          Flexible(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, height: 1.2)),
                Text('$price jeton · $left kaldı',
                    maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 11, height: 1.2)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
