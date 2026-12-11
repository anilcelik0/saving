import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../offline/offline_pack.dart';
import 'session_controller.dart';

/// Shown while the session loads, or with a retry button when it failed (e.g. server unreachable).
class StartScreen extends ConsumerWidget {
  const StartScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(sessionProvider);
    return Scaffold(
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text('Line Up', style: Theme.of(context).textTheme.headlineMedium),
              const SizedBox(height: 24),
              if (session.hasError) ...[
                Text('${session.error}', textAlign: TextAlign.center),
                const SizedBox(height: 16),
                FilledButton(
                  onPressed: () => ref.read(sessionProvider.notifier).retry(),
                  child: const Text('Tekrar dene'),
                ),
                if (ref.watch(offlinePackProvider).value case final pack? when !pack.isEmpty) ...[
                  const SizedBox(height: 8),
                  OutlinedButton.icon(
                    onPressed: () => context.push('/offline'),
                    icon: const Icon(Icons.cloud_off),
                    label: const Text('Çevrimdışı oyna'),
                  ),
                ],
              ] else
                const CircularProgressIndicator(),
            ],
          ),
        ),
      ),
    );
  }
}
