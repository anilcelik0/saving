import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../offline/offline_games.dart';
import '../../core/game_ui.dart';
import '../../core/theme.dart';
import '../billing/coin_ui.dart';
import '../billing/continue_offer.dart';
import '../catalog/start_panel.dart';
import '../home/energy_widgets.dart';
import '../home/home_data.dart';
import '../social/challenge_buttons.dart';
import '../support/card_report_dialog.dart';
import '../timeline/card_preview.dart';
import '../timeline/run_summary_page.dart';
import '../timeline/timeline_models.dart';
import 'streak_controller.dart';
import 'streak_models.dart';

const _higher = 'higher';
const _lower = 'lower';

/// Minimum height of the open and the hidden card (a two-line title fits), so nothing jumps between cards.
const _cardHeight = 168.0;

/// First letter upper-case, Turkish aware ("ileri" -> "İleri").
String _cap(String s) {
  if (s.isEmpty) return s;
  final first = switch (s[0]) { 'i' => 'İ', 'ı' => 'I', final c => c.toUpperCase() };
  return first + s.substring(1);
}

/// Streak mode: the open card shows its value; swipe the next card up (higher) or down (lower), or use the buttons.
/// A mistake stops the run (jeton continues it up to 3 times). The server judges every guess. Full-width cards, no
/// value axis while playing (by request 2026-12-02); when the run ends every revealed card is shown on a timeline page
/// ([RunSummaryPage]).
class StreakScreen extends ConsumerWidget {
  const StreakScreen({super.key, this.runId, this.challengeCode});

  /// A challenge run (null = the normal run being played, or the intro).
  final String? runId;
  final String? challengeCode;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final provider = streakProvider(runId);
    ref.listen(provider, (previous, next) {
      final view = next.value;
      if (view == null) return;
      if (view.error != null) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(view.error!)));
      }
      if (view.noEnergy) showNoEnergyDialog(context, ref);
      if (view.noCoins) showNotEnoughCoins(context);
      final last = view.last;
      if (last != null && !identical(last, previous?.value?.last)) {
        last.correct ? HapticFeedback.lightImpact() : HapticFeedback.heavyImpact();
      }
      // The run just ended for good (the last mistake, the cards, or "Turu bitir"): its cards on a page of their own.
      final run = view.run;
      final before = previous?.value?.run;
      if (run != null &&
          before?.id == run.id &&
          !run.isPlaying &&
          !run.canContinue &&
          (before!.isPlaying || before.canContinue)) {
        Future<void>.delayed(const Duration(milliseconds: 700), () {
          if (context.mounted) showStreakTimeline(context, run);
        });
      }
    });

    final async = ref.watch(provider);
    final view = async.value;
    final run = view?.run;
    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            GameHeader(
              title: challengeCode == null ? 'Seri' : 'Meydan okuma',
              trailing: run == null
                  ? null
                  : Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        ContinueCoins(left: run.continuesLeft, max: run.maxContinues),
                        const SizedBox(width: 12),
                        _Counter(score: run.score, best: run.hasRecord ? run.best : null),
                        if (runId == null && (run.isPlaying || run.canContinue)) ...[
                          const SizedBox(width: 10),
                          RestartRunButton(onRestart: () => ref.read(provider.notifier).start(scope: run.scope)),
                        ],
                      ],
                    ),
            ),
            Expanded(
              child: switch (async) {
                AsyncValue(hasError: true) => GameMessage(
                    text: '${async.error}',
                    action: 'Tekrar dene',
                    onAction: () => ref.invalidate(provider),
                  ),
                _ when view == null => const Center(child: CircularProgressIndicator()),
                _ when run == null => _Intro(busy: view.busy),
                _ => _Board(view: view, run: run, provider: provider, challengeCode: challengeCode),
              },
            ),
          ],
        ),
      ),
    );
  }
}

/// "7" over "rekor 14".
class _Counter extends StatelessWidget {
  const _Counter({required this.score, required this.best});

  final int score;

  /// null = no record for this run (own deck, challenge).
  final int? best;

  @override
  Widget build(BuildContext context) => Semantics(
        label: best == null ? 'Seri $score' : 'Seri $score, rekor $best',
        excludeSemantics: true,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Text('$score', style: display(22, color: LU.accentText)),
            if (best != null) Text('rekor $best', style: const TextStyle(fontSize: 12, color: LU.muted)),
          ],
        ),
      );
}

class _Intro extends ConsumerWidget {
  const _Intro({required this.busy});

  final bool busy;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final best = ref.watch(homeProvider).value?.bestStreak ?? 0;
    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
      children: [
        Text('Daha büyük mü, daha küçük mü?', style: display(26)),
        const SizedBox(height: 8),
        const Text(
          'Açık kartın değerini görürsün. Sıradaki kartı yukarı (daha büyük) ya da aşağı (daha küçük) kaydır. '
          'Her doğru tahmin serini uzatır. Yanılınca tur durur; jetonla en çok 3 kez devam edebilirsin.',
          style: TextStyle(fontSize: 15, color: LU.muted, height: 1.4),
        ),
        const SizedBox(height: 20),
        if (best > 0)
          Panel(
            child: Row(
              children: [
                const Expanded(child: Text('Rekorun', style: TextStyle(fontSize: 15, color: LU.muted))),
                Text('$best', style: display(32, color: LU.accentText)),
              ],
            ),
          ),
        const SizedBox(height: 20),
        StartButtons(
          mode: 'streak',
          busy: busy,
          onStart: (scope) => ref.read(streakProvider(null).notifier).start(scope: scope),
        ),
      ],
    );
  }
}

class _Board extends ConsumerWidget {
  const _Board({required this.view, required this.run, required this.provider, required this.challengeCode});

  final StreakView view;
  final StreakRun run;
  final AsyncNotifierProvider<StreakController, StreakView> provider;
  final String? challengeCode;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final controller = ref.read(provider.notifier);
    final a = run.attribute;
    final canGuess = run.isPlaying && run.current != null && !view.busy;
    void report(GameCard card) {
      if (!run.ownDeck && !OfflineGames.isOffline(run.id)) showCardReportDialog(context, ref, card, screen: 'streak');
    }

    final last = view.last;
    final hint = run.hintAnswer;
    final playing = run.isPlaying && run.current != null;
    final topic = '${a.name}${run.scope == null ? '' : ' · ${run.scope!.name}'}';
    // The card just revealed: green when the guess was right, red when wrong.
    final tint = last == null || last.card.id != run.open.id
        ? null
        : last.correct
            ? const Color(0xFFDDF5E6)
            : const Color(0xFFFDE4E4);

    final header = Padding(
      padding: const EdgeInsets.fromLTRB(20, 0, 20, 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            !playing
                ? topic
                : hint != null
                    ? 'Joker: sıradaki kart ${switch (hint) {
                        _higher => a.higherLabel,
                        _lower => a.lowerLabel,
                        _ => 'eşit; iki cevap da doğru',
                      }}'
                    : '$topic: sıradaki kart açık karttan…',
            textAlign: TextAlign.center,
            style: hint != null && playing
                ? const TextStyle(fontSize: 15, color: LU.accentText, fontWeight: FontWeight.w600)
                : const TextStyle(fontSize: 15, color: LU.muted),
          ),
          if (playing) ...[
            const SizedBox(height: 8),
            JokerBar(
              hintLabel: 'Cevabı göster',
              hintLeft: run.hintsLeft,
              hintUsed: hint != null,
              swapsLeft: run.swapsLeft,
              canSwap: run.canSwap,
              stock: run.jokers,
              busy: view.busy,
              onHint: controller.joker,
              onSwap: controller.swap,
            ),
          ],
        ],
      ),
    );

    if (!playing) {
      return Column(
        children: [
          header,
          Expanded(
            child: ListView(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
              children: [
                _OpenCard(card: run.open, tint: tint, onReport: () => report(run.open)),
                _EndPanel(run: run, busy: view.busy, provider: provider, challengeCode: challengeCode),
              ],
            ),
          ),
        ],
      );
    }
    return Column(
      children: [
        header,
        Expanded(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 16),
            child: Column(
              children: [
                _OpenCard(card: run.open, tint: tint, onReport: () => report(run.open)),
                const SizedBox(height: 10),
                _GuessButton(
                  label: _cap(a.higherLabel),
                  icon: Icons.arrow_upward,
                  bg: LU.hand,
                  fg: LU.onHand,
                  marked: hint == _higher || hint == 'equal',
                  onPressed: canGuess ? () => controller.guess(_higher) : null,
                ),
                // The hidden card takes the rest of the screen; throw it up or down.
                Expanded(
                  child: _SwipeCard(
                    key: ValueKey(run.current!.id),
                    card: run.current!,
                    enabled: canGuess,
                    busy: view.busy,
                    onGuess: controller.guess,
                  ),
                ),
                _GuessButton(
                  label: _cap(a.lowerLabel),
                  icon: Icons.arrow_downward,
                  bg: LU.hand,
                  fg: LU.onHand,
                  marked: hint == _lower || hint == 'equal',
                  onPressed: canGuess ? () => controller.guess(_lower) : null,
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// Every card of a finished run on a page of its own. `history` is newest first and holds every revealed card once
/// the run is over; the open card is the last one.
Future<void> showStreakTimeline(BuildContext context, StreakRun run) => showRunSummary(
      context,
      title: 'Serinin kartları',
      attribute: run.attribute,
      cards: [...run.history.reversed, run.open],
      missed: run.missed,
      result: 'seri ${run.score}',
    );

class _GuessButton extends StatelessWidget {
  const _GuessButton(
      {required this.label, required this.icon, required this.bg, required this.fg, this.marked = false, this.onPressed});

  final String label;
  final IconData icon;
  final Color bg;
  final Color fg;

  /// The joker's answer: ringed.
  final bool marked;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) => SizedBox(
        width: double.infinity,
        child: FilledButton.icon(
          style: FilledButton.styleFrom(
            backgroundColor: bg,
            foregroundColor: fg,
            minimumSize: const Size.fromHeight(52),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(18),
              side: marked ? const BorderSide(color: LU.ink, width: 3) : BorderSide.none, // the button is orange
            ),
          ),
          onPressed: onPressed,
          icon: Icon(icon),
          label: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis),
        ),
      );
}

/// The reference card: its value is shown big.
class _OpenCard extends StatelessWidget {
  const _OpenCard({required this.card, required this.onReport, this.tint});

  final GameCard card;
  final Color? tint;
  final VoidCallback onReport;

  @override
  Widget build(BuildContext context) {
    final sub = [if (card.subtitle.isNotEmpty) card.subtitle, if (card.type.isNotEmpty) card.type].join(' · ');
    return Container(
      width: double.infinity,
      // Room for a two-line title: the card keeps its size from card to card.
      constraints: const BoxConstraints(minHeight: _cardHeight),
      decoration: BoxDecoration(color: tint ?? LU.surface, borderRadius: BorderRadius.circular(22), boxShadow: LU.shadow),
      child: Material(
        type: MaterialType.transparency,
        child: InkWell(
          borderRadius: BorderRadius.circular(22),
          onTap: () => showCardPreview(context, card),
          onLongPress: onReport,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const Text('Açık kart',
                    style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: LU.muted, letterSpacing: 0.5)),
                const SizedBox(height: 2),
                Text('${card.emoji.isEmpty ? '' : '${card.emoji} '}${card.title}',
                    textAlign: TextAlign.center,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 19)),
                FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Text(card.value ?? '', textAlign: TextAlign.center, style: display(40, color: LU.primary)),
                ),
                if (sub.isNotEmpty)
                  Text(sub,
                      textAlign: TextAlign.center,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 13, color: LU.muted)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The hidden card: drag it up (higher) or down (lower) past a threshold, or flick it.
class _SwipeCard extends StatefulWidget {
  const _SwipeCard({super.key, required this.card, required this.enabled, required this.busy, required this.onGuess});

  final GameCard card;
  final bool enabled;
  final bool busy;
  final void Function(String guess) onGuess;

  @override
  State<_SwipeCard> createState() => _SwipeCardState();
}

class _SwipeCardState extends State<_SwipeCard> {
  static const _threshold = 50.0;
  static const _flick = 600.0;
  double _dy = 0;

  void _end(DragEndDetails details) {
    final velocity = details.primaryVelocity ?? 0;
    final guess = (_dy <= -_threshold || velocity <= -_flick)
        ? _higher
        : (_dy >= _threshold || velocity >= _flick)
            ? _lower
            : null;
    setState(() => _dy = 0);
    if (guess != null) {
      HapticFeedback.selectionClick();
      widget.onGuess(guess);
    }
  }

  @override
  Widget build(BuildContext context) {
    final card = widget.card;
    final sub = [if (card.subtitle.isNotEmpty) card.subtitle, if (card.type.isNotEmpty) card.type].join(' · ');
    // Past the threshold the border shows which answer a release gives.
    final border = _dy <= -_threshold
        ? LU.primary
        : _dy >= _threshold
            ? LU.ink // the card itself is orange
            : Colors.transparent;
    return GestureDetector(
      onTap: () => showCardPreview(context, card, hand: true),
      onVerticalDragUpdate: widget.enabled ? (d) => setState(() => _dy = (_dy + d.delta.dy).clamp(-140.0, 140.0)) : null,
      onVerticalDragEnd: widget.enabled ? _end : null,
      child: Transform.translate(
        offset: Offset(0, _dy),
        child: Container(
          width: double.infinity,
          height: double.infinity,
          constraints: const BoxConstraints(minHeight: _cardHeight),
          margin: const EdgeInsets.symmetric(vertical: 10),
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 18),
          decoration: BoxDecoration(
            color: LU.hand,
            borderRadius: BorderRadius.circular(24),
            border: Border.all(color: border, width: 3),
            boxShadow: LU.liftShadow,
          ),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text('${card.emoji.isEmpty ? '' : '${card.emoji} '}${card.title}',
                  textAlign: TextAlign.center,
                  maxLines: 3,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(color: LU.onHand, fontWeight: FontWeight.w700, fontSize: 26)),
              const SizedBox(height: 6),
              Text('????',
                  style: display(42, color: LU.onHand.withValues(alpha: 0.8)).copyWith(letterSpacing: 8)),
              if (sub.isNotEmpty)
                Text(sub,
                    textAlign: TextAlign.center,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(color: LU.onHand.withValues(alpha: 0.75), fontSize: 13)),
              const SizedBox(height: 4),
              Text(widget.busy ? 'Kontrol ediliyor...' : 'Yukarı ya da aşağı kaydır',
                  style: TextStyle(color: LU.onHand.withValues(alpha: 0.7), fontSize: 12)),
            ],
          ),
        ),
      ),
    );
  }
}

class _EndPanel extends ConsumerWidget {
  const _EndPanel({required this.run, required this.busy, required this.provider, required this.challengeCode});

  final StreakRun run;
  final bool busy;
  final AsyncNotifierProvider<StreakController, StreakView> provider;

  /// Set for a challenge run: no new run from here, the result goes back to the challenge.
  final String? challengeCode;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final offer = run.canContinue;
    final record = run.newRecord;
    final offline = OfflineGames.isOffline(run.id); // costs no energy, back to the offline list
    final unlimited = offline || (ref.watch(homeProvider).value?.energy.unlimited ?? false);
    final title = switch (run.status) {
      'finished' => run.missed.isEmpty ? 'Bütün kartları bildin!' : 'Kartlar bitti',
      _ => offer ? 'Yanlış tahmin!' : 'Seri bitti',
    };
    return Panel(
      margin: const EdgeInsets.only(top: 12),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(title, style: display(22), textAlign: TextAlign.center),
          const SizedBox(height: 4),
          Text(
              record
                  ? 'Seri ${run.score} · yeni rekor!'
                  : run.hasRecord
                      ? 'Seri ${run.score} · rekor ${run.best}'
                      : 'Seri ${run.score}',
              style: TextStyle(color: record ? LU.accentText : LU.muted, fontWeight: FontWeight.w600)),
          if (offer) ...[
            const SizedBox(height: 12),
            ContinueOffer(
              runId: run.id,
              left: run.continuesLeft,
              max: run.maxContinues,
              onResumed: ref.read(provider.notifier).reload,
              onGiveUp: ref.read(provider.notifier).giveUp,
            ),
          ] else ...[
            const SizedBox(height: 8),
            TextButton.icon(
              onPressed: () => showStreakTimeline(context, run),
              icon: const Icon(Icons.timeline),
              label: const Text('Kartların sıralaması'),
            ),
            if (challengeCode == null && !run.ownDeck && !offline) ...[
              const SizedBox(height: 4),
              ChallengeFromRunButton(runId: run.id),
            ],
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: challengeCode != null
                  ? FilledButton(
                      onPressed: () => showChallengeResult(context, ref, challengeCode!),
                      child: const Text('Sonucu gör'),
                    )
                  : FilledButton(
                      onPressed: busy ? null : () => ref.read(provider.notifier).start(scope: run.scope),
                      child: Text(unlimited ? 'Yeni tur' : 'Yeni tur · 1 enerji'),
                    ),
            ),
            const SizedBox(height: 8),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton(onPressed: () => context.go(offline ? '/offline' : '/home'), child: const Text('Ana menü')),
            ),
          ],
        ],
      ),
    );
  }
}
