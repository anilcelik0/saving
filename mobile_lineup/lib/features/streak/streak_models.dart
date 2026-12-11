import '../billing/coins_data.dart';
import '../catalog/catalog_data.dart';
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
    this.hintsLeft = 0,
    this.swapsLeft = 0,
    this.jokers = JokerStock.none,
    this.canSwap = false,
    this.hintAnswer,
    this.scope,
    this.ownDeck = false,
    this.challenge = false,
    this.newRecord = false,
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
        hintsLeft: json['jokers_left'] as int? ?? 0,
        swapsLeft: json['swaps_left'] as int? ?? 0,
        jokers: JokerStock.fromJson(json['jokers']),
        canSwap: json['can_swap'] as bool? ?? false,
        hintAnswer: switch (json['hint']) {
          {'answer': final String answer} => answer,
          _ => null,
        },
        scope: RunScope.ofRun(json),
        ownDeck: json['own_deck'] as bool? ?? false,
        challenge: json['is_challenge'] as bool? ?? false,
        newRecord: json['new_record'] as bool? ?? false,
      );

  final String id;

  /// playing | lost | finished | abandoned
  final String status;

  /// Continues after a mistake: used / allowed in this run.
  final int continuesUsed;
  final int maxContinues;
  final int score;
  final int best;

  /// Stopped by a mistake and a continue is left (jeton / rewarded ad).
  final bool canContinue;
  final RunAttribute attribute;
  final GameCard open;
  final GameCard? current;

  /// Revealed cards before [open], newest first.
  final List<GameCard> history;

  /// Cards guessed wrong (sent once the run is over; several when it was continued).
  final Set<String> missed;

  /// Jokers left in this run; a swap also needs another card.
  final int hintsLeft;
  final int swapsLeft;
  final bool canSwap;

  /// Jokers the user holds (used before jeton).
  final JokerStock jokers;

  /// Joker bought for the current card: higher | lower | equal (equal = either guess is right). null = none.
  final String? hintAnswer;

  /// The category / deck the run was narrowed to (null = mixed); "Yeni tur" keeps it.
  final RunScope? scope;

  /// A Plus player's own deck: no challenge, no report of single cards.
  final bool ownDeck;
  final bool challenge;

  /// The run is over and beat every earlier run of its scope.
  final bool newRecord;

  /// Own decks and challenges keep no record.
  bool get hasRecord => !ownDeck && !challenge;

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
