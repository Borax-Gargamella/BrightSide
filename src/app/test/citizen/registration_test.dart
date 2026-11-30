import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/registration_view.dart';
import 'package:brightside_app/main.dart';
import 'package:brightside_app/routes.dart';
import 'package:brightside_app/user/profile_view.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// [ApiClient] without a server: records the requests and answers with
/// [answer], or throws [error].
class FakeApiClient extends ApiClient {
  FakeApiClient() : super(baseUrl: 'http://localhost');

  final List<(String, String, Object)> requests = <(String, String, Object)>[];
  dynamic answer;
  ApiException? error;

  Future<dynamic> _reply(String method, String path, Object body) async {
    requests.add((method, path, body));
    final ApiException? failure = error;
    if (failure != null) {
      throw failure;
    }
    return answer;
  }

  @override
  Future<dynamic> post(String path, Object body) => _reply('POST', path, body);

  @override
  Future<dynamic> put(String path, Object body) => _reply('PUT', path, body);
}

/// [CitizenGUI] without a backend: records the registrations and the ISEE
/// updates, and throws [error] when it is set.
class FakeCitizenGui extends CitizenGUI {
  FakeCitizenGui() : super(ApiClient(baseUrl: 'http://localhost'));

  final List<Map<String, String?>> registrations = <Map<String, String?>>[];
  final List<String?> updates = <String?>[];
  ApiException? error;

  @override
  Future<int> register({
    required String firstName,
    required String lastName,
    required String email,
    required String password,
    String? iseeBand,
  }) async {
    final ApiException? failure = error;
    if (failure != null) {
      throw failure;
    }
    registrations.add(<String, String?>{
      'firstName': firstName,
      'lastName': lastName,
      'email': email,
      'password': password,
      'iseeBand': iseeBand,
    });
    return 42;
  }

  @override
  Future<String?> updateIseeBand(String? band) async {
    final ApiException? failure = error;
    if (failure != null) {
      throw failure;
    }
    updates.add(band);
    return band;
  }
}

/// [UserGUI] whose [me] returns Giulia, with [iseeBand].
class FakeUserGui extends UserGUI {
  FakeUserGui({this.iseeBand, String? token = 't'})
    : super(
        ApiClient(baseUrl: 'http://localhost'),
        Session(token: token, role: token == null ? null : 'CITIZEN'),
      );

  final String? iseeBand;
  int logouts = 0;

  @override
  Future<void> logout() async {
    logouts++;
    session
      ..token = null
      ..role = null;
  }

  @override
  Future<UserProfile> me() async => UserProfile(
    role: 'CITIZEN',
    userId: 1,
    firstName: 'Giulia',
    lastName: 'Esposito',
    email: 'giulia@example.com',
    iseeBand: iseeBand,
  );
}

const Size phone = Size(390, 844);

Future<void> usePhone(WidgetTester tester) async {
  tester.view.physicalSize = phone;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
}

/// Opens [RegistrationView] alone; returns how often each callback ran.
Future<List<int>> pumpRegistration(
  WidgetTester tester,
  FakeCitizenGui gui,
) async {
  await usePhone(tester);
  final List<int> calls = <int>[0, 0];
  await tester.pumpWidget(
    MaterialApp(
      home: RegistrationView(
        citizenGui: gui,
        onRegistered: () => calls[0]++,
        onLogin: () => calls[1]++,
      ),
    ),
  );
  return calls;
}

Future<void> fillIn(
  WidgetTester tester, {
  String confirm = 'Sole2026',
  String? band,
}) async {
  await tester.enterText(
    find.byKey(RegistrationView.firstNameFieldKey),
    'Mario',
  );
  await tester.enterText(
    find.byKey(RegistrationView.lastNameFieldKey),
    'Rossi',
  );
  await tester.enterText(
    find.byKey(RegistrationView.emailFieldKey),
    ' mario.rossi@example.com ',
  );
  await tester.enterText(
    find.byKey(RegistrationView.passwordFieldKey),
    'Sole2026',
  );
  await tester.enterText(
    find.byKey(RegistrationView.confirmPasswordFieldKey),
    confirm,
  );
  if (band != null) {
    await tester.ensureVisible(find.byKey(RegistrationView.iseeBandFieldKey));
    await tester.tap(find.byKey(RegistrationView.iseeBandFieldKey));
    await tester.pumpAndSettle();
    await tester.tap(find.text(band).last);
    await tester.pumpAndSettle();
  }
}

Future<void> submit(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(RegistrationView.submitKey));
  await tester.tap(find.byKey(RegistrationView.submitKey));
  await tester.pumpAndSettle();
}

String? errorOf(WidgetTester tester, Key key) =>
    tester.widget<TextField>(find.byKey(key)).decoration?.errorText;

void main() {
  testWidgets('RF_GCI_12 success sends the form and says '
      '"Registrazione completata"', (tester) async {
    final FakeCitizenGui gui = FakeCitizenGui();
    final List<int> calls = await pumpRegistration(tester, gui);

    expect(find.text(RegistrationView.title), findsOneWidget);
    expect(find.text('Comune'), findsNothing);
    await fillIn(tester, band: 'da 20.000 a 40.000 €');
    await submit(tester);

    expect(gui.registrations, <Map<String, String?>>[
      <String, String?>{
        'firstName': 'Mario',
        'lastName': 'Rossi',
        'email': 'mario.rossi@example.com',
        'password': 'Sole2026',
        'iseeBand': 'UPPER_MIDDLE',
      },
    ]);
    expect(find.text('Registrazione completata'), findsOneWidget);
    expect(calls, <int>[1, 0]);
  });

  testWidgets('RF_GCI_12 the ISEE band starts as "Preferisco non indicarla"', (
    tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui();
    await pumpRegistration(tester, gui);

    expect(find.text('Preferisco non indicarla'), findsOneWidget);
    await fillIn(tester);
    await submit(tester);

    expect(gui.registrations.single['iseeBand'], isNull);
  });

  testWidgets('RF_GCI_12 empty fields and different passwords are shown on '
      'the device', (tester) async {
    final FakeCitizenGui gui = FakeCitizenGui();
    await pumpRegistration(tester, gui);

    await submit(tester);
    for (final Key key in <Key>[
      RegistrationView.firstNameFieldKey,
      RegistrationView.lastNameFieldKey,
      RegistrationView.emailFieldKey,
      RegistrationView.passwordFieldKey,
      RegistrationView.confirmPasswordFieldKey,
    ]) {
      expect(errorOf(tester, key), 'Campo obbligatorio', reason: '$key');
    }

    await fillIn(tester, confirm: 'Sole2027');
    await submit(tester);
    expect(
      errorOf(tester, RegistrationView.confirmPasswordFieldKey),
      'Le password non coincidono',
    );
    expect(gui.registrations, isEmpty);
  });

  testWidgets('RF_GCI_12 field errors from the API go under their fields', (
    tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui()
      ..error = const ApiException(
        'INVALID_DATA',
        'Dati non validi, controllare i campi evidenziati',
        <String>['email', 'password'],
      );
    final List<int> calls = await pumpRegistration(tester, gui);

    await fillIn(tester);
    await submit(tester);

    for (final Key key in <Key>[
      RegistrationView.emailFieldKey,
      RegistrationView.passwordFieldKey,
    ]) {
      expect(
        errorOf(tester, key),
        'Dati non validi, controllare i campi evidenziati',
      );
    }
    expect(errorOf(tester, RegistrationView.firstNameFieldKey), isNull);
    expect(calls, <int>[0, 0]);
  });

  testWidgets('RF_GCI_12 a duplicate e-mail is shown under the e-mail', (
    tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui()
      ..error = const ApiException(
        'CONFLICT',
        'Indirizzo e-mail già registrato',
        <String>['email'],
      );
    final List<int> calls = await pumpRegistration(tester, gui);

    await fillIn(tester);
    await submit(tester);

    expect(
      errorOf(tester, RegistrationView.emailFieldKey),
      'Indirizzo e-mail già registrato',
    );
    expect(calls, <int>[0, 0]);
  });

  testWidgets('RF_GCI_12 an error without fields is shown in a message', (
    tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui()
      ..error = const ApiException(
        ApiClient.networkErrorCode,
        ApiClient.networkErrorMessage,
      );
    await pumpRegistration(tester, gui);

    await fillIn(tester);
    await submit(tester);

    expect(find.text(ApiClient.networkErrorMessage), findsOneWidget);
  });

  testWidgets('RF_GCI_12 "Accedi" goes back to the login', (tester) async {
    final List<int> calls = await pumpRegistration(tester, FakeCitizenGui());

    await tester.ensureVisible(find.text('Accedi'));
    await tester.tap(find.text('Accedi'));
    await tester.pump();

    expect(calls, <int>[0, 1]);
  });

  testWidgets('RF_GCI_12 "Registrati" on the login opens the registration, '
      'which has no assistant button, and success goes back', (tester) async {
    await usePhone(tester);
    await tester.pumpWidget(
      BrightSideApp(
        userGui: FakeUserGui(token: null),
        citizenGui: FakeCitizenGui(),
      ),
    );

    await tester.tap(find.text(LoginView.registerLabel));
    await tester.pumpAndSettle();
    expect(find.byType(RegistrationView), findsOneWidget);
    expect(find.byTooltip('Assistente'), findsNothing);

    await fillIn(tester);
    await submit(tester);

    expect(find.byType(RegistrationView), findsNothing);
    expect(find.text(LoginView.title), findsOneWidget);
    expect(find.text('Registrazione completata'), findsOneWidget);
  });

  testWidgets('RF_GCI_3 the profile shows the ISEE band and "AGGIORNA" '
      'changes it', (tester) async {
    await usePhone(tester);
    final FakeCitizenGui citizen = FakeCitizenGui();
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ProfileView(
            userGui: FakeUserGui(iseeBand: 'LOWER_MIDDLE'),
            citizenGui: citizen,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    final Finder card = find.byKey(ProfileView.iseeCardKey);
    expect(
      find.descendant(of: card, matching: find.text('SITUAZIONE ECONOMICA')),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: card,
        matching: find.text('Fascia: da 9.530 a 20.000 €'),
      ),
      findsOneWidget,
    );

    await tester.tap(find.text('AGGIORNA'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('oltre 40.000 €'));
    await tester.pumpAndSettle();

    expect(citizen.updates, <String?>['HIGH']);
    expect(find.text('Fascia: oltre 40.000 €'), findsOneWidget);
    expect(find.text('Fascia ISEE aggiornata'), findsOneWidget);

    await tester.tap(find.text('AGGIORNA'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Preferisco non indicarla'));
    await tester.pumpAndSettle();

    expect(citizen.updates, <String?>['HIGH', null]);
    expect(find.text('Fascia: Preferisco non indicarla'), findsOneWidget);
  });

  testWidgets('RF_GCI_3 a failed ISEE update keeps the band and shows the '
      'error', (tester) async {
    await usePhone(tester);
    final FakeCitizenGui citizen = FakeCitizenGui()
      ..error = const ApiException(
        ApiClient.networkErrorCode,
        ApiClient.networkErrorMessage,
      );
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ProfileView(userGui: FakeUserGui(), citizenGui: citizen),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Fascia: Preferisco non indicarla'), findsOneWidget);

    await tester.tap(find.text('AGGIORNA'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('fino a 9.530 €'));
    await tester.pumpAndSettle();

    expect(find.text('Fascia: Preferisco non indicarla'), findsOneWidget);
    expect(find.text(ApiClient.networkErrorMessage), findsOneWidget);
  });

  testWidgets('RF_GCI_3 an expired session on "AGGIORNA" clears the session '
      'and opens the login page with its message', (tester) async {
    await usePhone(tester);
    const String expired = "Sessione scaduta, effettuare di nuovo l'accesso";
    final FakeUserGui user = FakeUserGui();
    final FakeCitizenGui citizen = FakeCitizenGui()
      ..error = const ApiException(ApiClient.unauthorizedCode, expired);
    await tester.pumpWidget(
      MaterialApp(
        routes: <String, WidgetBuilder>{
          Routes.login: (_) => const Scaffold(body: Text('login page')),
        },
        home: Scaffold(
          body: ProfileView(userGui: user, citizenGui: citizen),
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('AGGIORNA'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('fino a 9.530 €'));
    await tester.pumpAndSettle();

    expect(user.logouts, 1);
    expect(user.session.isLoggedIn, isFalse);
    expect(find.byType(ProfileView), findsNothing);
    expect(find.text('login page'), findsOneWidget);
    expect(find.text(expired), findsOneWidget);
    final NavigatorState navigator = tester.state(find.byType(Navigator));
    expect(navigator.canPop(), isFalse);
  });

  test('RF_GCI_12 CitizenGUI.register posts the form in camelCase', () async {
    final FakeApiClient api = FakeApiClient()
      ..answer = <String, Object>{'citizenId': 42};

    final int id = await CitizenGUI(api).register(
      firstName: 'Mario',
      lastName: 'Rossi',
      email: 'mario.rossi@example.com',
      password: 'Sole2026',
      iseeBand: 'LOW',
    );

    expect(id, 42);
    expect(api.requests.single.$1, 'POST');
    expect(api.requests.single.$2, '/api/citizen/registration');
    expect(api.requests.single.$3, <String, Object?>{
      'firstName': 'Mario',
      'lastName': 'Rossi',
      'email': 'mario.rossi@example.com',
      'password': 'Sole2026',
      'iseeBand': 'LOW',
    });
  });

  test('RF_GCI_12 a malformed registration answer is a system error', () {
    final FakeApiClient api = FakeApiClient()..answer = <String, Object>{};

    expect(
      CitizenGUI(api).register(
        firstName: 'Mario',
        lastName: 'Rossi',
        email: 'm@example.com',
        password: 'Sole2026',
      ),
      throwsA(
        isA<ApiException>().having(
          (ApiException e) => e.code,
          'code',
          ApiClient.internalErrorCode,
        ),
      ),
    );
  });

  test('RF_GCI_3 CitizenGUI.updateIseeBand puts the band', () async {
    final FakeApiClient api = FakeApiClient()
      ..answer = <String, Object?>{'iseeBand': null};

    expect(await CitizenGUI(api).updateIseeBand(null), isNull);
    expect(api.requests.single.$1, 'PUT');
    expect(api.requests.single.$2, '/api/citizen/profile/isee-band');
    expect(api.requests.single.$3, <String, Object?>{'iseeBand': null});
  });
}
