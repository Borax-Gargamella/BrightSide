import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  for (final Size size in <Size>[const Size(390, 844), const Size(1440, 900)]) {
    testWidgets('RF_GU_4 goodbye page and its Accedi button (${size.width})', (
      tester,
    ) async {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      var opened = 0;
      await tester.pumpWidget(
        MaterialApp(home: GoodbyeView(onLogin: () => opened++)),
      );

      expect(find.text('Arrivederci!'), findsOneWidget);
      expect(
        find.text('Ti sei disconnesso con successo.\nA presto!'),
        findsOneWidget,
      );
      final Finder button = find.widgetWithText(FilledButton, 'Accedi');
      expect(button, findsOneWidget);
      // At the bottom, in the centre.
      expect(tester.getCenter(button).dx, size.width / 2);
      expect(tester.getCenter(button).dy, greaterThan(size.height * 0.75));

      await tester.tap(button);
      expect(opened, 1);
    });
  }

  testWidgets(
    'RF_GU_4 on the phone the Accedi button is 24 px from the bottom',
    (tester) async {
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(MaterialApp(home: GoodbyeView(onLogin: () {})));

      // No space is kept for the "Assistente" button, absent before the login.
      final Finder button = find.widgetWithText(FilledButton, 'Accedi');
      expect(tester.getBottomLeft(button).dy, 844 - 24);
    },
  );

  testWidgets('RF_GU_4 logout button shows progress, then runs once', (
    tester,
  ) async {
    final Completer<void> done = Completer<void>();
    var calls = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: LogoutButton(
            onLogout: () {
              calls++;
              return done.future;
            },
          ),
        ),
      ),
    );

    await tester.tap(find.text(LogoutButton.label));
    await tester.pump();

    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    expect(
      tester.widget<OutlinedButton>(find.byType(OutlinedButton)).onPressed,
      isNull,
    );

    done.complete();
    await tester.pumpAndSettle();
    expect(find.text(LogoutButton.label), findsOneWidget);
    expect(calls, 1);
  });

  testWidgets('RF_GU_4 logout button is an amber outline pill', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(body: LogoutButton(onLogout: () async {})),
      ),
    );

    final ButtonStyle style = tester
        .widget<OutlinedButton>(find.byType(OutlinedButton))
        .style!;
    expect(style.side!.resolve(<WidgetState>{})!.color, brightSideAmber);
    expect(style.side!.resolve(<WidgetState>{})!.width, 2);
    expect(style.shape!.resolve(<WidgetState>{}), const StadiumBorder());
  });
}
