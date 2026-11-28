import 'package:material_ui/material_ui.dart';

/// Amber of the app: active tab, primary buttons (UI spec, pages 4-8).
const Color brightSideAmber = Color(0xFFE5A93B);

/// Black of the BrightSide logo: text and outlines.
const Color brightSideBlack = Color(0xFF000000);

/// Secondary text: descriptions, labels, eyebrows.
const Color brightSideTextSecondary = Color(0xFF6E6E73);

/// Muted icons, such as the chevron of a navigation row.
const Color brightSidePlaceholder = Color(0xFF8E8E93);

/// Outline icons of the tabs and of the empty states.
const Color brightSideIcon = Color(0xFF1C1C1E);

/// Border of the cards.
const Color brightSideCardBorder = Color(0xFFC7C7CC);

/// Line under the app bar.
const Color brightSideDivider = Color(0xFFE5E5EA);

/// Grey of the icon boxes.
const Color brightSideIconBox = Color(0xFFEBEBF0);

/// Background of the bottom navigation.
const Color brightSideNavBackground = Color(0xFFF2F2F7);

/// Line above the bottom navigation.
const Color brightSideNavBorder = Color(0xFFD1D1D6);

/// BrightSide logo, used by the "Assistente" button.
const String brightSideLogoAsset = 'assets/images/brightside_logo.png';

/// Light theme of the citizen app, built on the tokens of the UI spec.
ThemeData buildBrightSideTheme() {
  final ColorScheme colorScheme = ColorScheme.fromSeed(
    seedColor: brightSideAmber,
    primary: brightSideAmber,
    onPrimary: brightSideBlack,
    secondary: brightSideBlack,
    onSecondary: Colors.white,
    surface: Colors.white,
    onSurface: brightSideBlack,
  );
  return ThemeData(
    colorScheme: colorScheme,
    scaffoldBackgroundColor: Colors.white,
    appBarTheme: const AppBarTheme(
      backgroundColor: Colors.white,
      foregroundColor: brightSideBlack,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      toolbarHeight: 56,
      titleSpacing: 16,
      shape: Border(bottom: BorderSide(color: brightSideDivider)),
      titleTextStyle: TextStyle(
        color: brightSideBlack,
        fontSize: 17,
        height: 22 / 17,
        fontWeight: FontWeight.w700,
      ),
    ),
    floatingActionButtonTheme: const FloatingActionButtonThemeData(
      backgroundColor: Colors.white,
      foregroundColor: brightSideBlack,
      elevation: 4,
      focusElevation: 4,
      hoverElevation: 6,
      highlightElevation: 6,
      sizeConstraints: BoxConstraints.tightFor(width: 64, height: 64),
      shape: CircleBorder(side: BorderSide(color: brightSideBlack, width: 1.5)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: brightSideAmber,
        foregroundColor: brightSideBlack,
        minimumSize: const Size(0, 44),
        padding: const EdgeInsets.symmetric(horizontal: 22),
        shape: const StadiumBorder(),
        textStyle: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
      ),
    ),
    cardTheme: const CardThemeData(
      color: Colors.white,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(16)),
        side: BorderSide(color: brightSideCardBorder),
      ),
    ),
  );
}
