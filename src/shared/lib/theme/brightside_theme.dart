/// Colours, shapes and logo of the BrightSide UI spec (the citizen app's
/// mockup), shared by the app and by the login pages of the web app.
library;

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

// Dark theme: the light layout with the colours of the dark UI spec.

/// Amber of the dark theme: active tab, primary buttons, accents.
const Color brightSideDarkAmber = Color(0xFFF5A623);

/// Page background of the dark theme, also the text on amber.
const Color brightSideDarkBackground = Color(0xFF141517);

/// Surface of the cards in the dark theme.
const Color brightSideDarkSurface = Color(0xFF1C1E22);

/// Border of the cards in the dark theme.
const Color brightSideDarkCardBorder = Color(0xFF2D3036);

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

/// BrightSide logo, used by the "Assistente" button. It is an asset of this
/// package, so the path starts with `packages/brightside_core/`.
const String brightSideLogoAsset =
    'packages/brightside_core/assets/images/brightside_logo.png';

/// BrightSide logo with the black ribbon turned white, for the dark theme.
const String brightSideLogoDarkAsset =
    'packages/brightside_core/assets/images/brightside_logo_dark.png';

/// Colours of the UI spec that [ColorScheme] has no slot for.
///
/// The light and the dark theme share every shape and size: only these
/// values change. Read them with `BrightSideColors.of(context)`.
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
    required this.tabPill,
    required this.tabSelected,
    required this.tabUnselected,
    required this.tabLabelUnselected,
    required this.logoAsset,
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

  /// Rounded rectangle behind the selected tab.
  final Color tabPill;

  /// Icon and label of the selected tab, on [tabPill].
  final Color tabSelected;

  /// Icon of the other tabs.
  final Color tabUnselected;

  /// Label of the other tabs.
  final Color tabLabelUnselected;

  /// Logo of the "Assistente" button, readable on its background.
  final String logoAsset;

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
    tabPill: brightSideAmber,
    tabSelected: brightSideBlack,
    tabUnselected: brightSideIcon,
    tabLabelUnselected: brightSideBlack,
    logoAsset: brightSideLogoAsset,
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
    tabPill: brightSideDarkAmber,
    tabSelected: brightSideDarkBackground,
    tabUnselected: brightSideDarkMuted,
    tabLabelUnselected: brightSideDarkMuted,
    logoAsset: brightSideLogoDarkAsset,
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
    Color? tabPill,
    Color? tabSelected,
    Color? tabUnselected,
    Color? tabLabelUnselected,
    String? logoAsset,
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
      tabPill: tabPill ?? this.tabPill,
      tabSelected: tabSelected ?? this.tabSelected,
      tabUnselected: tabUnselected ?? this.tabUnselected,
      tabLabelUnselected: tabLabelUnselected ?? this.tabLabelUnselected,
      logoAsset: logoAsset ?? this.logoAsset,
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
      tabPill: mix(tabPill, other.tabPill),
      tabSelected: mix(tabSelected, other.tabSelected),
      tabUnselected: mix(tabUnselected, other.tabUnselected),
      tabLabelUnselected: mix(tabLabelUnselected, other.tabLabelUnselected),
      // An image cannot be blended: switch halfway through the animation.
      logoAsset: t < 0.5 ? logoAsset : other.logoAsset,
    );
  }
}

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
  return _buildTheme(
    colorScheme: colorScheme,
    colors: BrightSideColors.light,
    background: Colors.white,
    divider: brightSideDivider,
    fabRing: brightSideBlack,
    cardSurface: Colors.white,
    cardBorder: brightSideCardBorder,
  );
}

/// Dark theme of the citizen app: the light theme with the colours of the
/// dark UI spec. Shapes and sizes do not change.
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
  return _buildTheme(
    colorScheme: colorScheme,
    colors: BrightSideColors.dark,
    background: brightSideDarkBackground,
    divider: brightSideDarkDivider,
    fabRing: Colors.white,
    cardSurface: brightSideDarkSurface,
    cardBorder: brightSideDarkCardBorder,
  );
}

/// The light or the dark theme of the UI spec, for [brightness].
///
/// The login pages wrap themselves in it with the system brightness, so that
/// they have the colours of the app also in the web app (issue #12).
ThemeData brightSideThemeFor(Brightness brightness) =>
    brightness == Brightness.dark
    ? buildBrightSideDarkTheme()
    : buildBrightSideTheme();

/// Shapes and sizes of the UI spec, the same in the light and the dark theme.
ThemeData _buildTheme({
  required ColorScheme colorScheme,
  required BrightSideColors colors,
  required Color background,
  required Color divider,
  required Color fabRing,
  required Color cardSurface,
  required Color cardBorder,
}) {
  return ThemeData(
    brightness: colorScheme.brightness,
    colorScheme: colorScheme,
    scaffoldBackgroundColor: background,
    extensions: <ThemeExtension<dynamic>>[colors],
    appBarTheme: AppBarTheme(
      backgroundColor: background,
      foregroundColor: colors.textPrimary,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      toolbarHeight: 56,
      titleSpacing: 16,
      shape: Border(bottom: BorderSide(color: divider)),
      titleTextStyle: TextStyle(
        color: colors.textPrimary,
        fontSize: 17,
        height: 22 / 17,
        fontWeight: FontWeight.w700,
      ),
    ),
    floatingActionButtonTheme: FloatingActionButtonThemeData(
      backgroundColor: background,
      foregroundColor: colors.textPrimary,
      elevation: 4,
      focusElevation: 4,
      hoverElevation: 6,
      highlightElevation: 6,
      sizeConstraints: const BoxConstraints.tightFor(width: 64, height: 64),
      shape: CircleBorder(side: BorderSide(color: fabRing, width: 1.5)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: colorScheme.primary,
        foregroundColor: colorScheme.onPrimary,
        minimumSize: const Size(0, 44),
        padding: const EdgeInsets.symmetric(horizontal: 22),
        shape: const StadiumBorder(),
        textStyle: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
      ),
    ),
    cardTheme: CardThemeData(
      color: cardSurface,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: const BorderRadius.all(Radius.circular(16)),
        side: BorderSide(color: cardBorder),
      ),
    ),
  );
}
