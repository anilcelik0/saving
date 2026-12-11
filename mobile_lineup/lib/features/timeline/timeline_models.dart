import '../billing/coins_data.dart';
import '../catalog/catalog_data.dart';

/// Shapes of the `/lineup/games/runs/` payloads. A card's [GameCard.value] is only present after it was played.
class GameCard {
  const GameCard({
    required this.id,
    required this.title,
    required this.subtitle,
    required this.emoji,
    required this.type,
    required this.details,
    this.value,
    this.sort,
  });

  factory GameCard.fromJson(Map<String, dynamic> json) => GameCard(
        id: json['id'] as String,
        title: json['title'] as String,
        subtitle: json['subtitle'] as String? ?? '',
        emoji: json['emoji'] as String? ?? '',
        type: json['type'] as String? ?? '',
        details: [for (final d in (json['details'] as List? ?? const [])) d as String],
        value: json['value'] as String?,
        sort: (json['sort'] as num?)?.toDouble(),
      );

  final String id;
  final String title;
  final String subtitle;
  final String emoji;
  final String type;
  final List<String> details;
  final String? value;

  /// Display order of a revealed value (value axes); never used to judge a move.
  final double? sort;
}

class RunAttribute {
  const RunAttribute({required this.name, required this.unit, required this.lowerLabel, required this.higherLabel});

  factory RunAttribute.fromJson(Map<String, dynamic> json) => RunAttribute(
        name: json['name'] as String,
        unit: json['unit'] as String? ?? '',
        lowerLabel: json['lower_label'] as String,
        higherLabel: json['higher_label'] as String,
      );

  final String name;
  final String unit;
  final String lowerLabel;
  final String higherLabel;
}

class RunState {
  const RunState({
    required this.id,
    required this.status,
    required this.continuesUsed,
    required this.maxContinues,
    required this.score,
    required this.target,
    required this.attribute,
    required this.line,
    required this.current,
    required this.canContinue,
    this.goal = 8,
    this.section = 0,
    this.sections = 1,
    this.hintsLeft = 0,
    this.swapsLeft = 0,
    this.jokers = JokerStock.none,
    this.canSwap = false,
    this.hintSlots,
    this.scope,
    this.ownDeck = false,
    this.missedCard,
    this.missed = const {},
    this.cards = const [],
  });

  factory RunState.fromJson(Map<String, dynamic> json) => RunState(
        id: json['id'] as String,
        status: json['status'] as String,
        continuesUsed: json['continues_used'] as int,
        maxContinues: json['max_continues'] as int,
        score: json['score'] as int,
        target: json['target'] as int,
        attribute: RunAttribute.fromJson(json['attribute'] as Map<String, dynamic>),
        line: [for (final c in json['line'] as List) GameCard.fromJson(c as Map<String, dynamic>)],
        current: json['current'] == null ? null : GameCard.fromJson(json['current'] as Map<String, dynamic>),
        canContinue: json['can_continue'] as bool? ?? false,
        goal: json['goal'] as int? ?? (json['target'] as int) - 1,
        section: json['section'] as int? ?? 0,
        sections: (json['sections'] as List?)?.length ?? 1,
        hintsLeft: json['jokers_left'] as int? ?? 0,
        swapsLeft: json['swaps_left'] as int? ?? 0,
        jokers: JokerStock.fromJson(json['jokers']),
        canSwap: json['can_swap'] as bool? ?? false,
        hintSlots: switch (json['hint']) {
          {'slots': final List slots} => [for (final s in slots) s as int],
          _ => null,
        },
        scope: RunScope.ofRun(json),
        ownDeck: json['own_deck'] as bool? ?? false,
        missedCard: switch (json['missed_card']) {
          final Map<String, dynamic> card => GameCard.fromJson(card),
          _ => null,
        },
        missed: {for (final id in json['missed'] as List? ?? const []) id as String},
        cards: [for (final c in json['cards'] as List? ?? const []) GameCard.fromJson(c as Map<String, dynamic>)],
      );

  final String id;

  /// playing | won | lost | finished
  final String status;

  /// Continues after a mistake: used / allowed in this run.
  final int continuesUsed;
  final int maxContinues;
  final int score;

  /// Cards on a full line (of the current section).
  final int target;

  /// Cards to place in the whole run.
  final int goal;

  /// Long own decks are played in sections (0-based).
  final int section;
  final int sections;
  final RunAttribute attribute;
  final List<GameCard> line;
  final GameCard? current;

  /// Stopped by a mistake and a continue is left (jeton / rewarded ad).
  final bool canContinue;

  /// Jokers left in this run; a swap also needs another card.
  final int hintsLeft;
  final int swapsLeft;
  final bool canSwap;

  /// Jokers the user holds (used before jeton).
  final JokerStock jokers;

  /// Joker bought for the current card: the server slots (gaps counted from the lowest card) where it fits;
  /// several on a tie. null = no joker for this card.
  final List<int>? hintSlots;

  /// The category / deck the run was narrowed to (null = mixed); "Yeni tur" keeps it.
  final RunScope? scope;

  /// A Plus player's own deck: no challenge, no report of single cards.
  final bool ownDeck;

  /// The wrongly placed card of a stopped run, with its value.
  final GameCard? missedCard;

  /// Cards placed wrong (sent once the run is over).
  final Set<String> missed;

  /// Own deck, run over: every card that came (its line only holds the last section).
  final List<GameCard> cards;

  bool get isPlaying => status == 'playing';

  int get continuesLeft => maxContinues - continuesUsed;
}

class MoveResult {
  const MoveResult({required this.correct, required this.validSlots, required this.card});

  factory MoveResult.fromJson(Map<String, dynamic> json) => MoveResult(
        correct: json['correct'] as bool,
        validSlots: [for (final s in json['valid_slots'] as List) s as int],
        card: GameCard.fromJson(json['card'] as Map<String, dynamic>),
      );

  final bool correct;
  final List<int> validSlots;
  final GameCard card;
}
