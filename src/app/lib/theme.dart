import 'package:material_ui/material_ui.dart';

/// Amber of the BrightSide logo (RAD cover).
const Color brightSideAmber = Color(0xFFF9B234);

/// Black of the BrightSide logo (RAD cover).
const Color brightSideBlack = Color(0xFF030304);

/// Light theme of the citizen app, built on the logo colours.
ThemeData buildBrightSideTheme() {
  final ColorScheme colorScheme = ColorScheme.fromSeed(
    seedColor: brightSideAmber,
    primary: brightSideAmber,
    onPrimary: brightSideBlack,
    secondary: brightSideBlack,
    onSecondary: Colors.white,
  );
  return ThemeData(
    colorScheme: colorScheme,
    appBarTheme: const AppBarTheme(
      backgroundColor: brightSideAmber,
      foregroundColor: brightSideBlack,
    ),
    floatingActionButtonTheme: const FloatingActionButtonThemeData(
      backgroundColor: brightSideBlack,
      foregroundColor: brightSideAmber,
    ),
  );
}
