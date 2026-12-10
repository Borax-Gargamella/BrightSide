import 'package:brightside_app/home_shell.dart';
import 'package:brightside_app/main.dart';
import 'package:brightside_app/routes.dart';
import 'package:brightside_app/theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Tab labels, in display order (UI spec, bottom navigation).
const List<String> tabLabels = <String>[
  'Home',
  'Immobili',
  'Campagne',
  'Profilo',
];

/// App bar title of each tab's page.
const Map<String, String> pageTitles = <String, String>{
  'Home': 'Home',
  'Immobili': 'Gestione Immobile',
  'Campagne': 'Campagne',
  'Profilo': 'Profilo',
};

/// Title shown in the app bar.
Finder appBarTitle(String title) =>
    find.descendant(of: find.byType(AppBar), matching: find.text(title));

/// Label of a tab in the bottom navigation.
Finder tab(String label) => find.descendant(
  of: find.byKey(HomeShell.tabBarKey),
  matching: find.text(label),
);

/// "Assistente" button, found by its tooltip.
Finder assistantButton() => find.byTooltip('Assistente');

/// Checks that only [label] is marked as the selected tab.
void expectSelectedTab(WidgetTester tester, String label) {
  for (final String other in tabLabels) {
    expect(
      tester.getSemantics(tab(other)),
      isSemantics(isButton: true, isSelected: other == label),
      reason: 'tab $other',
    );
  }
}

void main() {
  testWidgets('shows the four tabs and the assistant button', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const BrightSideApp());

    for (final String label in tabLabels) {
      expect(tab(label), findsOneWidget);
    }
    expect(assistantButton(), findsOneWidget);
    expect(appBarTitle('Home'), findsOneWidget);
    expectSelectedTab(tester, 'Home');
  });

  testWidgets('tapping a tab opens its page and keeps the assistant button', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const BrightSideApp());

    for (final String label in <String>[
      'Immobili',
      'Campagne',
      'Profilo',
      'Home',
    ]) {
      await tester.tap(tab(label));
      await tester.pumpAndSettle();

      expect(appBarTitle(pageTitles[label]!), findsOneWidget);
      expectSelectedTab(tester, label);
      expect(assistantButton(), findsOneWidget);
    }
  });

  testWidgets('the assistant button shows "In arrivo"', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const BrightSideApp());

    await tester.tap(assistantButton());
    await tester.pump();

    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);
  });

  testWidgets('the empty pages show their card and button', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const BrightSideApp());

    await tester.tap(tab('Immobili'));
    await tester.pumpAndSettle();
    await tester.tap(
      find.widgetWithText(FilledButton, '+ Aggiungi il tuo primo immobile'),
    );
    await tester.pump();
    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);

    // Issue #48 (UC_GCI_15): the energy sheet starts from "I miei immobili".
    await tester.tap(tab('Campagne'));
    await tester.pumpAndSettle();
    await tester.tap(
      find.widgetWithText(FilledButton, 'Prepara la tua scheda energetica'),
    );
    await tester.pumpAndSettle();
    expect(appBarTitle('Gestione Immobile'), findsOneWidget);
    expectSelectedTab(tester, 'Immobili');
  });

  testWidgets('each tab route opens the shell on its tab', (
    WidgetTester tester,
  ) async {
    final Map<String, String> titles = <String, String>{
      Routes.myProperties: 'Gestione Immobile',
      Routes.campaigns: 'Campagne',
      Routes.profile: 'Profilo',
    };
    await tester.pumpWidget(const BrightSideApp());
    final NavigatorState navigator = tester.state(find.byType(Navigator));

    for (final MapEntry<String, String> entry in titles.entries) {
      navigator.pushNamed(entry.key);
      await tester.pumpAndSettle();

      expect(appBarTitle(entry.value), findsOneWidget);
      expect(assistantButton(), findsOneWidget);

      navigator.pop();
      await tester.pumpAndSettle();
    }
  });

  test('the theme uses the colours of the UI spec', () {
    final ThemeData theme = buildBrightSideTheme();

    expect(theme.colorScheme.primary, brightSideAmber);
    expect(theme.colorScheme.secondary, brightSideBlack);
    expect(theme.scaffoldBackgroundColor, Colors.white);
  });

  test('the theme colours have the values written in the UI spec', () {
    // Literal values from the PMs' UI spec, not the constants of theme.dart, so a
    // wrong constant cannot pass by comparing it with itself. Spec:
    // UIXFORLLM/mobile_mockup.md, THEME TOKENS (issue #12 realigned the theme to
    // it): --accent (line 47), --text-primary (43), --bg (33),
    // --text-secondary (44), --border-card (38), --border-divider (37). The
    // navigation background has no token there and keeps its value.
    final ThemeData light = buildBrightSideTheme();
    expect(light.colorScheme.primary, const Color(0xFFF4AF25));
    expect(light.colorScheme.onSurface, const Color(0xFF17171A));
    expect(light.scaffoldBackgroundColor, const Color(0xFFFFFFFF));
    expect(brightSideTextSecondary, const Color(0xFF5C5C5E));
    expect(brightSideNavBackground, const Color(0xFFF2F2F7));
    expect(brightSideCardBorder, const Color(0xFF4C4C4C));
    expect(brightSideDivider, const Color(0xFFA3A3A4));

    // Dark spec: --accent (line 47), --text-on-accent (46), --bg (33).
    final ThemeData dark = buildBrightSideDarkTheme();
    expect(dark.colorScheme.primary, const Color(0xFFF4AF25));
    expect(dark.colorScheme.onPrimary, const Color(0xFF17171A));
    expect(dark.scaffoldBackgroundColor, const Color(0xFF17171A));
  });
}
