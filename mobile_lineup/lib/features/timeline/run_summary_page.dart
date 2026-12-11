import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
import 'card_preview.dart';
import 'timeline_models.dart';

/// Every card of a finished run on a timeline (highest value on top, by `sort`), as a page of its own: Streak runs and
/// own decks (whose Timeline line is cleared section by section).
Future<void> showRunSummary(
  BuildContext context, {
  required String title,
  required RunAttribute attribute,
  required List<GameCard> cards,
  required Set<String> missed,
  required String result,
}) =>
    Navigator.of(context).push(MaterialPageRoute<void>(
      fullscreenDialog: true,
      builder: (_) =>
          RunSummaryPage(title: title, attribute: attribute, cards: cards, missed: missed, result: result),
    ));

class RunSummaryPage extends StatelessWidget {
  const RunSummaryPage({
    super.key,
    required this.title,
    required this.attribute,
    required this.cards,
    required this.missed,
    required this.result,
  });

  final String title;
  final RunAttribute attribute;

  /// In the order they came.
  final List<GameCard> cards;

  /// Card ids answered wrong.
  final Set<String> missed;

  /// "seri 7", "8 / 8 kart".
  final String result;

  @override
  Widget build(BuildContext context) {
    final a = attribute;
    final order = {for (final (i, c) in cards.indexed) c.id: i + 1};
    final sorted = <String, GameCard>{for (final c in cards) c.id: c}.values.toList()
      ..sort((x, y) => (y.sort ?? 0).compareTo(x.sort ?? 0));
    Widget label(String text, Color color) => Align(
          alignment: Alignment.centerLeft,
          child: Text(text, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: color)),
        );
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Padding(
                padding: const EdgeInsets.only(top: 12, bottom: 4),
                child: Row(
                  children: [
                    Expanded(child: Text(title, style: display(22))),
                    CircleIconButton(icon: Icons.close, tooltip: 'Kapat', onPressed: () => Navigator.of(context).pop()),
                  ],
                ),
              ),
              Text('${a.name} · ${sorted.length} kart · $result', style: const TextStyle(color: LU.muted)),
              const SizedBox(height: 8),
              label('↑ ${a.higherLabel}', LU.onPrimarySoft),
              Expanded(
                child: ListView(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  children: [
                    for (final card in sorted)
                      _SummaryRow(card: card, order: order[card.id] ?? 0, missed: missed.contains(card.id)),
                  ],
                ),
              ),
              label('↓ ${a.lowerLabel}', LU.onAccentSoft),
              Padding(
                padding: const EdgeInsets.only(top: 8, bottom: 16),
                child: FilledButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Tamam')),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// One card: value, title and when it came (#n); a card answered wrong is red.
class _SummaryRow extends StatelessWidget {
  const _SummaryRow({required this.card, required this.order, required this.missed});

  final GameCard card;
  final int order;
  final bool missed;

  @override
  Widget build(BuildContext context) => GestureDetector(
        onTap: () => showCardPreview(context, card),
        child: Container(
          margin: const EdgeInsets.only(bottom: 8),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: missed ? const Color(0xFFFDE4E4) : LU.surface,
            borderRadius: BorderRadius.circular(16),
            boxShadow: LU.shadow,
          ),
          child: Row(
            children: [
              SizedBox(
                width: 96,
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  alignment: Alignment.centerLeft,
                  child: Text(card.value ?? '', style: display(18, color: missed ? LU.wrong : LU.primary)),
                ),
              ),
              Expanded(
                child: Text('${card.emoji.isEmpty ? '' : '${card.emoji} '}${card.title}',
                    maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
              ),
              const SizedBox(width: 8),
              Text(missed ? 'yanıldın' : '#$order', style: TextStyle(fontSize: 12, color: missed ? LU.wrong : LU.muted)),
            ],
          ),
        ),
      );
}
