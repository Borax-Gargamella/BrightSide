import 'package:brightside_app/citizen/empty_state_card.dart';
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

/// Colour of the rounded rectangle around a tab.
Color? tabPillColor(WidgetTester tester, String label) => tester
    .widget<Material>(
      find.ancestor(of: tab(label), matching: find.byType(Material)).first,
    )
    .color;

/// Sets the phone to dark mode for the current test.
void useDarkMode(WidgetTester tester) {
  tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
  addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);
}

/// Sizes of the main parts of the shell, with the "Immobili" tab open.
Future<List<Size>> shellSizes(WidgetTester tester) async {
  await tester.pumpWidget(const BrightSideApp());
  await tester.tap(tab('Immobili'));
  await tester.pumpAndSettle();
  return <Size>[
    tester.getSize(find.byType(AppBar)),
    tester.getSize(find.byKey(HomeShell.tabBarKey)),
    tester.getSize(find.byTooltip('Assistente')),
    tester.getSize(find.byType(EmptyStateCard)),
    tester.getSize(find.byType(Card)),
    tester.getSize(find.byType(FilledButton)),
  ];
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

  test('the dark theme has the same shapes as the light one', () {
    final ThemeData light = buildBrightSideTheme();
    final ThemeData dark = buildBrightSideDarkTheme();

    expect(dark.appBarTheme.toolbarHeight, light.appBarTheme.toolbarHeight);
    expect(
      dark.appBarTheme.titleTextStyle!.fontSize,
      light.appBarTheme.titleTextStyle!.fontSize,
    );
    expect(
      dark.floatingActionButtonTheme.elevation,
      light.floatingActionButtonTheme.elevation,
    );
    expect(
      dark.filledButtonTheme.style!.shape!.resolve(<WidgetState>{}),
      light.filledButtonTheme.style!.shape!.resolve(<WidgetState>{}),
    );
    expect(
      dark.filledButtonTheme.style!.minimumSize!.resolve(<WidgetState>{}),
      light.filledButtonTheme.style!.minimumSize!.resolve(<WidgetState>{}),
    );
  });

  testWidgets('the app follows the system dark mode', (
    WidgetTester tester,
  ) async {
    useDarkMode(tester);
    await tester.pumpWidget(const BrightSideApp());

    final BuildContext context = tester.element(find.byType(HomeShell));
    expect(Theme.of(context).brightness, Brightness.dark);
  });

  testWidgets('both themes show the logo before the page title', (
    WidgetTester tester,
  ) async {
    String appBarLogo() =>
        (tester.widget<Image>(find.byKey(HomeShell.appBarLogoKey)).image
                as AssetImage)
            .assetName;

    await tester.pumpWidget(const BrightSideApp());
    expect(appBarLogo(), brightSideLogoAsset);

    useDarkMode(tester);
    await tester.pumpAndSettle();
    expect(appBarLogo(), brightSideLogoDarkAsset);
  });

  testWidgets('dark mode keeps the layout of the light theme', (
    WidgetTester tester,
  ) async {
    final List<Size> light = await shellSizes(tester);

    useDarkMode(tester);
    final List<Size> dark = await shellSizes(tester);

    expect(dark, light);
  });

  testWidgets('in dark mode the selected tab is in the amber rectangle', (
    WidgetTester tester,
  ) async {
    useDarkMode(tester);
    await tester.pumpWidget(const BrightSideApp());

    await tester.tap(tab('Campagne'));
    await tester.pumpAndSettle();

    expect(tabPillColor(tester, 'Campagne'), brightSideDarkAmber);
    expect(tabLabelStyle(tester, 'Campagne').color, brightSideDarkBackground);
    for (final String other in <String>['Home', 'Immobili', 'Profilo']) {
      expect(
        tabPillColor(tester, other),
        Colors.transparent,
        reason: 'tab $other',
      );
      expect(
        tabLabelStyle(tester, other).color,
        brightSideDarkMuted,
        reason: 'tab $other',
      );
    }
  });

  testWidgets('in dark mode every button still gives its feedback', (
    WidgetTester tester,
  ) async {
    useDarkMode(tester);
    await tester.pumpWidget(const BrightSideApp());

    await tester.tap(find.byTooltip('Assistente'));
    await tester.pump();
    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);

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
    expect(
      find.descendant(
        of: find.byType(AppBar),
        matching: find.text('Gestione Immobile'),
      ),
      findsOneWidget,
    );

    await tester.tap(tab('Profilo'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Modifica dati personali'));
    await tester.pump();
    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);
  });
}
