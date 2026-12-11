import '../../core/api_client.dart';
import '../catalog/catalog_data.dart';
import '../offline/offline_games.dart';
import '../offline/offline_sync.dart';
import 'streak_models.dart';

/// Streak runs on the shared runs endpoints (/api/v1/lineup/games/runs/...); offline runs on the device (see
/// TimelineApi).
class StreakApi {
  StreakApi(this._api, this._offline);

  final ApiClient _api;
  final OfflinePlay _offline;

  Future<StreakRun?> playing() async {
    final data = await _api.get('lineup/games/runs/', query: {'mode': 'streak'});
    final playing = data['playing'];
    return playing == null ? null : StreakRun.fromJson(playing as Map<String, dynamic>);
  }

  Future<StreakRun> get(String runId) async => StreakRun.fromJson(OfflineGames.isOffline(runId)
      ? await _offline.get(runId)
      : await _api.get('lineup/games/runs/$runId/') as Map<String, dynamic>);

  /// [scope] null = mixed.
  Future<StreakRun> start({RunScope? scope}) async {
    if (scope != null && scope.offline) return StreakRun.fromJson(await _offline.start('streak', scope));
    final data = await _api.post('lineup/games/runs/', data: {'mode': 'streak', ...?scope?.params});
    return StreakRun.fromJson(data as Map<String, dynamic>);
  }

  /// "Turu bitir": no more continues.
  Future<StreakRun> giveUp(String runId) async => StreakRun.fromJson(OfflineGames.isOffline(runId)
      ? await _offline.giveUp(runId)
      : await _api.post('lineup/games/runs/$runId/give-up/') as Map<String, dynamic>);

  /// [guess] = `higher` or `lower`.
  Future<(GuessResult, StreakRun)> guess(String runId, String guess) async {
    final data = OfflineGames.isOffline(runId)
        ? await _offline.guess(runId, guess)
        : await _api.post('lineup/games/runs/$runId/moves/', data: {'guess': guess});
    return (
      GuessResult.fromJson(data['result'] as Map<String, dynamic>),
      StreakRun.fromJson(data['run'] as Map<String, dynamic>),
    );
  }
}
