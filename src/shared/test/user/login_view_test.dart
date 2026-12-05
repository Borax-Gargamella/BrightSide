import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_user_gui.dart';

/// Phone size of the app UI spec and desktop size of the web UI spec.
const Size phone = Size(390, 844);
const Size desktop = Size(1440, 900);

Future<int> pumpLogin(
  WidgetTester tester,
  FakeUserGui gui, {
  Size size = phone,
  Set<String> allowedRoles = const <String>{'CITIZEN'},
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  var logins = 0;
  await tester.pumpWidget(
    MaterialApp(
      home: LoginView(
        allowedRoles: allowedRoles,
        userGui: gui,
        onLogin: () => logins++,
      ),
    ),
  );
  return logins;
}

Future<void> fillIn(
  WidgetTester tester, {
  String email = 'giulia@example.com',
  String password = 'BrightSide2026',
}) async {
  await tester.enterText(find.byKey(LoginView.emailFieldKey), email);
  await tester.enterText(find.byKey(LoginView.passwordFieldKey), password);
}

Future<void> submit(WidgetTester tester) async {
  await tester.tap(find.byKey(LoginView.submitKey));
  await tester.pump();
}

void main() {
  for (final Size size in <Size>[phone, desktop]) {
    final String layout = size == phone ? 'phone' : 'desktop';

    testWidgets('RF_GU_1 success calls onLogin ($layout)', (tester) async {
      final FakeUserGui gui = FakeUserGui();
      var loggedIn = 0;
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        MaterialApp(
          home: LoginView(
            allowedRoles: const <String>{'CITIZEN'},
            userGui: gui,
            onLogin: () => loggedIn++,
          ),
        ),
      );

      expect(find.text(LoginView.title), findsOneWidget);
      await fillIn(tester, email: '  giulia@example.com ');
      await submit(tester);
      await tester.pumpAndSettle();

      expect(gui.logins, <(String, String)>[
        ('giulia@example.com', 'BrightSide2026'),
      ]);
      expect(loggedIn, 1);
      expect(gui.logouts, 0);
    });

    testWidgets('RF_GU_1 wrong credentials show the API message ($layout)', (
      tester,
    ) async {
      final FakeUserGui gui = FakeUserGui()
        ..error = const ApiException('UNAUTHORIZED', 'Credenziali non valide');
      await pumpLogin(tester, gui, size: size);

      await fillIn(tester, password: 'wrong');
      await submit(tester);
      await tester.pumpAndSettle();

      expect(find.text('Credenziali non valide'), findsOneWidget);
      expect(
        tester.widget<FilledButton>(find.byKey(LoginView.submitKey)).onPressed,
        isNotNull,
      );
    });

    testWidgets('RF_GU_1 role not allowed is refused and logged out '
        '($layout)', (tester) async {
      final FakeUserGui gui = FakeUserGui()..role = 'MUNICIPALITY';
      var loggedIn = 0;
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        MaterialApp(
          home: LoginView(
            allowedRoles: const <String>{'CITIZEN'},
            userGui: gui,
            onLogin: () => loggedIn++,
          ),
        ),
      );

      await fillIn(tester);
      await submit(tester);
      await tester.pumpAndSettle();

      expect(find.text(LoginView.roleNotAllowedMessage), findsOneWidget);
      expect(gui.logouts, 1);
      expect(loggedIn, 0);
    });

    testWidgets('RF_GU_1 empty fields are highlighted and not sent '
        '($layout)', (tester) async {
      final FakeUserGui gui = FakeUserGui();
      await pumpLogin(tester, gui, size: size);

      await submit(tester);

      expect(find.text(LoginView.requiredFieldMessage), findsNWidgets(2));
      expect(gui.logins, isEmpty);

      await tester.enterText(
        find.byKey(LoginView.emailFieldKey),
        'giulia@example.com',
      );
      await submit(tester);

      expect(find.text(LoginView.requiredFieldMessage), findsOneWidget);
      expect(gui.logins, isEmpty);
    });
  }

  testWidgets('RF_GU_1 the button shows the loading state while waiting', (
    tester,
  ) async {
    final FakeUserGui gui = FakeUserGui()..pending = Completer<void>();
    await pumpLogin(tester, gui);

    await fillIn(tester);
    await submit(tester);

    final FilledButton button = tester.widget<FilledButton>(
      find.byKey(LoginView.submitKey),
    );
    expect(button.onPressed, isNull);
    expect(
      find.descendant(
        of: find.byKey(LoginView.submitKey),
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );

    gui.pending!.complete();
    await tester.pumpAndSettle();
    expect(find.text(LoginView.submitLabel), findsOneWidget);
  });

  testWidgets('RF_GU_1 any other error stops the loading state and shows '
      'the system error', (tester) async {
    final FakeUserGui gui = FakeUserGui()
      ..otherError = StateError('device storage not available');
    var logins = 0;
    tester.view.physicalSize = phone;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        home: LoginView(
          allowedRoles: const <String>{'CITIZEN'},
          userGui: gui,
          onLogin: () => logins++,
        ),
      ),
    );

    await fillIn(tester);
    await submit(tester);
    await tester.pumpAndSettle();

    final FilledButton button = tester.widget<FilledButton>(
      find.byKey(LoginView.submitKey),
    );
    expect(button.onPressed, isNotNull);
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(find.text(ApiClient.systemErrorMessage), findsOneWidget);
    expect(logins, 0);
  });

  testWidgets('RF_GU_1 invalid fields from the API are highlighted', (
    tester,
  ) async {
    final FakeUserGui gui = FakeUserGui()
      ..error = const ApiException('INVALID_DATA', 'Dati non validi', <String>[
        'password',
      ]);
    await pumpLogin(tester, gui);

    await fillIn(tester);
    await submit(tester);
    await tester.pumpAndSettle();

    final TextField password = tester.widget<TextField>(
      find.byKey(LoginView.passwordFieldKey),
    );
    final TextField email = tester.widget<TextField>(
      find.byKey(LoginView.emailFieldKey),
    );
    expect(password.decoration!.errorText, 'Dati non validi');
    expect(email.decoration!.errorText, isNull);
  });

  testWidgets('RF_GU_1 phone layout follows the app UI spec', (tester) async {
    await pumpLogin(tester, FakeUserGui());

    // Labels above the fields, no placeholders (UI spec updated 30/11/2026).
    for (final (String label, ValueKey<String> key)
        in <(String, ValueKey<String>)>[
          (LoginView.emailLabel, LoginView.emailFieldKey),
          (LoginView.passwordLabel, LoginView.passwordFieldKey),
        ]) {
      expect(find.text(label), findsOneWidget);
      expect(
        tester.widget<TextField>(find.byKey(key)).decoration!.hintText,
        isNull,
      );
      expect(
        tester.getBottomLeft(find.text(label)).dy,
        lessThanOrEqualTo(tester.getTopLeft(find.byKey(key)).dy),
        reason: '$label above its field',
      );
    }
    // "Password dimenticata?" under the password, at its right edge.
    final Rect password = tester.getRect(
      find.byKey(LoginView.passwordFieldKey),
    );
    final Rect forgot = tester.getRect(
      find.text(LoginView.forgotPasswordLabel),
    );
    expect(forgot.top, greaterThanOrEqualTo(password.bottom));
    expect(
      forgot.top,
      lessThan(tester.getRect(find.byKey(LoginView.submitKey)).top),
    );
    expect(forgot.right, closeTo(password.right, 1));
    expect(find.byTooltip(LoginView.showPasswordLabel), findsOneWidget);
    expect(find.text('Non hai un account? '), findsOneWidget);
    expect(tester.getSize(find.byKey(LoginView.submitKey)).height, 48);
    // No "Assistente" button before the login.
    expect(find.byType(FloatingActionButton), findsNothing);
  });

  testWidgets('RF_GU_1 desktop layout follows the web UI spec', (tester) async {
    await pumpLogin(tester, FakeUserGui(), size: desktop);

    expect(
      tester
          .widget<TextField>(find.byKey(LoginView.emailFieldKey))
          .decoration!
          .hintText,
      isNull,
    );
    expect(find.text(LoginView.emailLabel), findsOneWidget);
    expect(find.text('Non hai un account?  '), findsOneWidget);
    expect(tester.getSize(find.byKey(LoginView.submitKey)).height, 68);
    expect(tester.getSize(find.byKey(LoginView.submitKey)).width, 516);
    // Logo and title on the left half, form on the right half.
    expect(tester.getCenter(find.text(LoginView.title)).dx, lessThan(720));
    expect(
      tester.getCenter(find.byKey(LoginView.emailFieldKey)).dx,
      greaterThan(720),
    );
  });

  for (final Size size in <Size>[phone, desktop]) {
    testWidgets('RF_GU_1 the eye button shows and hides the password '
        '(${size == phone ? 'phone' : 'desktop'})', (tester) async {
      await pumpLogin(tester, FakeUserGui(), size: size);
      bool hidden() => tester
          .widget<TextField>(find.byKey(LoginView.passwordFieldKey))
          .obscureText;

      expect(hidden(), isTrue);
      await tester.tap(find.byTooltip(LoginView.showPasswordLabel));
      await tester.pump();
      expect(hidden(), isFalse);
      await tester.tap(find.byTooltip(LoginView.hidePasswordLabel));
      await tester.pump();
      expect(hidden(), isTrue);
    });
  }

  testWidgets('RF_GU_1 the two links say "In arrivo"', (tester) async {
    await pumpLogin(tester, FakeUserGui());

    for (final String link in <String>[
      LoginView.forgotPasswordLabel,
      LoginView.registerLabel,
    ]) {
      await tester.tap(find.text(link));
      await tester.pump();
      expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);
    }
  });

  testWidgets('RF_GCI_12 "Registrati" calls onRegister when given', (
    tester,
  ) async {
    var registrations = 0;
    tester.view.physicalSize = phone;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        home: LoginView(
          allowedRoles: const <String>{'CITIZEN'},
          userGui: FakeUserGui(),
          onLogin: () {},
          onRegister: () => registrations++,
        ),
      ),
    );

    await tester.tap(find.text(LoginView.registerLabel));
    await tester.pump();

    expect(registrations, 1);
    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsNothing);
  });

  testWidgets('RF_GU_1 the page uses the colours of the app', (tester) async {
    await pumpLogin(tester, FakeUserGui(), size: desktop);

    final FilledButton button = tester.widget<FilledButton>(
      find.byKey(LoginView.submitKey),
    );
    expect(
      button.style!.backgroundColor!.resolve(<WidgetState>{}),
      brightSideAmber,
    );

    tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
    addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);
    await tester.pumpAndSettle();
    final FilledButton dark = tester.widget<FilledButton>(
      find.byKey(LoginView.submitKey),
    );
    expect(
      dark.style!.backgroundColor!.resolve(<WidgetState>{}),
      brightSideDarkAmber,
    );
  });
}
