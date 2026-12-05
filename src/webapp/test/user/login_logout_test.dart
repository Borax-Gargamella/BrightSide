import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/shell/app_shell.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/fake_municipality_gui.dart';

/// [UserGUI] without a backend: [login] returns [role] and fills the session,
/// [logout] clears it.
class FakeUserGui extends UserGUI {
  FakeUserGui(Session session)
    : super(ApiClient(baseUrl: 'http://localhost'), session);

  String role = 'MUNICIPALITY';
  int logouts = 0;

  @override
  Future<String> login(String username, String password) async {
    session
      ..token = 'token'
      ..role = role;
    return role;
  }

  @override
  Future<void> logout() async {
    logouts++;
    session
      ..token = null
      ..role = null;
  }
}

Finder logoutButton() => find.widgetWithText(OutlinedButton, 'Esci');

Future<FakeUserGui> pumpWebApp(WidgetTester tester, Session session) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final FakeUserGui gui = FakeUserGui(session);
  await tester.pumpWidget(
    WebApp(
      session: session,
      userGui: gui,
      municipalityGui: FakeMunicipalityGui(),
    ),
  );
  await tester.pumpAndSettle();
  return gui;
}

Future<void> logIn(WidgetTester tester) async {
  await tester.enterText(
    find.byKey(LoginView.emailFieldKey),
    'comune.cicciano@example.com',
  );
  await tester.enterText(
    find.byKey(LoginView.passwordFieldKey),
    'BrightSide2026',
  );
  await tester.tap(find.byKey(LoginView.submitKey));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('RF_GU_1 nobody logged in: the web app opens on the login page', (
    tester,
  ) async {
    await pumpWebApp(tester, Session());

    expect(find.byType(LoginView), findsOneWidget);
    expect(find.byType(AppShell), findsNothing);
    // Desktop layout of the web UI spec: labels above the fields.
    expect(find.text(LoginView.emailLabel), findsOneWidget);
  });

  testWidgets('RF_GU_1 a municipality logs in and sees its first page', (
    tester,
  ) async {
    await pumpWebApp(tester, Session());

    await logIn(tester);

    expect(find.byType(AppShell), findsOneWidget);
    expect(find.text('Gestione Campagne'), findsNWidgets(2));
    final NavigatorState navigator = tester.state(find.byType(Navigator));
    expect(navigator.canPop(), isFalse);
  });

  testWidgets('RF_GU_1 a citizen account cannot use the web app', (
    tester,
  ) async {
    final Session session = Session();
    final FakeUserGui gui = FakeUserGui(session)..role = 'CITIZEN';
    tester.view.physicalSize = const Size(1440, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(WebApp(session: session, userGui: gui));
    await tester.pumpAndSettle();

    await logIn(tester);

    expect(find.text(LoginView.roleNotAllowedMessage), findsOneWidget);
    expect(find.byType(AppShell), findsNothing);
    expect(gui.logouts, 1);
  });

  testWidgets('RF_GU_4 "Esci" is at the top right of the shell', (
    tester,
  ) async {
    await pumpWebApp(tester, Session(token: 't', role: 'REGION'));

    expect(
      find.descendant(of: find.byType(AppBar), matching: logoutButton()),
      findsOneWidget,
    );
    final Rect button = tester.getRect(logoutButton());
    expect(button.right, 1440 - 32);
  });

  testWidgets('RF_GU_4 "Esci" logs out, shows "Arrivederci!", then "Accedi" '
      'opens the login', (tester) async {
    final FakeUserGui gui = await pumpWebApp(
      tester,
      Session(token: 't', role: 'ADMIN'),
    );

    await tester.tap(logoutButton());
    await tester.pumpAndSettle();

    expect(gui.logouts, 1);
    expect(find.text('Arrivederci!'), findsOneWidget);
    expect(find.byType(AppShell), findsNothing);

    await tester.tap(find.widgetWithText(FilledButton, 'Accedi'));
    await tester.pumpAndSettle();

    expect(find.byType(LoginView), findsOneWidget);
    final NavigatorState navigator = tester.state(find.byType(Navigator));
    expect(navigator.canPop(), isFalse);
  });

  testWidgets('RF_GU_1 a page asked without login opens the login page', (
    tester,
  ) async {
    await pumpWebApp(tester, Session());
    final NavigatorState navigator = tester.state(find.byType(Navigator));

    navigator.pushNamed('/region/installers');
    await tester.pumpAndSettle();

    expect(find.byType(AppShell), findsNothing);
    expect(find.byType(LoginView), findsWidgets);
  });
}
