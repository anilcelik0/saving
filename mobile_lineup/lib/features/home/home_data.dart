import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/providers.dart';
import '../billing/coins_data.dart';
import '../offline/offline_sync.dart';
import '../session/session_controller.dart';

/// Energy as the server computed it; the seconds count down locally from [fetchedAt].
class EnergyInfo {
  const EnergyInfo({
    required this.current,
    required this.max,
    required this.cost,
    required this.unlimited,
    required this.unlimitedSeconds,
    required this.nextInSeconds,
    required this.fullInSeconds,
    required this.plus,
    required this.fetchedAt,
  });

  factory EnergyInfo.fromJson(Map<String, dynamic> json) => EnergyInfo(
        current: json['current'] as int,
        max: json['max'] as int,
        cost: json['cost'] as int,
        unlimited: json['unlimited'] as bool,
        unlimitedSeconds: json['unlimited_seconds'] as int?,
        nextInSeconds: json['next_in_seconds'] as int?,
        fullInSeconds: json['full_in_seconds'] as int?,
        plus: json['plus'] as bool? ?? false,
        fetchedAt: DateTime.now(),
      );

  final int current;
  final int max;
  final int cost;

  /// Plus or new players' first days: starts cost nothing.
  final bool unlimited;

  /// null = no end (Plus).
  final int? unlimitedSeconds;
  final bool plus;

  /// null when full.
  final int? nextInSeconds;
  final int? fullInSeconds;
  final DateTime fetchedAt;

  bool get canStart => unlimited || current >= cost;

  /// Seconds left from [total] (as sent by the server) at [now].
  int left(int total, DateTime now) {
    final passed = now.difference(fetchedAt).inSeconds;
    return total - passed < 0 ? 0 : total - passed;
  }
}

class PlayingRun {
  const PlayingRun({required this.id, required this.score});

  final String id;
  final int score;
}

/// Today's daily puzzle as far as the user got.
class DailyHome {
  const DailyHome({
    required this.number,
    required this.status,
    required this.attemptsUsed,
    required this.maxAttempts,
    required this.cards,
    required this.solvedIn,
    required this.streak,
  });

  factory DailyHome.fromJson(Map<String, dynamic> json) => DailyHome(
        number: json['number'] as int,
        status: json['status'] as String,
        attemptsUsed: json['attempts_used'] as int,
        maxAttempts: json['max_attempts'] as int? ?? 5,
        cards: json['cards'] as int? ?? 6,
        solvedIn: json['solved_in'] as int?,
        streak: json['streak'] as int? ?? 0,
      );

  final int number;

  /// new | playing | won | lost
  final String status;
  final int attemptsUsed;
  final int maxAttempts;

  /// Cards in today's puzzle.
  final int cards;
  final int? solvedIn;

  /// Consecutive solved puzzles (today's open puzzle does not break it yet).
  final int streak;
}

/// `GET lineup/games/home/`: energy, runs to resume, records, today's puzzle.
class HomeInfo {
  const HomeInfo({
    required this.energy,
    required this.playing,
    required this.bestStreak,
    required this.timelineWins,
    required this.daily,
    required this.plus,
    required this.coins,
    required this.adsLeftToday,
    this.jokers = JokerStock.none,
    this.gift,
    this.deckInvites = 0,
  });

  factory HomeInfo.fromJson(Map<String, dynamic> json) {
    final playing = json['playing'] as Map<String, dynamic>;
    return HomeInfo(
      energy: EnergyInfo.fromJson(json['energy'] as Map<String, dynamic>),
      playing: {
        for (final MapEntry(:key, :value) in playing.entries)
          if (value is Map) key: PlayingRun(id: value['id'] as String, score: value['score'] as int),
      },
      bestStreak: json['best_streak'] as int,
      timelineWins: json['timeline_wins'] as int,
      daily: json['daily'] == null ? null : DailyHome.fromJson(json['daily'] as Map<String, dynamic>),
      plus: PlusStatus.fromJson(json['plus'] as Map<String, dynamic>? ?? const {}),
      coins: json['coins'] as int? ?? 0,
      adsLeftToday: json['ads_left_today'] as int?,
      jokers: JokerStock.fromJson(json['jokers']),
      gift: switch (json['gift']) {
        {'amount': final int amount, 'available': true} => amount,
        _ => null,
      },
      deckInvites: json['deck_invites'] as int? ?? 0,
    );
  }

  final EnergyInfo energy;

  /// mode -> run being played
  final Map<String, PlayingRun> playing;
  final int bestStreak;
  final int timelineWins;

  /// null when no puzzle can be made (not enough cards).
  final DailyHome? daily;
  final PlusStatus plus;

  /// Jeton balance.
  final int coins;

  /// Jokers held (bought in packs).
  final JokerStock jokers;

  /// Rewarded ads left today (null = no cap).
  final int? adsLeftToday;

  /// Plus: today's jeton gift that can be taken now (null = none, or already taken).
  final int? gift;

  /// Deck invites waiting for an answer.
  final int deckInvites;
}

/// Plus (monthly subscription): no ads, unlimited energy, daily archive, daily jeton gift, own decks.
class PlusStatus {
  const PlusStatus({required this.active, required this.expiresAt, this.test = false});

  factory PlusStatus.fromJson(Map<String, dynamic> json) => PlusStatus(
        active: json['active'] as bool? ?? false,
        test: json['test'] as bool? ?? false,
        expiresAt: DateTime.tryParse(json['expires_at'] as String? ?? '')?.toLocal(),
      );

  final bool active;

  /// Closed test: everyone has Plus and jeton is topped up by the server.
  final bool test;

  /// End of the paid period (renewed by the store); null = no end date (an admin grant).
  final DateTime? expiresAt;
}

/// Refreshed by the game controllers after a start (energy spent) and when a run ends.
final homeProvider = FutureProvider.autoDispose<HomeInfo>((ref) async {
  ref.watch(currentUserIdProvider);
  final play = ref.read(offlinePlayProvider); // read before the await: the provider may be disposed meanwhile
  final data = await ref.watch(apiClientProvider).get('lineup/games/home/');
  final home = HomeInfo.fromJson(data as Map<String, dynamic>);
  play.onlineBalance(home.coins, jokers: home.jokers);
  return home;
});
