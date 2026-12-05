import 'package:brightside_app/home_shell.dart';
import 'package:brightside_app/main.dart';
import 'package:brightside_app/user/profile_view.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// [UserGUI] without a backend: [login] returns [role] and fills the session,
/// [logout] clears it.
class FakeUserGui extends UserGUI {
  FakeUserGui({String? token})
    : super(
        ApiClient(baseUrl: 'http://localhost'),
        Session(token: token, role: token == null ? null : 'CITIZEN'),
      );

  String role = 'CITIZEN';
  int logouts = 0;

  /// Error thrown by [me] instead of returning Giulia's profile.
  ApiException? meError;

  /// Number of calls to [me].
  int meCalls = 0;

  @override
  Future<UserProfile> me() async {
    meCalls++;
    final ApiException? error = meError;
    if (error != null) {
      throw error;
    }
    return const UserProfile(
      role: 'CITIZEN',
      userId: 1,
      firstName: 'Giulia',
      lastName: 'Esposito',
      email: 'giulia@example.com',
      iseeBand: 'LOWER_MIDDLE',
    );
  }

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

Finder tab(String label) => find.descendant(
  of: find.byKey(HomeShell.tabBarKey),
  matching: find.text(label),
);

Finder logoutButton() => find.byTooltip('Esci');

Finder identityCard() => find.byKey(ProfileView.identityCardKey);

Future<void> logIn(WidgetTester tester) async {
  await tester.enterText(
    find.byKey(LoginView.emailFieldKey),
    'giulia@example.com',
  );
  await tester.enterText(
    find.byKey(LoginView.passwordFieldKey),
    'BrightSide2026',
  );
  await tester.tap(find.byKey(LoginView.submitKey));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('RF_GU_1 nobody logged in: the app opens on the login page', (
    tester,
  ) async {
    await tester.pumpWidget(BrightSideApp(userGui: FakeUserGui()));

    expect(find.byType(LoginView), findsOneWidget);
    expect(find.byType(HomeShell), findsNothing);
    // No "Assistente" button before the login (app UI spec, page 1).
    expect(find.byTooltip('Assistente'), findsNothing);
  });

  testWidgets('RF_GU_1 the login page has nothing under it: "back" cannot '
      'skip the login', (tester) async {
    final FakeUserGui gui = FakeUserGui();
    await tester.pumpWidget(BrightSideApp(userGui: gui));

    expect(find.byType(HomeShell, skipOffstage: false), findsNothing);
    final NavigatorState navigator = tester.state(find.byType(Navigator));
    expect(navigator.canPop(), isFalse);

    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(find.byType(HomeShell, skipOffstage: false), findsNothing);
    expect(gui.meCalls, 0);
  });

  testWidgets('RF_GU_1 a citizen logs in and reaches the home shell', (
    tester,
  ) async {
    await tester.pumpWidget(BrightSideApp(userGui: FakeUserGui()));

    await logIn(tester);

    expect(find.byType(HomeShell), findsOneWidget);
    expect(find.byType(LoginView), findsNothing);
    // The login page is gone: "back" cannot return to it.
    final NavigatorState navigator = tester.state(find.byType(Navigator));
    expect(navigator.canPop(), isFalse);
  });

  testWidgets('RF_GU_1 a municipality account cannot use the app', (
    tester,
  ) async {
    final FakeUserGui gui = FakeUserGui()..role = 'MUNICIPALITY';
    await tester.pumpWidget(BrightSideApp(userGui: gui));

    await logIn(tester);

    expect(find.text(LoginView.roleNotAllowedMessage), findsOneWidget);
    expect(find.byType(HomeShell), findsNothing);
    expect(gui.logouts, 1);
  });

  testWidgets('RF_GU_1 a saved session opens the home shell', (tester) async {
    await tester.pumpWidget(BrightSideApp(userGui: FakeUserGui(token: 't')));

    expect(find.byType(HomeShell), findsOneWidget);
  });

  testWidgets('RF_GU_1 a saved session of another role opens the login page', (
    tester,
  ) async {
    // As left by a login stopped between saving the session and its role
    // check.
    final FakeUserGui gui = FakeUserGui(token: 't')..session.role = 'ADMIN';
    await tester.pumpWidget(BrightSideApp(userGui: gui));

    expect(find.byType(LoginView), findsOneWidget);
    expect(find.byType(HomeShell, skipOffstage: false), findsNothing);
  });

  testWidgets('RF_GU_1 an expired session clears the session and opens the '
      'login page with its message', (tester) async {
    const String expired = "Sessione scaduta, effettuare di nuovo l'accesso";
    final FakeUserGui gui = FakeUserGui(token: 't')
      ..meError = const ApiException(ApiClient.unauthorizedCode, expired);
    await tester.pumpWidget(BrightSideApp(userGui: gui));
    await tester.tap(tab('Profilo'));
    await tester.pumpAndSettle();

    expect(gui.logouts, 1);
    expect(gui.session.isLoggedIn, isFalse);
    expect(find.byType(LoginView), findsOneWidget);
    expect(find.byType(HomeShell, skipOffstage: false), findsNothing);
    expect(find.text(expired), findsOneWidget);
    expect(find.text('Riprova'), findsNothing);
    final NavigatorState navigator = tester.state(find.byType(Navigator));
    expect(navigator.canPop(), isFalse);
  });

  testWidgets('RF_GU_4 the profile card shows the citizen and the exit door '
      'at its top right', (tester) async {
    await tester.pumpWidget(BrightSideApp(userGui: FakeUserGui(token: 't')));

    for (final String label in <String>['Home', 'Immobili', 'Campagne']) {
      await tester.tap(tab(label));
      await tester.pumpAndSettle();
      expect(logoutButton(), findsNothing, reason: label);
    }

    await tester.tap(tab('Profilo'));
    await tester.pumpAndSettle();

    for (final String text in <String>[
      'GE',
      'Giulia Esposito',
      'giulia@example.com',
    ]) {
      expect(
        find.descendant(of: identityCard(), matching: find.text(text)),
        findsOneWidget,
        reason: text,
      );
    }
    // No municipality since issue #13: a citizen can have properties in
    // several municipalities.
    expect(
      find.descendant(
        of: identityCard(),
        matching: find.textContaining('Comune', findRichText: true),
      ),
      findsNothing,
    );
    // The door is in the card, at its top right, and not in the app bar.
    expect(
      find.descendant(of: identityCard(), matching: logoutButton()),
      findsOneWidget,
    );
    expect(
      find.descendant(of: find.byType(AppBar), matching: logoutButton()),
      findsNothing,
    );
    final Rect card = tester.getRect(identityCard());
    final Rect door = tester.getRect(logoutButton());
    expect(door.right, greaterThan(card.right - 16));
    expect(door.top, lessThan(card.top + 16));
    // The card itself is not a button.
    expect(
      find.descendant(of: identityCard(), matching: find.byType(InkWell)),
      findsOneWidget, // only the door's own ink
    );
    expect(find.text('Modifica dati personali'), findsOneWidget);
  });

  testWidgets('RF_GU_4 the profile card shows the API error with "Riprova"', (
    tester,
  ) async {
    final FakeUserGui gui = FakeUserGui(token: 't')
      ..meError = const ApiException(
        'NETWORK_ERROR',
        'Impossibile contattare il server, riprovare più tardi',
      );
    await tester.pumpWidget(BrightSideApp(userGui: gui));
    await tester.tap(tab('Profilo'));
    await tester.pumpAndSettle();

    expect(
      find.text('Impossibile contattare il server, riprovare più tardi'),
      findsOneWidget,
    );

    gui.meError = null;
    await tester.tap(find.text('Riprova'));
    await tester.pumpAndSettle();
    expect(find.text('Giulia Esposito'), findsOneWidget);
    expect(logoutButton(), findsOneWidget);
  });

  testWidgets('RF_GU_4 "Esci" logs out, shows "Arrivederci!", then "Accedi" '
      'opens the login', (tester) async {
    final FakeUserGui gui = FakeUserGui(token: 't');
    await tester.pumpWidget(BrightSideApp(userGui: gui));
    await tester.tap(tab('Profilo'));
    await tester.pumpAndSettle();

    await tester.tap(logoutButton());
    await tester.pumpAndSettle();

    expect(gui.logouts, 1);
    expect(find.text('Arrivederci!'), findsOneWidget);
    expect(find.byType(HomeShell), findsNothing);
    // No "Assistente" button before the login (PMs, 30/11/2026: also on
    // "Arrivederci!", as in the app UI spec, page 11).
    expect(find.byTooltip('Assistente'), findsNothing);

    await tester.tap(find.widgetWithText(FilledButton, 'Accedi'));
    await tester.pumpAndSettle();

    expect(find.byType(LoginView), findsOneWidget);
    final NavigatorState navigator = tester.state(find.byType(Navigator));
    expect(navigator.canPop(), isFalse);
  });

  testWidgets('RF_GU_4 without UserGUI the profile has no card and no door', (
    tester,
  ) async {
    await tester.pumpWidget(const BrightSideApp());
    await tester.tap(tab('Profilo'));
    await tester.pumpAndSettle();

    expect(identityCard(), findsNothing);
    expect(logoutButton(), findsNothing);
  });
}
