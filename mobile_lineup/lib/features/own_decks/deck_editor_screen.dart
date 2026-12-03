import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_client.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import 'own_decks_data.dart';

/// A card being edited (id null = new).
class _Draft {
  _Draft({this.id, this.title = '', this.subtitle = '', this.value = ''});

  final String? id;
  String title;
  String subtitle;
  String value;

  Map<String, Object?> get json => {'id': id, 'title': title, 'subtitle': subtitle, 'value': value};
}

/// New deck ([id] null) or an existing own deck: name, the compared value and the cards. Saved as a whole; the server
/// reads the typed values (and says which card is unclear).
class DeckEditorScreen extends ConsumerStatefulWidget {
  const DeckEditorScreen({super.key, this.id});

  final String? id;

  @override
  ConsumerState<DeckEditorScreen> createState() => _DeckEditorScreenState();
}

class _DeckEditorScreenState extends ConsumerState<DeckEditorScreen> {
  final _name = TextEditingController();
  final _attribute = TextEditingController(text: 'Yıl');
  final _unit = TextEditingController();
  final _lower = TextEditingController(text: 'daha önce');
  final _higher = TextEditingController(text: 'daha sonra');
  String _type = 'date';
  final _cards = <_Draft>[];
  bool _loading = false;
  bool _saving = false;
  bool _dirty = false;
  String? _error;

  bool get _date => _type == 'date';

  @override
  void initState() {
    super.initState();
    if (widget.id != null) _load();
  }

  @override
  void dispose() {
    for (final c in [_name, _attribute, _unit, _lower, _higher]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final d = await ref.read(ownDecksApiProvider).get(widget.id!);
      if (!mounted) return;
      _name.text = d.deck.name;
      _attribute.text = d.deck.attributeName;
      _unit.text = d.unit;
      _lower.text = d.lowerLabel;
      _higher.text = d.higherLabel;
      _type = d.deck.valueType;
      _cards
        ..clear()
        ..addAll([for (final c in d.cards) _Draft(id: c.id, title: c.title, subtitle: c.subtitle, value: c.value)]);
    } on ApiException catch (e) {
      _error = e.message;
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  /// The usual labels of the other value type, unless the user typed own ones.
  void _setType(String type) {
    const words = {'date': ('Yıl', 'daha önce', 'daha sonra'), 'number': ('Sayı', 'daha az', 'daha çok')};
    final (oldName, oldLower, oldHigher) = words[_type]!;
    final (name, lower, higher) = words[type]!;
    setState(() {
      if (_attribute.text == oldName) _attribute.text = name;
      if (_lower.text == oldLower) _lower.text = lower;
      if (_higher.text == oldHigher) _higher.text = higher;
      if (type == 'date') _unit.clear();
      _type = type;
      _dirty = true;
    });
  }

  Future<void> _editCard([_Draft? card]) async {
    final result = await showDialog<_Draft>(
      context: context,
      builder: (context) => _CardDialog(card: card, date: _date),
    );
    if (result == null || !mounted) return;
    setState(() {
      _dirty = true;
      if (card == null) {
        _cards.add(result);
      } else {
        _cards[_cards.indexOf(card)] = result;
      }
    });
  }

  Future<void> _save() async {
    if (_name.text.trim().isEmpty || _attribute.text.trim().isEmpty) {
      setState(() => _error = 'Deste adını ve değer adını yaz.');
      return;
    }
    if (_lower.text.trim().isEmpty || _higher.text.trim().isEmpty) {
      setState(() => _error = 'Küçük ve büyük değer için birer söz yaz (ör. daha az / daha çok).');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(ownDecksApiProvider).save(widget.id, {
        'name': _name.text.trim(),
        'attribute_name': _attribute.text.trim(),
        'value_type': _type,
        'unit': _date ? '' : _unit.text.trim(),
        'lower_label': _lower.text.trim(),
        'higher_label': _higher.text.trim(),
        'cards': [for (final c in _cards) c.json],
      });
      ref.invalidate(ownDecksProvider);
      _dirty = false;
      if (mounted) context.pop();
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _leave() async {
    final leave = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Kaydedilmedi'),
        content: const Text('Değişiklikler kaydedilmeden çıkılsın mı?'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Vazgeç')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Çık')),
        ],
      ),
    );
    if (leave == true && mounted) {
      context.pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    void touched(String _) {
      if (!_dirty) setState(() => _dirty = true);
    }

    Widget field(TextEditingController c, String label, int max) => TextField(
      controller: c,
      onChanged: touched,
      decoration: InputDecoration(labelText: label),
      maxLength: max,
      buildCounter: (_, {required currentLength, required isFocused, maxLength}) => null,
    );

    return PopScope(
      canPop: !_dirty,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _leave();
      },
      child: LuPage(
        title: widget.id == null ? 'Yeni deste' : 'Desteyi düzenle',
        trailing: TextButton(
          onPressed: _saving || _loading ? null : _save,
          child: Text(_saving ? 'Kaydediliyor' : 'Kaydet'),
        ),
        body: _loading
            ? const Center(child: CircularProgressIndicator())
            : Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // above the list: seen wherever the list is scrolled to
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.fromLTRB(20, 4, 20, 8),
                      child: Text(_error!, style: const TextStyle(color: LU.wrong)),
                    ),
                  Expanded(
                    child: ListView(
                      padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
                      children: [
                        field(_name, 'Deste adı', 60),
                        const SizedBox(height: 12),
                        SegmentedButton<String>(
                          segments: const [
                            ButtonSegment(value: 'date', label: Text('Tarih')),
                            ButtonSegment(value: 'number', label: Text('Sayı')),
                          ],
                          selected: {_type},
                          onSelectionChanged: (s) => _setType(s.first),
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(child: field(_attribute, 'Değer adı (ör. Yıl)', 60)),
                            if (!_date) ...[
                              const SizedBox(width: 10),
                              Expanded(child: field(_unit, 'Birim (isteğe bağlı)', 20)),
                            ],
                          ],
                        ),
                        const SizedBox(height: 14),
                        Row(
                          children: [
                            Expanded(child: field(_lower, 'Küçük olan', 40)),
                            const SizedBox(width: 10),
                            Expanded(child: field(_higher, 'Büyük olan', 40)),
                          ],
                        ),
                        SectionTitle('Kartlar (${_cards.length})'),
                        if (_cards.isNotEmpty)
                          PanelGroup(
                            children: [
                              for (final c in _cards)
                                ListTile(
                                  dense: true,
                                  title: Text(c.title, style: const TextStyle(fontWeight: FontWeight.w600)),
                                  subtitle: Text(c.subtitle.isEmpty ? c.value : '${c.value} · ${c.subtitle}'),
                                  trailing: IconButton(
                                    icon: const Icon(Icons.delete_outline),
                                    tooltip: 'Kartı sil',
                                    onPressed: () => setState(() {
                                      _cards.remove(c);
                                      _dirty = true;
                                    }),
                                  ),
                                  onTap: () => _editCard(c),
                                ),
                            ],
                          ),
                        const SizedBox(height: 10),
                        OutlinedButton.icon(
                          onPressed: () => _editCard(),
                          icon: const Icon(Icons.add),
                          label: const Text('Kart ekle'),
                        ),
                        const SizedBox(height: 8),
                        const Text(
                          'Oynamak için en az 4 kart gerekir. 9 karttan uzun desteler Zaman Çizgisi’nde bölüm bölüm oynanır.',
                          style: TextStyle(fontSize: 13, color: LU.muted),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
      ),
    );
  }
}

class _CardDialog extends StatefulWidget {
  const _CardDialog({required this.card, required this.date});

  final _Draft? card;
  final bool date;

  @override
  State<_CardDialog> createState() => _CardDialogState();
}

class _CardDialogState extends State<_CardDialog> {
  late final _title = TextEditingController(text: widget.card?.title);
  late final _subtitle = TextEditingController(text: widget.card?.subtitle);
  late final _value = TextEditingController(text: widget.card?.value);
  String? _error;

  @override
  void dispose() {
    _title.dispose();
    _subtitle.dispose();
    _value.dispose();
    super.dispose();
  }

  void _ok() {
    if (_title.text.trim().isEmpty || _value.text.trim().isEmpty) {
      setState(() => _error = 'Başlık ve değer gerekli.');
      return;
    }
    Navigator.pop(
      context,
      _Draft(
        id: widget.card?.id,
        title: _title.text.trim(),
        subtitle: _subtitle.text.trim(),
        value: _value.text.trim(),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: Text(widget.card == null ? 'Kart ekle' : 'Kartı düzenle'),
    content: SingleChildScrollView(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextField(
            controller: _title,
            autofocus: true,
            maxLength: 100,
            textInputAction: TextInputAction.next,
            decoration: InputDecoration(labelText: 'Başlık', errorText: _error),
          ),
          TextField(
            controller: _value,
            maxLength: 40,
            textInputAction: TextInputAction.next,
            decoration: InputDecoration(
              labelText: widget.date ? 'Tarih' : 'Sayı',
              hintText: widget.date ? '1453 ya da 29.05.1453' : '12,5',
            ),
          ),
          TextField(
            controller: _subtitle,
            maxLength: 100,
            onSubmitted: (_) => _ok(),
            decoration: const InputDecoration(labelText: 'Alt başlık (isteğe bağlı)'),
          ),
        ],
      ),
    ),
    actions: [
      TextButton(onPressed: () => Navigator.pop(context), child: const Text('Vazgeç')),
      FilledButton(onPressed: _ok, child: const Text('Tamam')),
    ],
  );
}
