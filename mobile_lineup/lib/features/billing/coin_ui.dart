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

/// "Joker · 1" pill: buys the right place / answer for the current card. Hidden when the server has no price.
class JokerButton extends ConsumerWidget {
  const JokerButton({super.key, required this.onPressed, this.used = false});

  final VoidCallback? onPressed;

  /// The joker was already bought for this card.
  final bool used;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final price = ref.watch(coinsProvider).value?.price(spendJoker);
    if (price == null) return const SizedBox.shrink();
    return OutlinedButton.icon(
      style: OutlinedButton.styleFrom(
        foregroundColor: LU.accentText,
        side: const BorderSide(color: LU.accent, width: 1.5),
        shape: const StadiumBorder(),
        padding: const EdgeInsets.symmetric(horizontal: 12),
        minimumSize: const Size(0, 36),
        visualDensity: VisualDensity.compact,
      ),
      onPressed: used ? null : onPressed,
      icon: const Icon(Icons.lightbulb_outline, size: 18),
      label: Text(used ? 'Joker' : 'Joker · $price'),
    );
  }
}
