import 'package:brightside_app/home_shell.dart';
import 'package:brightside_app/main.dart';
import 'package:brightside_app/theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Label of a tab in the bottom navigation.
Finder tab(String label) => find.descendant(
  of: find.byKey(HomeShell.tabBarKey),
  matching: find.text(label),
);

/// Text style of a tab label.
TextStyle tabLabelStyle(WidgetTester tester, String label) =>
    tester.widget<Text>(tab(label)).style!;

/// Sets the phone to dark mode for the current test.
void useDarkMode(WidgetTester tester) {
  tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
  addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);
}

void main() {
  test('the dark theme uses the colours of the dark UI spec', () {
    final ThemeData theme = buildBrightSideDarkTheme();

    expect(theme.brightness, Brightness.dark);
    expect(theme.colorScheme.primary, brightSideDarkAmber);
    expect(theme.colorScheme.onPrimary, brightSideDarkBackground);
    expect(theme.scaffoldBackgroundColor, brightSideDarkBackground);
    expect(theme.extension<BrightSideColors>(), BrightSideColors.dark);
  });

  test('the light theme carries the light colours', () {
    expect(
      buildBrightSideTheme().extension<BrightSideColors>(),
      BrightSideColors.light,
    );
  });

  testWidgets('the app follows the system dark mode', (
    WidgetTester tester,
  ) async {
    useDarkMode(tester);
    await tester.pumpWidget(const BrightSideApp());

    final BuildContext context = tester.element(find.byType(HomeShell));
    expect(Theme.of(context).brightness, Brightness.dark);
    expect(find.byKey(HomeShell.appBarLogoKey), findsOneWidget);
  });

  testWidgets('the light app bar has no logo', (WidgetTester tester) async {
    await tester.pumpWidget(const BrightSideApp());

    expect(find.byKey(HomeShell.appBarLogoKey), findsNothing);
  });

  testWidgets('in dark mode the selected tab is amber, the others grey', (
    WidgetTester tester,
  ) async {
    useDarkMode(tester);
    await tester.pumpWidget(const BrightSideApp());

    await tester.tap(tab('Campagne'));
    await tester.pumpAndSettle();

    expect(tabLabelStyle(tester, 'Campagne').color, brightSideDarkAmber);
    for (final String other in <String>['Home', 'Immobili', 'Profilo']) {
      expect(
        tabLabelStyle(tester, other).color,
        brightSideDarkMuted,
        reason: 'tab $other',
      );
    }
  });

  testWidgets('in dark mode every button still shows "In arrivo"', (
    WidgetTester tester,
  ) async {
    useDarkMode(tester);
    await tester.pumpWidget(const BrightSideApp());

    await tester.tap(find.byTooltip('Assistente'));
    await tester.pump();
    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);

    final Map<String, String> buttons = <String, String>{
      'Immobili': '+ Aggiungi il tuo primo immobile',
      'Campagne': 'Prepara la tua scheda energetica',
    };
    for (final MapEntry<String, String> entry in buttons.entries) {
      await tester.tap(tab(entry.key));
      await tester.pumpAndSettle();

      await tester.tap(find.widgetWithText(FilledButton, entry.value));
      await tester.pump();

      expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);
    }

    await tester.tap(tab('Profilo'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Modifica dati personali'));
    await tester.pump();
    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);
  });
}
