import '../../core/api_client.dart';
import '../catalog/catalog_data.dart';
import '../offline/offline_games.dart';
import '../offline/offline_sync.dart';
import 'timeline_models.dart';

/// `lineup_games` endpoints (/api/v1/lineup/games/runs/...); offline runs (scope.offline, ids `off-`) go to the
/// device's [OfflineGames] instead, with the same payloads.
class TimelineApi {
  TimelineApi(this._api, this._offline);

  final ApiClient _api;
  final OfflinePlay _offline;

  /// The run being played, if any (to resume after leaving the screen).
  Future<RunState?> playing() async {
    final data = await _api.get('lineup/games/runs/', query: {'mode': 'timeline'});
    final playing = data['playing'];
    return playing == null ? null : RunState.fromJson(playing as Map<String, dynamic>);
  }

  Future<RunState> get(String runId) async => RunState.fromJson(OfflineGames.isOffline(runId)
      ? await _offline.get(runId)
      : await _api.get('lineup/games/runs/$runId/') as Map<String, dynamic>);

  /// [scope] null = mixed.
  Future<RunState> start({RunScope? scope}) async {
    if (scope != null && scope.offline) return RunState.fromJson(await _offline.start('timeline', scope));
    final data = await _api.post('lineup/games/runs/', data: {'mode': 'timeline', ...?scope?.params});
    return RunState.fromJson(data as Map<String, dynamic>);
  }

  /// "Turu bitir": no more continues.
  Future<RunState> giveUp(String runId) async => RunState.fromJson(OfflineGames.isOffline(runId)
      ? await _offline.giveUp(runId)
      : await _api.post('lineup/games/runs/$runId/give-up/') as Map<String, dynamic>);

  /// [slot] = gap index (0 = above the first card).
  Future<(MoveResult, RunState)> move(String runId, int slot) async {
    final data = OfflineGames.isOffline(runId)
        ? await _offline.place(runId, slot)
        : await _api.post('lineup/games/runs/$runId/moves/', data: {'slot': slot});
    return (
      MoveResult.fromJson(data['result'] as Map<String, dynamic>),
      RunState.fromJson(data['run'] as Map<String, dynamic>),
    );
  }
}
