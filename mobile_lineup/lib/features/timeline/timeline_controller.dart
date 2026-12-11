import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../billing/coins_data.dart';
import '../catalog/catalog_data.dart';
import '../home/home_data.dart';
import '../offline/offline_sync.dart';
import 'timeline_api.dart';
import 'timeline_models.dart';

final timelineApiProvider =
    Provider<TimelineApi>((ref) => TimelineApi(ref.watch(apiClientProvider), ref.watch(offlinePlayProvider)));

/// Screen state: no run yet (the start buttons), or a run with the last move's result.
class TimelineView {
  const TimelineView({this.run, this.last, this.busy = false, this.error, this.noEnergy = false, this.noCoins = false});

  final RunState? run;
  final MoveResult? last;

  /// A request is in flight: no second move meanwhile.
  final bool busy;

  /// One-off message for a SnackBar (cleared on the next change).
  final String? error;

  /// One-off: the start was refused for lack of energy (the screen shows the dialog).
  final bool noEnergy;

  /// One-off: a jeton spend was refused for lack of jeton (the screen offers the store).
  final bool noCoins;

  TimelineView copyWith(
          {RunState? run,
          MoveResult? last,
          bool? busy,
          String? error,
          bool noEnergy = false,
          bool noCoins = false,
          bool clearLast = false}) =>
      TimelineView(
        run: run ?? this.run,
        last: clearLast ? null : (last ?? this.last),
        busy: busy ?? this.busy,
        error: error,
        noEnergy: noEnergy,
        noCoins: noCoins,
      );
}

/// null = the normal run being played (resume); a run id = that run (a challenge run).
final timelineProvider =
    AsyncNotifierProvider.autoDispose.family<TimelineController, TimelineView, String?>(TimelineController.new);

/// The server decides everything (CLAUDE.md rule 8); this only sends moves and keeps the latest payload.
class TimelineController extends AsyncNotifier<TimelineView> {
  TimelineController(this.runId);

  final String? runId;

  TimelineApi get _api => ref.read(timelineApiProvider);

  @override
  Future<TimelineView> build() async =>
      TimelineView(run: runId == null ? await _api.playing() : await _api.get(runId!));

  /// [scope]: a chosen category / deck, or the finished run's own ("Yeni tur"); null = mixed.
  Future<void> start({RunScope? scope}) async {
    final current = state.value ?? const TimelineView();
    if (current.busy) return;
    state = AsyncData(current.copyWith(busy: true, clearLast: true));
    try {
      state = AsyncData(TimelineView(run: await _api.start(scope: scope)));
      ref.invalidate(homeProvider);
    } on ApiException catch (e) {
      state = AsyncData(e.code == 'no_energy'
          ? current.copyWith(busy: false, noEnergy: true)
          : current.copyWith(busy: false, error: e.message));
    }
  }

  /// Joker (jeton): the server marks the current card and returns the run with its hint; the card is then placed
  /// there automatically.
  Future<void> joker() => _joker(spendJoker);

  /// Joker (jeton): another card instead of the current one.
  Future<void> swap() => _joker(spendSwap);

  Future<void> _joker(String key) async {
    final current = state.value;
    final run = current?.run;
    if (current == null || run == null || !run.isPlaying || current.busy) return;
    state = AsyncData(current.copyWith(busy: true));
    try {
      final result = await ref.read(coinServiceProvider).spend(key, target: run.id);
      final next = RunState.fromJson(result['run'] as Map<String, dynamic>);
      final slots = next.hintSlots;
      if (key != spendJoker || slots == null || slots.isEmpty || !next.isPlaying) {
        state = AsyncData(TimelineView(run: next, last: current.last));
        return;
      }
      // "Yeri göster": the place lights up for a moment, then the card goes there by itself (a normal move).
      state = AsyncData(TimelineView(run: next, last: current.last, busy: true));
      await Future<void>.delayed(const Duration(milliseconds: 600));
      if (!ref.mounted) return;
      final now = state.value;
      if (now == null || now.run?.current?.id != next.current?.id) return;
      state = AsyncData(now.copyWith(busy: false));
      await place(slots.first);
    } on ApiException catch (e) {
      final noCoins = e.code == 'not_enough_coins';
      state = AsyncData(current.copyWith(busy: false, error: noCoins ? null : e.message, noCoins: noCoins));
    }
  }

  /// After a continue (rewarded ad / jeton) the server resumed the run: show it again.
  Future<void> reload() async {
    final run = state.value?.run;
    if (run == null) return;
    state = AsyncData(TimelineView(run: await _api.get(run.id)));
  }

  /// Ends a run stopped by a mistake.
  Future<void> giveUp() async {
    final current = state.value;
    final run = current?.run;
    if (current == null || run == null) return;
    final ended = await _api.giveUp(run.id);
    state = AsyncData(TimelineView(run: ended, last: current.last));
    ref.invalidate(homeProvider);
  }

  Future<void> place(int slot) async {
    final current = state.value;
    final run = current?.run;
    if (current == null || run == null || !run.isPlaying || current.busy) return;
    state = AsyncData(current.copyWith(busy: true));
    try {
      final (result, next) = await _api.move(run.id, slot);
      state = AsyncData(TimelineView(run: next, last: result));
      if (!next.isPlaying) ref.invalidate(homeProvider);
    } on ApiException catch (e) {
      // e.g. the run ended meanwhile: reload what the server has
      RunState? fresh;
      try {
        fresh = runId == null ? await _api.playing() : await _api.get(runId!);
      } on ApiException {
        fresh = null;
      }
      state = AsyncData(TimelineView(run: fresh ?? run, last: current.last, error: e.message));
    }
  }
}
