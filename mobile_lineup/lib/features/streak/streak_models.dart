import '../filters/run_filters.dart';
import '../timeline/timeline_models.dart';

/// A Streak run (`mode=streak`). [open] carries its value; [current] never does until it is guessed.
class StreakRun {
  const StreakRun({
    required this.id,
    required this.status,
    required this.continuesUsed,
    required this.maxContinues,
    required this.score,
    required this.best,
    required this.canContinue,
    required this.attribute,
    required this.open,
    required this.current,
    required this.history,
    this.missed = const {},
    this.jokersUsed = 0,
    this.hintAnswer,
    this.filter,
  });

  factory StreakRun.fromJson(Map<String, dynamic> json) => StreakRun(
        id: json['id'] as String,
        status: json['status'] as String,
        continuesUsed: json['continues_used'] as int,
        maxContinues: json['max_continues'] as int,
        score: json['score'] as int,
        best: json['best'] as int,
        canContinue: json['can_continue'] as bool,
        attribute: RunAttribute.fromJson(json['attribute'] as Map<String, dynamic>),
        open: GameCard.fromJson(json['open'] as Map<String, dynamic>),
        current: json['current'] == null ? null : GameCard.fromJson(json['current'] as Map<String, dynamic>),
        history: [for (final c in json['history'] as List) GameCard.fromJson(c as Map<String, dynamic>)],
        missed: {for (final id in json['missed'] as List? ?? const []) id as String},
        jokersUsed: json['jokers_used'] as int? ?? 0,
        hintAnswer: switch (json['hint']) {
          {'answer': final String answer} => answer,
          _ => null,
        },
        filter: RunFilter.ofRun(json),
      );

  final String id;

  /// playing | lost | finished | abandoned
  final String status;

  /// Continues after a mistake: used / allowed in this run.
  final int continuesUsed;
  final int maxContinues;
  final int score;
  final int best;

  /// Stopped by a mistake and a continue is left (jeton / rewarded ad / Plus).
  final bool canContinue;
  final RunAttribute attribute;
  final GameCard open;
  final GameCard? current;

  /// Revealed cards before [open], newest first.
  final List<GameCard> history;

  /// Cards guessed wrong (sent once the run is over; several when it was continued).
  final Set<String> missed;

  final int jokersUsed;

  /// Joker bought for the current card: higher | lower | equal (equal = either guess is right). null = none.
  final String? hintAnswer;

  /// The topic / tag the run was narrowed to (null = mixed); "Yeni tur" keeps it.
  final RunFilter? filter;

  bool get isPlaying => status == 'playing';

  int get continuesLeft => maxContinues - continuesUsed;
}

class GuessResult {
  const GuessResult({required this.correct, required this.guess, required this.relation, required this.card});

  factory GuessResult.fromJson(Map<String, dynamic> json) => GuessResult(
        correct: json['correct'] as bool,
        guess: json['guess'] as String,
        relation: json['relation'] as String,
        card: GameCard.fromJson(json['card'] as Map<String, dynamic>),
      );

  final bool correct;

  /// higher | lower
  final String guess;

  /// higher | lower | equal (revealed card vs the previous open card)
  final String relation;
  final GameCard card;
}
