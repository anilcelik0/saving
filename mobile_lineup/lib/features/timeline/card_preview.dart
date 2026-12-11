import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
import 'timeline_models.dart';

/// The whole card (full title, subtitle and details) over the game; a tap anywhere closes it. [hand] = the card being
/// played (orange, value hidden).
Future<void> showCardPreview(BuildContext context, GameCard card, {bool hand = false}) => showGeneralDialog<void>(
  context: context,
  barrierDismissible: true,
  barrierLabel: 'Kapat',
  barrierColor: Colors.black54,
  transitionDuration: const Duration(milliseconds: 180),
  pageBuilder: (context, _, _) => GestureDetector(
    behavior: HitTestBehavior.opaque,
    onTap: () => Navigator.of(context).pop(),
    child: SafeArea(
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(28),
          child: _Preview(card: card, hand: hand),
        ),
      ),
    ),
  ),
  transitionBuilder: (context, animation, _, child) => FadeTransition(
    opacity: animation,
    child: ScaleTransition(
      scale: Tween(begin: 0.94, end: 1.0).animate(CurvedAnimation(parent: animation, curve: Curves.easeOutCubic)),
      child: child,
    ),
  ),
);

class _Preview extends StatelessWidget {
  const _Preview({required this.card, required this.hand});

  final GameCard card;
  final bool hand;

  @override
  Widget build(BuildContext context) {
    final fg = hand ? LU.onHand : LU.ink;
    final soft = hand ? LU.onHand.withValues(alpha: 0.75) : LU.muted;
    final value = hand ? null : card.value;
    final kind = [if (card.emoji.isNotEmpty) card.emoji, if (card.type.isNotEmpty) card.type].join(' ');
    return Material(
      color: hand ? LU.hand : LU.surface,
      borderRadius: BorderRadius.circular(24),
      elevation: 8,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 420),
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(22, 20, 22, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (kind.isNotEmpty)
                Text(
                  kind,
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 13, color: soft),
                ),
              const SizedBox(height: 6),
              Text(
                card.title,
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 24, fontWeight: FontWeight.w700, color: fg, height: 1.2),
              ),
              const SizedBox(height: 10),
              FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(value ?? '?', style: display(40, color: hand ? LU.onHand : LU.primary)),
              ),
              if (card.subtitle.isNotEmpty) ...[
                const SizedBox(height: 10),
                Text(
                  card.subtitle,
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 16, color: fg, height: 1.35),
                ),
              ],
              for (final d in card.details) ...[
                const SizedBox(height: 6),
                Text(
                  d,
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 14, color: soft, height: 1.35),
                ),
              ],
              const SizedBox(height: 16),
              Text('Kapatmak için dokun', style: TextStyle(fontSize: 12, color: soft)),
            ],
          ),
        ),
      ),
    );
  }
}
