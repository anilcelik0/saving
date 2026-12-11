import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/providers.dart';
import '../billing/coins_data.dart';
import '../catalog/catalog_data.dart';
import '../session/session_controller.dart';
import 'offline_games.dart';
import 'offline_pack.dart';

/// Offline play around [OfflineGames]: loads the user's pack and stored runs, writes every change to the encrypted
/// store, and uploads a run as soon as it is over (else at the next sync, when a connection is there). After the
/// upload the server's run takes its place, so the end panel shows the stored run (record, challenge).
class OfflinePlay {
  OfflinePlay(this._ref);

  final Ref _ref;
  final games = OfflineGames();
  String? _userId;
  Future<void>? _loading;

  /// Offline id -> the server's run after the upload.
  final _server = <String, Map<String, dynamic>>{};

  /// The signed-in user's pack and runs (without a session: the last user who synced on this device).
  Future<OfflineGames> ready() async {
    final userId = _ref.read(currentUserIdProvider) ?? await OfflineStore.lastUser();
    if (userId != null && userId != _userId) {
      _userId = userId;
      _loading = _load(userId);
    }
    await _loading;
    return games;
  }

  Future<void> _load(String userId) async {
    games.clear();
    games.pack = await OfflineStore.load(userId);
    if (games.pack != null) games.restore(await OfflineStore.loadRuns(userId));
  }

  Future<void> _save() async {
    final userId = _userId;
    if (userId != null) await OfflineStore.saveRuns(userId, games.toStore());
  }

  Future<Map<String, dynamic>> get(String id) async {
    if (_server[id] case final run?) return run;
    await ready();
    return games.get(id);
  }

  Future<Map<String, dynamic>> start(String mode, RunScope scope) async {
    await ready();
    final run = games.start(mode, scope);
    await _save();
    await upload(); // runs it abandoned
    return run;
  }

  Future<Map<String, dynamic>> place(String id, int slot) => _move(id, () => games.place(id, slot));

  Future<Map<String, dynamic>> guess(String id, String guess) => _move(id, () => games.guess(id, guess));

  Future<Map<String, dynamic>> giveUp(String id) async {
    await ready();
    final run = games.giveUp(id);
    await _save();
    return await _closed(id) ?? run;
  }

  /// Joker / swap / continue on an offline run, from the jeton the device knows of.
  Future<Map<String, dynamic>> spend(String key, String id) async {
    await ready();
    final data = games.spend(key, id);
    await _save();
    final server = await _closed(id);
    return server == null ? data : {'run': server};
  }

  Future<Map<String, dynamic>> _move(String id, Map<String, dynamic> Function() move) async {
    await ready();
    final data = move();
    await _save();
    final server = await _closed(id);
    return server == null ? data : {...data, 'run': server};
  }

  /// A run that just ended goes up at once when there is a connection; returns the server's run then.
  Future<Map<String, dynamic>?> _closed(String id) async {
    if (!games.isClosed(id)) return null;
    await upload(only: id);
    return _server[id];
  }

  /// Uploads the runs that are over. Stops at the first connection problem (the rest wait for the next sync); a
  /// run the server refuses (a deck changed, no longer owned) is dropped and costs nothing.
  Future<void> upload({String? only}) async {
    await ready();
    final userId = _userId;
    if (userId == null || _ref.read(currentUserIdProvider) != userId) return; // the server needs this user's session
    final api = _ref.read(apiClientProvider);
    var coins = false;
    for (final body in games.pendingUploads()) {
      final id = body['id'] as String;
      if (only != null && id != only) continue;
      try {
        final data = await api.post('lineup/games/offline/runs/', data: body) as Map<String, dynamic>;
        _server[id] = data['run'] as Map<String, dynamic>;
        games.uploaded(id,
            coins: data['coins'] as int?, jokers: data['jokers'] == null ? null : JokerStock.fromJson(data['jokers']));
        coins = true;
      } on ApiException catch (e) {
        final status = e.statusCode;
        if (status == null || status == 401 || status == 403 || status >= 500) break;
        games.dropped(id);
      }
      await _save();
    }
    if (coins) await _saveCoins(userId);
  }

  /// A balance read online (home, jeton screens): offline spends count from it, so jeton spent online since the
  /// last pack can't be spent again offline.
  Future<void> onlineBalance(int coins, {JokerStock? jokers}) async {
    final userId = _ref.read(currentUserIdProvider);
    final pack = games.pack;
    if (userId == null || userId != _userId || pack == null) return;
    final sameJokers = jokers == null || (jokers.hint == pack.jokers.hint && jokers.swap == pack.jokers.swap);
    if (pack.coins == coins && sameJokers) return;
    pack.coins = coins;
    if (jokers != null) pack.jokers = jokers;
    await _saveCoins(userId);
  }

  /// The stored pack keeps the balance the server reported, so a restart counts from it.
  Future<void> _saveCoins(String userId) async {
    final json = await OfflineStore.loadJson(userId);
    final pack = games.pack;
    if (json == null || pack == null) return;
    await OfflineStore.save(userId, {...json, 'coins': pack.coins, 'jokers': pack.jokers.toJson()});
  }

  /// A new pack from the server (the device's runs keep their cards).
  void usePack(OfflinePack pack) => games.pack = pack;
}

final offlinePlayProvider = Provider<OfflinePlay>(OfflinePlay.new);

/// Home: uploads the runs played offline, then downloads the pack when it changed (once per app session and user;
/// invalidate after a deck purchase). The answer always carries the jeton balance, prices and records.
final offlineSyncProvider = FutureProvider<OfflinePack?>((ref) async {
  final userId = ref.watch(currentUserIdProvider);
  if (userId == null) return null;
  final play = ref.read(offlinePlayProvider);
  await play.ready();
  await play.upload();
  final stored = await OfflineStore.loadJson(userId);
  try {
    final data = await ref.read(apiClientProvider).get('lineup/games/offline/',
        query: {if (stored != null) 'version': stored['version']}) as Map<String, dynamic>;
    final unchanged = data.remove('unchanged') == true && stored != null;
    final json = unchanged ? {...stored, ...data} : data;
    await OfflineStore.save(userId, json);
    final pack = OfflinePack.fromJson(json);
    play.usePack(pack);
    return pack;
  } on ApiException {
    return play.games.pack;
  }
});

/// The pack the offline screens play from: the signed-in user's, else the last one stored on this device.
final offlinePackProvider = FutureProvider<OfflinePack?>((ref) async {
  if (ref.watch(currentUserIdProvider) != null) {
    final synced = await ref.watch(offlineSyncProvider.future);
    if (synced != null) return synced;
  }
  return (await ref.read(offlinePlayProvider).ready()).pack;
});
