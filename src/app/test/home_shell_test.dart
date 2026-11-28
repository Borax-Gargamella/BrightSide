import 'package:brightside_app/main.dart';
import 'package:brightside_app/routes.dart';
import 'package:brightside_app/theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Title shown in the app bar.
Finder appBarTitle(String title) =>
    find.descendant(of: find.byType(AppBar), matching: find.text(title));

void main() {
  testWidgets('shows the three tabs and the assistant button', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const BrightSideApp());

    final Finder navigation = find.byType(NavigationBar);
    for (final String label in <String>[
      'I miei immobili',
      'Campagne',
      'Profilo',
    ]) {
      expect(
        find.descendant(of: navigation, matching: find.text(label)),
        findsOneWidget,
      );
    }
    expect(find.widgetWithText(FloatingActionButton, 'Assistente'), findsOne);
    expect(appBarTitle('I miei immobili'), findsOneWidget);
  });

  testWidgets('tapping a tab opens its page and keeps the assistant button', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const BrightSideApp());
    final Finder navigation = find.byType(NavigationBar);

    for (final String label in <String>[
      'Campagne',
      'Profilo',
      'I miei immobili',
    ]) {
      await tester.tap(
        find.descendant(of: navigation, matching: find.text(label)),
      );
      await tester.pumpAndSettle();

      expect(appBarTitle(label), findsOneWidget);
      expect(
        tester.widget<NavigationBar>(navigation).selectedIndex,
        <String>['I miei immobili', 'Campagne', 'Profilo'].indexOf(label),
      );
      expect(find.widgetWithText(FloatingActionButton, 'Assistente'), findsOne);
    }
  });

  testWidgets('the assistant button shows "In arrivo"', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const BrightSideApp());

    await tester.tap(find.widgetWithText(FloatingActionButton, 'Assistente'));
    await tester.pump();

    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);
  });

  testWidgets('each tab route opens the shell on its tab', (
    WidgetTester tester,
  ) async {
    final Map<String, String> titles = <String, String>{
      Routes.myProperties: 'I miei immobili',
      Routes.campaigns: 'Campagne',
      Routes.profile: 'Profilo',
    };
    await tester.pumpWidget(const BrightSideApp());
    final NavigatorState navigator = tester.state(find.byType(Navigator));

    for (final MapEntry<String, String> entry in titles.entries) {
      navigator.pushNamed(entry.key);
      await tester.pumpAndSettle();

      expect(appBarTitle(entry.value), findsOneWidget);
      expect(find.widgetWithText(FloatingActionButton, 'Assistente'), findsOne);

      navigator.pop();
      await tester.pumpAndSettle();
    }
  });

  test('the theme uses the colours of the logo', () {
    final ThemeData theme = buildBrightSideTheme();

    expect(theme.colorScheme.primary, brightSideAmber);
    expect(theme.colorScheme.secondary, brightSideBlack);
  });
}
