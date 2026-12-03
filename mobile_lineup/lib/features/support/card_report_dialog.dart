import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../timeline/timeline_models.dart';

/// "Hata bildir" for a card: shared support API, related object `lineup.card` (the server stores a card snapshot).
Future<void> showCardReportDialog(BuildContext context, WidgetRef ref, GameCard card, {String screen = ''}) =>
    showReportDialog(
      context,
      title: 'Kartta hata bildir',
      about: '${card.emoji} ${card.title}${card.value != null ? ' · ${card.value}' : ''}',
      hint: 'Ne yanlış? (ör. yıl 1999 değil 2001)',
      relatedType: 'lineup.card',
      relatedId: card.id,
      data: {'screen': screen, 'card_value': card.value ?? ''},
    );

/// A report about [relatedType] / [relatedId] (a card, or someone's own deck: `lineup.custom_deck`).
Future<void> showReportDialog(
  BuildContext context, {
  required String title,
  required String about,
  required String hint,
  required String relatedType,
  required String relatedId,
  Map<String, String> data = const {},
}) async {
  final sent = await showDialog<bool>(
    context: context,
    builder: (context) => _ReportDialog(
        title: title, about: about, hint: hint, relatedType: relatedType, relatedId: relatedId, data: data),
  );
  if (sent == true && context.mounted) {
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Teşekkürler, bildirimin alındı.'), behavior: SnackBarBehavior.floating),
    );
  }
}

class _ReportDialog extends ConsumerStatefulWidget {
  const _ReportDialog({
    required this.title,
    required this.about,
    required this.hint,
    required this.relatedType,
    required this.relatedId,
    required this.data,
  });

  final String title;
  final String about;
  final String hint;
  final String relatedType;
  final String relatedId;
  final Map<String, String> data;

  @override
  ConsumerState<_ReportDialog> createState() => _ReportDialogState();
}

class _ReportDialogState extends ConsumerState<_ReportDialog> {
  final _message = TextEditingController();
  bool _sending = false;
  String? _error;

  @override
  void dispose() {
    _message.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      await ref.read(apiClientProvider).post('support/issues/', data: {
        'category': 'bug',
        'message': _message.text.trim(),
        'related_type': widget.relatedType,
        'related_id': widget.relatedId,
        'context': widget.data,
      });
      if (mounted) Navigator.pop(context, true);
    } on ApiException catch (e) {
      setState(() {
        _sending = false;
        _error = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(widget.title),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(widget.about),
          const SizedBox(height: 12),
          TextField(
            controller: _message,
            autofocus: true,
            maxLines: 3,
            decoration: InputDecoration(
              hintText: widget.hint,
              errorText: _error,
              border: const OutlineInputBorder(),
            ),
          ),
        ],
      ),
      actions: [
        TextButton(onPressed: _sending ? null : () => Navigator.pop(context, false), child: const Text('Vazgeç')),
        FilledButton(onPressed: _sending ? null : _send, child: const Text('Gönder')),
      ],
    );
  }
}
