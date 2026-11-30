import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Future<void> pumpWebApp(WidgetTester tester) async {
  await tester.pumpWidget(
    WebApp(
      session: Session(token: 'test-token', role: 'MUNICIPALITY'),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('RF_GU_1 the web app has the BrightSide light and dark theme', (
    tester,
  ) async {
    await pumpWebApp(tester);

    final MaterialApp app = tester.widget(find.byType(MaterialApp));
    expect(app.themeMode, ThemeMode.system);
    expect(
      app.theme?.colorScheme.primary,
      buildBrightSideTheme().colorScheme.primary,
    );
    expect(
      app.darkTheme?.colorScheme.primary,
      buildBrightSideDarkTheme().colorScheme.primary,
    );
  });

  testWidgets(
    'RF_GU_1 after the login the page has the light BrightSide colours',
    (tester) async {
      await pumpWebApp(tester);

      final ThemeData theme = Theme.of(tester.element(find.byType(Scaffold)));
      expect(theme.extension<BrightSideColors>(), BrightSideColors.light);
      expect(theme.scaffoldBackgroundColor, Colors.white);
    },
  );

  testWidgets(
    'RF_GU_1 with a dark system the page has the dark BrightSide colours',
    (tester) async {
      tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
      addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);
      await pumpWebApp(tester);

      final ThemeData theme = Theme.of(tester.element(find.byType(Scaffold)));
      expect(theme.brightness, Brightness.dark);
      expect(theme.extension<BrightSideColors>(), BrightSideColors.dark);
      expect(
        theme.scaffoldBackgroundColor,
        buildBrightSideDarkTheme().scaffoldBackgroundColor,
      );
    },
  );
}
