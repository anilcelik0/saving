import 'package:google_fonts/google_fonts.dart';
import 'package:material_ui/material_ui.dart';

/// "Gündüz" palette from the Phase 8 design canvas (light background, blue primary, orange accent).
abstract final class LU {
  // "Kum" theme (chosen 2026-12-11): warm paper ground, deep blue primary, the logo's orange for the card in hand.
  static const bg = Color(0xFFF6F1E8);
  static const surface = Color(0xFFFFFDF8);
  static const ink = Color(0xFF1E1B16);
  static const muted = Color(0xFF5C554A);
  static const line = Color(0xFFE4DAC8);
  static const empty = Color(0xFFEDE5D6);

  /// Inactive marks (empty energy, grips) on light surfaces.
  static const faint = Color(0xFFC9BEAB);

  static const primary = Color(0xFF1F4FD1);
  static const primarySoft = Color(0xFFE3E9FB);
  static const onPrimarySoft = Color(0xFF173B9E);

  /// The card being placed / guessed (Timeline hand, Streak hidden card).
  static const hand = Color(0xFFE8701F);
  static const onHand = Color(0xFF1E1B16);

  /// Fills (energy, axis); [accentText] for text on light surfaces, [accentStrong] under white text.
  static const accent = Color(0xFFE8701F);
  static const accentText = Color(0xFFA84A0C);
  static const accentStrong = Color(0xFFC2410C);
  static const accentSoft = Color(0xFFFBE3CF);
  static const onAccentSoft = Color(0xFF8A3A08);

  /// Daily puzzle marks.
  static const right = Color(0xFF1F9D55);
  static const near = Color(0xFFF2B53A);
  static const wrong = Color(0xFFC93C3C);

  static const radius = 16.0;
  static const shadow = [BoxShadow(color: Color(0x141E1B16), blurRadius: 3, offset: Offset(0, 1))];
  static const liftShadow = [BoxShadow(color: Color(0x471E1B16), blurRadius: 28, offset: Offset(0, 12))];
}

/// Headings and numbers (Space Grotesk); body text uses Inter through the theme.
TextStyle display(double size, {Color? color, FontWeight weight = FontWeight.w700}) =>
    GoogleFonts.spaceGrotesk(fontSize: size, fontWeight: weight, color: color ?? LU.ink, height: 1.1);

ThemeData buildTheme() {
  final scheme = ColorScheme.fromSeed(seedColor: LU.primary).copyWith(
    primary: LU.primary,
    onPrimary: Colors.white,
    primaryContainer: LU.primarySoft,
    onPrimaryContainer: LU.onPrimarySoft,
    secondary: LU.accentStrong,
    onSecondary: Colors.white,
    secondaryContainer: LU.accentSoft,
    onSecondaryContainer: LU.onAccentSoft,
    surface: LU.bg,
    onSurface: LU.ink,
    onSurfaceVariant: LU.muted,
    surfaceContainerLowest: LU.surface,
    surfaceContainerLow: LU.surface,
    surfaceContainer: LU.surface,
    outlineVariant: LU.line,
    error: LU.wrong,
  );
  final base = ThemeData(colorScheme: scheme);
  final text = GoogleFonts.interTextTheme(base.textTheme)
      .copyWith(
        headlineMedium: display(28),
        headlineSmall: display(24),
        titleLarge: display(20),
        titleMedium: display(17), // section titles of the list screens
        titleSmall: display(15),
      )
      .apply(bodyColor: LU.ink, displayColor: LU.ink);
  final shape = RoundedRectangleBorder(borderRadius: BorderRadius.circular(LU.radius));
  final label = GoogleFonts.inter(fontSize: 16, fontWeight: FontWeight.w600);
  return base.copyWith(
    scaffoldBackgroundColor: LU.bg,
    textTheme: text,
    appBarTheme: AppBarTheme(
      backgroundColor: LU.bg,
      foregroundColor: LU.ink,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      titleTextStyle: display(20),
    ),
    cardTheme: CardThemeData(
      color: LU.surface,
      elevation: 1,
      shadowColor: const Color(0x331E1B16),
      margin: const EdgeInsets.symmetric(vertical: 5),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
    ),
    listTileTheme: const ListTileThemeData(iconColor: LU.muted),
    dividerTheme: const DividerThemeData(color: LU.line, space: 1),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: LU.surface,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(LU.radius), borderSide: const BorderSide(color: LU.line)),
      enabledBorder:
          OutlineInputBorder(borderRadius: BorderRadius.circular(LU.radius), borderSide: const BorderSide(color: LU.line)),
      focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(LU.radius), borderSide: const BorderSide(color: LU.primary, width: 2)),
    ),
    dialogTheme: DialogThemeData(
      backgroundColor: LU.surface,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
    ),
    bottomSheetTheme: const BottomSheetThemeData(backgroundColor: LU.bg, showDragHandle: true),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: SegmentedButton.styleFrom(selectedBackgroundColor: LU.primarySoft, selectedForegroundColor: LU.onPrimarySoft),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(minimumSize: const Size(64, 52), shape: shape, textStyle: label),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(minimumSize: const Size(64, 52), shape: shape, textStyle: label),
    ),
    snackBarTheme: const SnackBarThemeData(behavior: SnackBarBehavior.floating),
  );
}

/// Round white 44 px icon button used in screen headers (back, archive, ...).
class CircleIconButton extends StatelessWidget {
  const CircleIconButton({super.key, required this.icon, required this.tooltip, required this.onPressed});

  final IconData icon;
  final String tooltip;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => Tooltip(
        message: tooltip,
        child: Material(
          color: LU.surface,
          shape: const CircleBorder(),
          elevation: 0,
          child: InkWell(
            customBorder: const CircleBorder(),
            onTap: onPressed,
            child: Container(
              width: 44,
              height: 44,
              decoration: const BoxDecoration(shape: BoxShape.circle, boxShadow: LU.shadow),
              child: Icon(icon, size: 22, color: LU.ink),
            ),
          ),
        ),
      );
}
