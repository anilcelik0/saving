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

/// The two jokers of a run side by side, as plain emoji (no button): show the place / the answer, swap the card. A
/// badge shows how many are held; none held = a jeton (the use costs jeton). Dimmed when it can't be used now (run
/// limit, already used on this card, nothing to swap). Hidden when the server has no price and none is held.
class JokerBar extends StatelessWidget {
  const JokerBar({
    super.key,
    required this.hintLeft,
    required this.hintUsed,
    required this.swapsLeft,
    required this.canSwap,
    required this.stock,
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

  /// Jokers held.
  final JokerStock stock;
  final bool busy;
  final VoidCallback onHint;
  final VoidCallback onSwap;

  @override
  Widget build(BuildContext context) => Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          _JokerEmoji(
            spend: spendJoker,
            emoji: '💡',
            label: hintLabel,
            held: stock.hint,
            onPressed: busy || hintUsed || hintLeft == 0 ? null : onHint,
          ),
          const SizedBox(width: 36),
          _JokerEmoji(
            spend: spendSwap,
            emoji: '🔄',
            label: 'Kartı değiştir',
            held: stock.swap,
            onPressed: busy || swapsLeft == 0 || !canSwap ? null : onSwap,
          ),
        ],
      );
}

class _JokerEmoji extends ConsumerWidget {
  const _JokerEmoji(
      {required this.spend, required this.emoji, required this.label, required this.held, required this.onPressed});

  final String spend;
  final String emoji;
  final String label;
  final int held;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final price = ref.watch(coinsProvider).value?.price(spend);
    if (price == null && held == 0) return const SizedBox.shrink();
    final enabled = onPressed != null;
    return Semantics(
      button: true,
      enabled: enabled,
      label: held > 0 ? '$label, elinde $held' : '$label, $price jeton',
      excludeSemantics: true,
      child: Tooltip(
        message: label,
        child: InkResponse(
          onTap: onPressed,
          radius: 30,
          child: AnimatedOpacity(
            duration: const Duration(milliseconds: 200),
            opacity: enabled ? 0.85 : 0.3,
            child: SizedBox(
              width: 56,
              height: 52,
              child: Stack(
                clipBehavior: Clip.none,
                alignment: Alignment.center,
                children: [
                  Text(emoji, style: const TextStyle(fontSize: 32, height: 1)),
                  Positioned(
                    right: 0,
                    top: 0,
                    child: held > 0
                        ? Container(
                            constraints: const BoxConstraints(minWidth: 20),
                            height: 20,
                            padding: const EdgeInsets.symmetric(horizontal: 5),
                            alignment: Alignment.center,
                            decoration: BoxDecoration(color: LU.primary, borderRadius: BorderRadius.circular(10)),
                            child: Text('$held',
                                style: const TextStyle(
                                    color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700, height: 1)),
                          )
                        : const Icon(Icons.toll, size: 20, color: LU.accent),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
