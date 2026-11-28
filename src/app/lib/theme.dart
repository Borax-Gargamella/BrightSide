import 'package:material_ui/material_ui.dart';

// Light theme: UI spec, light version, pages 4-8.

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

// Dark theme: UI spec, dark version, pages 3 and 7-10.

/// Amber of the dark theme: active tab, primary buttons, accents.
const Color brightSideDarkAmber = Color(0xFFF5A623);

/// Page background of the dark theme, also the text on amber.
const Color brightSideDarkBackground = Color(0xFF141517);

/// Surface of the cards in the dark theme.
const Color brightSideDarkSurface = Color(0xFF1C1E22);

/// Border of the cards in the dark theme.
const Color brightSideDarkCardBorder = Color(0xFF2D3036);

/// Dashed border of the empty-state cards in the dark theme.
const Color brightSideDarkDashedBorder = Color(0xFF353941);

/// Secondary text of the dark theme.
const Color brightSideDarkTextSecondary = Color(0xFF9CA3AF);

/// Inactive tabs and muted icons of the dark theme.
const Color brightSideDarkMuted = Color(0xFF71717A);

/// Line under the app bar in the dark theme.
const Color brightSideDarkDivider = Color(0xFF22252A);

/// Grey of the icon boxes in the dark theme.
const Color brightSideDarkIconBox = Color(0xFF25282E);

/// Warm tint behind the icon of the empty states in the dark theme.
const Color brightSideDarkAmberTint = Color(0xFF2A2419);

/// Background of the bottom navigation in the dark theme.
const Color brightSideDarkNavBackground = Color(0xFF181A1E);

/// Line above the bottom navigation in the dark theme.
const Color brightSideDarkNavBorder = Color(0xFF2A2D33);

/// BrightSide logo, used by the "Assistente" button.
const String brightSideLogoAsset = 'assets/images/brightside_logo.png';

/// BrightSide logo with the black ribbon turned white, for the dark theme.
const String brightSideLogoDarkAsset = 'assets/images/brightside_logo_dark.png';

/// Colours of the UI spec that [ColorScheme] has no slot for.
///
/// Read them with `BrightSideColors.of(context)`: the light and the dark
/// theme each carry their own values.
@immutable
class BrightSideColors extends ThemeExtension<BrightSideColors> {
  const BrightSideColors({
    required this.textPrimary,
    required this.textSecondary,
    required this.muted,
    required this.accentIcon,
    required this.iconBox,
    required this.emptyIconBox,
    required this.emptyIcon,
    required this.navBackground,
    required this.navBorder,
    required this.tabSelected,
    required this.tabUnselected,
  });

  /// Titles and main text.
  final Color textPrimary;

  /// Descriptions, labels, eyebrows.
  final Color textSecondary;

  /// Muted icons, such as the chevron of a navigation row.
  final Color muted;

  /// Icon inside the icon box of a navigation row.
  final Color accentIcon;

  /// Background of the icon box of a navigation row.
  final Color iconBox;

  /// Background of the icon at the top of an empty-state card.
  final Color emptyIconBox;

  /// Icon at the top of an empty-state card.
  final Color emptyIcon;

  /// Background of the bottom navigation.
  final Color navBackground;

  /// Line above the bottom navigation.
  final Color navBorder;

  /// Icon and label of the selected tab.
  final Color tabSelected;

  /// Icon and label of the other tabs.
  final Color tabUnselected;

  /// Values of the light theme.
  static const BrightSideColors light = BrightSideColors(
    textPrimary: brightSideBlack,
    textSecondary: brightSideTextSecondary,
    muted: brightSidePlaceholder,
    accentIcon: brightSideIcon,
    iconBox: brightSideIconBox,
    emptyIconBox: brightSideIconBox,
    emptyIcon: brightSideIcon,
    navBackground: brightSideNavBackground,
    navBorder: brightSideNavBorder,
    tabSelected: brightSideBlack,
    tabUnselected: brightSideIcon,
  );

  /// Values of the dark theme.
  static const BrightSideColors dark = BrightSideColors(
    textPrimary: Colors.white,
    textSecondary: brightSideDarkTextSecondary,
    muted: brightSideDarkMuted,
    accentIcon: brightSideDarkAmber,
    iconBox: brightSideDarkIconBox,
    emptyIconBox: brightSideDarkAmberTint,
    emptyIcon: brightSideDarkAmber,
    navBackground: brightSideDarkNavBackground,
    navBorder: brightSideDarkNavBorder,
    tabSelected: brightSideDarkAmber,
    tabUnselected: brightSideDarkMuted,
  );

  /// Colours of the theme around [context], the light ones if it has none.
  static BrightSideColors of(BuildContext context) =>
      Theme.of(context).extension<BrightSideColors>() ?? light;

  @override
  BrightSideColors copyWith({
    Color? textPrimary,
    Color? textSecondary,
    Color? muted,
    Color? accentIcon,
    Color? iconBox,
    Color? emptyIconBox,
    Color? emptyIcon,
    Color? navBackground,
    Color? navBorder,
    Color? tabSelected,
    Color? tabUnselected,
  }) {
    return BrightSideColors(
      textPrimary: textPrimary ?? this.textPrimary,
      textSecondary: textSecondary ?? this.textSecondary,
      muted: muted ?? this.muted,
      accentIcon: accentIcon ?? this.accentIcon,
      iconBox: iconBox ?? this.iconBox,
      emptyIconBox: emptyIconBox ?? this.emptyIconBox,
      emptyIcon: emptyIcon ?? this.emptyIcon,
      navBackground: navBackground ?? this.navBackground,
      navBorder: navBorder ?? this.navBorder,
      tabSelected: tabSelected ?? this.tabSelected,
      tabUnselected: tabUnselected ?? this.tabUnselected,
    );
  }

  @override
  BrightSideColors lerp(BrightSideColors? other, double t) {
    if (other == null) {
      return this;
    }
    Color mix(Color a, Color b) => Color.lerp(a, b, t)!;
    return BrightSideColors(
      textPrimary: mix(textPrimary, other.textPrimary),
      textSecondary: mix(textSecondary, other.textSecondary),
      muted: mix(muted, other.muted),
      accentIcon: mix(accentIcon, other.accentIcon),
      iconBox: mix(iconBox, other.iconBox),
      emptyIconBox: mix(emptyIconBox, other.emptyIconBox),
      emptyIcon: mix(emptyIcon, other.emptyIcon),
      navBackground: mix(navBackground, other.navBackground),
      navBorder: mix(navBorder, other.navBorder),
      tabSelected: mix(tabSelected, other.tabSelected),
      tabUnselected: mix(tabUnselected, other.tabUnselected),
    );
  }
}

/// Whether the theme around [context] is the dark one.
///
/// The dark UI spec changes some shapes too (tab bar, app bar, empty
/// states): the widgets use this to pick their layout.
bool isBrightSideDark(BuildContext context) =>
    Theme.of(context).brightness == Brightness.dark;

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
    extensions: const <ThemeExtension<dynamic>>[BrightSideColors.light],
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

/// Dark theme of the citizen app, built on the tokens of the dark UI spec.
ThemeData buildBrightSideDarkTheme() {
  final ColorScheme colorScheme = ColorScheme.fromSeed(
    seedColor: brightSideDarkAmber,
    brightness: Brightness.dark,
    primary: brightSideDarkAmber,
    onPrimary: brightSideDarkBackground,
    secondary: brightSideDarkAmber,
    onSecondary: brightSideDarkBackground,
    surface: brightSideDarkBackground,
    onSurface: Colors.white,
  );
  return ThemeData(
    brightness: Brightness.dark,
    colorScheme: colorScheme,
    scaffoldBackgroundColor: brightSideDarkBackground,
    extensions: const <ThemeExtension<dynamic>>[BrightSideColors.dark],
    appBarTheme: const AppBarTheme(
      backgroundColor: brightSideDarkBackground,
      foregroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      toolbarHeight: 60,
      titleSpacing: 16,
      shape: Border(bottom: BorderSide(color: brightSideDarkDivider)),
      titleTextStyle: TextStyle(
        color: Colors.white,
        fontSize: 18,
        height: 24 / 18,
        fontWeight: FontWeight.w700,
      ),
    ),
    // Assistant button: the light one with inverted contrast (PMs' choice),
    // a white ring around the page colour and a strong black shadow.
    floatingActionButtonTheme: const FloatingActionButtonThemeData(
      backgroundColor: brightSideDarkBackground,
      foregroundColor: Colors.white,
      elevation: 10,
      focusElevation: 10,
      hoverElevation: 12,
      highlightElevation: 14,
      sizeConstraints: BoxConstraints.tightFor(width: 64, height: 64),
      shape: CircleBorder(side: BorderSide(color: Colors.white, width: 1.5)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: brightSideDarkAmber,
        foregroundColor: brightSideDarkBackground,
        minimumSize: const Size(0, 46),
        padding: const EdgeInsets.symmetric(horizontal: 22),
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(12)),
        ),
        textStyle: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
      ),
    ),
    cardTheme: const CardThemeData(
      color: brightSideDarkSurface,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(16)),
        side: BorderSide(color: brightSideDarkCardBorder),
      ),
    ),
  );
}
