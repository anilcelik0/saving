import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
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

/// Header icon of a run being played: asks, then starts the same scope again (the old run is abandoned; one
/// energy unless unlimited).
class RestartRunButton extends ConsumerWidget {
  const RestartRunButton({super.key, required this.onRestart});

  final VoidCallback onRestart;

  @override
  Widget build(BuildContext context, WidgetRef ref) => CircleIconButton(
        icon: Icons.refresh,
        tooltip: 'Yeniden başlat',
        onPressed: () async {
          final unlimited = ref.read(homeProvider).value?.energy.unlimited ?? false;
          final ok = await showDialog<bool>(
            context: context,
            builder: (context) => AlertDialog(
              title: const Text('Yeniden başlat'),
              content: Text('Bu tur biter ve aynı seçimle yeni bir tur başlar.${unlimited ? '' : ' (1 enerji)'}'),
              actions: [
                TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Vazgeç')),
                FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Yeniden başlat')),
              ],
            ),
          );
          if (ok == true) onRestart();
        },
      );
}
