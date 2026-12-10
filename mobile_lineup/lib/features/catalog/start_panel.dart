import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../home/home_data.dart';
import 'catalog_data.dart';
import 'catalog_page.dart';

/// The start buttons of both modes: random play, or a chosen play category.
class StartButtons extends ConsumerWidget {
  const StartButtons({super.key, required this.mode, required this.busy, required this.onStart});

  /// timeline | streak
  final String mode;
  final bool busy;

  /// null = mixed.
  final void Function(RunScope? scope) onStart;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (busy) return const Center(child: CircularProgressIndicator());
    final unlimited = ref.watch(homeProvider).value?.energy.unlimited ?? false;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        FilledButton.icon(
          onPressed: () => onStart(null),
          icon: const Icon(Icons.shuffle),
          label: Text(unlimited ? 'Karışık oyna' : 'Karışık oyna · 1 enerji'),
        ),
        const SizedBox(height: 10),
        OutlinedButton.icon(
          onPressed: () async {
            final scope = await pickScope(context, mode: mode);
            if (scope != null) onStart(scope);
          },
          icon: const Icon(Icons.style_outlined),
          label: const Text('Kategori seçerek oyna'),
        ),
      ],
    );
  }
}
