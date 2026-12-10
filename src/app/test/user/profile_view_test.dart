import 'dart:async';

import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/routes.dart';
import 'package:brightside_app/user/profile_view.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// The citizen kept by the fakes: what `GET /api/user/me` and
/// `GET /api/citizen/profile` return, changed by the saved forms.
class Citizen {
  String firstName = 'Giulia';
  String lastName = 'Esposito';
  String email = 'giulia@example.com';
}

/// [ApiClient] without a server, for the real [CitizenGUI]: `GET` returns
/// the profile of [citizen], `PUT` records the body and answers [putAnswer].
class FakeApiClient extends ApiClient {
  FakeApiClient(this.citizen) : super(baseUrl: 'http://localhost');

  final Citizen citizen;
  final List<(String, String, Object?)> requests =
      <(String, String, Object?)>[];
  dynamic putAnswer;

  @override
  Future<dynamic> get(String path) async {
    requests.add(('GET', path, null));
    return <String, Object?>{
      'firstName': citizen.firstName,
      'lastName': citizen.lastName,
      'email': citizen.email,
      'iseeBand': null,
    };
  }

  @override
  Future<dynamic> put(String path, Object body) async {
    requests.add(('PUT', path, body));
    return putAnswer;
  }
}

/// [CitizenGUI] without a backend: records the calls, changes [citizen] like
/// the backend, and throws [profileError] or [saveError] when they are set.
/// With [hold] the saves wait for it to complete.
class FakeCitizenGui extends CitizenGUI {
  FakeCitizenGui(this.citizen) : super(ApiClient(baseUrl: 'http://localhost'));

  final Citizen citizen;
  int profileReads = 0;
  final List<Map<String, String>> profileUpdates = <Map<String, String>>[];
  final List<Map<String, String?>> credentialUpdates = <Map<String, String?>>[];
  ApiException? profileError;
  ApiException? saveError;
  Completer<void>? hold;

  @override
  Future<CitizenProfile> getProfile() async {
    profileReads++;
    final ApiException? failure = profileError;
    if (failure != null) {
      throw failure;
    }
    return CitizenProfile(
      firstName: citizen.firstName,
      lastName: citizen.lastName,
      email: citizen.email,
    );
  }

  Future<void> _wait() async {
    await hold?.future;
    final ApiException? failure = saveError;
    if (failure != null) {
      throw failure;
    }
  }

  @override
  Future<String> updateProfile({
    required String firstName,
    required String lastName,
  }) async {
    profileUpdates.add(<String, String>{
      'firstName': firstName,
      'lastName': lastName,
    });
    await _wait();
    citizen
      ..firstName = firstName
      ..lastName = lastName;
    return 'Dati personali aggiornati con successo';
  }

  @override
  Future<String> updateCredentials({
    required String currentPassword,
    String? newPassword,
    String? newEmail,
  }) async {
    credentialUpdates.add(<String, String?>{
      'currentPassword': currentPassword,
      'newPassword': newPassword,
      'newEmail': newEmail,
    });
    await _wait();
    citizen.email = newEmail ?? citizen.email;
    return 'Credenziali aggiornate con successo';
  }

  @override
  Future<String?> updateIseeBand(String? band) async => band;
}

/// [UserGUI] whose [me] returns [citizen].
class FakeUserGui extends UserGUI {
  FakeUserGui(this.citizen)
    : super(
        ApiClient(baseUrl: 'http://localhost'),
        Session(token: 't', role: 'CITIZEN'),
      );

  final Citizen citizen;
  int logouts = 0;

  @override
  Future<UserProfile> me() async => UserProfile(
    role: 'CITIZEN',
    userId: 1,
    firstName: citizen.firstName,
    lastName: citizen.lastName,
    email: citizen.email,
  );

  @override
  Future<void> logout() async {
    logouts++;
    session
      ..token = null
      ..role = null;
  }
}

const String passwordRule =
    'La password deve avere da 8 a 128 caratteri, con almeno una lettera e '
    'una cifra';

Future<void> pumpProfile(
  WidgetTester tester, {
  required UserGUI userGui,
  CitizenGUI? citizenGui,
}) async {
  tester.view.physicalSize = const Size(390, 1600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      routes: <String, WidgetBuilder>{
        Routes.login: (_) => const Scaffold(body: Text('login page')),
      },
      home: Scaffold(
        body: ProfileView(userGui: userGui, citizenGui: citizenGui),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> tapAndSettle(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Finder identityCard() => find.byKey(ProfileView.identityCardKey);

String? errorOf(WidgetTester tester, Key key) =>
    tester.widget<TextField>(find.byKey(key)).decoration?.errorText;

String textOf(WidgetTester tester, Key key) =>
    tester.widget<TextField>(find.byKey(key)).controller!.text;

Future<void> fillPasswords(
  WidgetTester tester, {
  String current = 'Sole2026',
  String newPassword = 'Luna2027',
  String? confirm,
}) async {
  await tester.enterText(
    find.byKey(ProfileView.currentPasswordFieldKey),
    current,
  );
  await tester.enterText(
    find.byKey(ProfileView.newPasswordFieldKey),
    newPassword,
  );
  await tester.enterText(
    find.byKey(ProfileView.confirmPasswordFieldKey),
    confirm ?? newPassword,
  );
}

void main() {
  late Citizen citizen;
  late FakeUserGui user;
  late FakeCitizenGui gui;

  setUp(() {
    citizen = Citizen();
    user = FakeUserGui(citizen);
    gui = FakeCitizenGui(citizen);
  });

  testWidgets('RF_GCI_13 without CitizenGUI the row still says "In arrivo"', (
    tester,
  ) async {
    await pumpProfile(tester, userGui: user);

    expect(find.text(ProfileView.changePasswordLabel), findsNothing);
    await tapAndSettle(tester, find.text(ProfileView.editPersonalDataLabel));

    expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
  });

  testWidgets('RF_GCI_13 the personal data form saves the names and '
      'refreshes the card', (tester) async {
    await pumpProfile(tester, userGui: user, citizenGui: gui);

    // Closed by default, and the profile is read only when a form opens.
    expect(find.text(ProfileView.editPersonalDataLabel), findsOneWidget);
    expect(find.text(ProfileView.changePasswordLabel), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
    expect(gui.profileReads, 0);

    await tapAndSettle(tester, find.byKey(ProfileView.personalDataRowKey));
    expect(gui.profileReads, 1);
    expect(textOf(tester, ProfileView.firstNameFieldKey), 'Giulia');
    expect(textOf(tester, ProfileView.lastNameFieldKey), 'Esposito');
    expect(find.byKey(ProfileView.emailFieldKey), findsNothing);

    await tester.enterText(
      find.byKey(ProfileView.firstNameFieldKey),
      ' Giuliana ',
    );
    await tester.enterText(
      find.byKey(ProfileView.lastNameFieldKey),
      'Esposito Russo',
    );
    await tapAndSettle(tester, find.byKey(ProfileView.savePersonalDataKey));

    expect(gui.profileUpdates, <Map<String, String>>[
      <String, String>{'firstName': 'Giuliana', 'lastName': 'Esposito Russo'},
    ]);
    expect(
      find.widgetWithText(SnackBar, 'Dati personali aggiornati con successo'),
      findsOneWidget,
    );
    expect(find.byType(TextField), findsNothing);
    expect(
      find.descendant(
        of: identityCard(),
        matching: find.text('Giuliana Esposito Russo'),
      ),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCI_13 empty names are highlighted and nothing is sent', (
    tester,
  ) async {
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.personalDataRowKey));

    await tester.enterText(find.byKey(ProfileView.firstNameFieldKey), '   ');
    await tester.enterText(find.byKey(ProfileView.lastNameFieldKey), '');
    await tapAndSettle(tester, find.byKey(ProfileView.savePersonalDataKey));

    expect(gui.profileUpdates, isEmpty);
    expect(
      errorOf(tester, ProfileView.firstNameFieldKey),
      'Campo obbligatorio',
    );
    expect(errorOf(tester, ProfileView.lastNameFieldKey), 'Campo obbligatorio');
  });

  testWidgets('RF_GCI_13 while saving the fields are disabled and the button '
      'shows the progress', (tester) async {
    gui.hold = Completer<void>();
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.personalDataRowKey));

    await tester.ensureVisible(find.byKey(ProfileView.savePersonalDataKey));
    await tester.tap(find.byKey(ProfileView.savePersonalDataKey));
    await tester.pump();

    expect(
      tester
          .widget<TextField>(find.byKey(ProfileView.firstNameFieldKey))
          .enabled,
      isFalse,
    );
    expect(
      find.descendant(
        of: find.byKey(ProfileView.savePersonalDataKey),
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );

    gui.hold!.complete();
    await tester.pumpAndSettle();
    expect(find.byType(TextField), findsNothing);
  });

  testWidgets('RF_GCI_13 a failed profile read shows the error with '
      '"Riprova"', (tester) async {
    gui.profileError = const ApiException(
      ApiClient.networkErrorCode,
      ApiClient.networkErrorMessage,
    );
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    expect(find.text(ApiClient.networkErrorMessage), findsOneWidget);
    expect(find.byType(TextField), findsNothing);

    gui.profileError = null;
    await tapAndSettle(tester, find.text('Riprova'));

    expect(gui.profileReads, 2);
    expect(textOf(tester, ProfileView.emailFieldKey), 'giulia@example.com');
  });

  testWidgets('RF_GCI_13 only one form is open at a time', (tester) async {
    await pumpProfile(tester, userGui: user, citizenGui: gui);

    await tapAndSettle(tester, find.byKey(ProfileView.personalDataRowKey));
    expect(find.byKey(ProfileView.firstNameFieldKey), findsOneWidget);

    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));
    expect(find.byKey(ProfileView.firstNameFieldKey), findsNothing);
    expect(find.byKey(ProfileView.emailFieldKey), findsOneWidget);

    await tapAndSettle(tester, find.text(ProfileView.cancelLabel));
    expect(find.byType(TextField), findsNothing);
  });

  testWidgets('RF_GCI_11 the password form sends current and new password', (
    tester,
  ) async {
    final FakeApiClient api = FakeApiClient(citizen)
      ..putAnswer = <String, Object?>{
        'email': 'giulia@example.com',
        'message': 'Credenziali aggiornate con successo',
      };
    await pumpProfile(tester, userGui: user, citizenGui: CitizenGUI(api));

    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));
    expect(textOf(tester, ProfileView.emailFieldKey), 'giulia@example.com');
    expect(find.text(ProfileView.newPasswordHint), findsOneWidget);
    await fillPasswords(tester);
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    final (String method, String path, Object? body) = api.requests.last;
    expect((method, path), ('PUT', '/api/citizen/credentials'));
    expect(body, <String, Object?>{
      'currentPassword': 'Sole2026',
      'newPassword': 'Luna2027',
      'newEmail': 'giulia@example.com',
    });
    expect(
      find.widgetWithText(SnackBar, 'Credenziali aggiornate con successo'),
      findsOneWidget,
    );
    expect(find.byType(TextField), findsNothing);

    // Opened again, the password fields are empty.
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));
    for (final Key key in <Key>[
      ProfileView.currentPasswordFieldKey,
      ProfileView.newPasswordFieldKey,
      ProfileView.confirmPasswordFieldKey,
    ]) {
      expect(textOf(tester, key), isEmpty);
    }
  });

  testWidgets('RF_GCI_11 an empty new password is sent as null with the new '
      'e-mail, and the card shows the e-mail', (tester) async {
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    await tester.enterText(
      find.byKey(ProfileView.emailFieldKey),
      ' giulia.e@example.com ',
    );
    await tester.enterText(
      find.byKey(ProfileView.currentPasswordFieldKey),
      'Sole2026',
    );
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    expect(gui.credentialUpdates, <Map<String, String?>>[
      <String, String?>{
        'currentPassword': 'Sole2026',
        'newPassword': null,
        'newEmail': 'giulia.e@example.com',
      },
    ]);
    expect(
      find.descendant(
        of: identityCard(),
        matching: find.text('giulia.e@example.com'),
      ),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCI_11 a missing current password or e-mail is marked and '
      'nothing is sent', (tester) async {
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    await tester.enterText(find.byKey(ProfileView.emailFieldKey), ' ');
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    expect(gui.credentialUpdates, isEmpty);
    expect(errorOf(tester, ProfileView.emailFieldKey), 'Campo obbligatorio');
    expect(
      errorOf(tester, ProfileView.currentPasswordFieldKey),
      'Campo obbligatorio',
    );
    expect(errorOf(tester, ProfileView.newPasswordFieldKey), isNull);
  });

  testWidgets('RF_GCI_11 different new passwords are refused on the device', (
    tester,
  ) async {
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    await fillPasswords(tester, confirm: 'Luna2028');
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    expect(gui.credentialUpdates, isEmpty);
    expect(
      errorOf(tester, ProfileView.confirmPasswordFieldKey),
      'Le password non coincidono',
    );
  });

  testWidgets('RF_GCI_11 a wrong current password is shown under its field', (
    tester,
  ) async {
    gui.saveError = const ApiException(
      'INVALID_DATA',
      'La password attuale non è corretta',
      <String>['currentPassword'],
    );
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    await fillPasswords(tester, current: 'Sbagliata1');
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    expect(gui.credentialUpdates, hasLength(1));
    expect(
      errorOf(tester, ProfileView.currentPasswordFieldKey),
      'La password attuale non è corretta',
    );
    expect(find.byType(SnackBar), findsNothing);
    // The typed values are kept and the session too.
    expect(textOf(tester, ProfileView.currentPasswordFieldKey), 'Sbagliata1');
    expect(textOf(tester, ProfileView.newPasswordFieldKey), 'Luna2027');
    expect(user.logouts, 0);
  });

  testWidgets('RF_GCI_11 a weak new password shows the password rule', (
    tester,
  ) async {
    gui.saveError = const ApiException('INVALID_DATA', passwordRule, <String>[
      'newPassword',
    ]);
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    await fillPasswords(tester, newPassword: 'corta');
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    expect(errorOf(tester, ProfileView.newPasswordFieldKey), passwordRule);
    expect(find.text(passwordRule), findsOneWidget);
  });

  testWidgets('RF_GCI_11 an e-mail already registered is shown under the '
      'e-mail field', (tester) async {
    gui.saveError = const ApiException(
      'CONFLICT',
      'Indirizzo e-mail già registrato',
      <String>['newEmail'],
    );
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    await tester.enterText(
      find.byKey(ProfileView.emailFieldKey),
      'aderente01@example.com',
    );
    await fillPasswords(tester);
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    expect(
      errorOf(tester, ProfileView.emailFieldKey),
      'Indirizzo e-mail già registrato',
    );
    expect(textOf(tester, ProfileView.emailFieldKey), 'aderente01@example.com');
  });

  testWidgets('RF_GCI_11 another error is shown in a message', (tester) async {
    gui.saveError = const ApiException(
      'DATA_PERSISTENCE_ERROR',
      ApiClient.systemErrorMessage,
    );
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    await fillPasswords(tester);
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    expect(
      find.widgetWithText(SnackBar, ApiClient.systemErrorMessage),
      findsOneWidget,
    );
    expect(find.byKey(ProfileView.emailFieldKey), findsOneWidget);
  });

  testWidgets('RF_GCI_11 an expired session opens the login page', (
    tester,
  ) async {
    const String expired = "Sessione scaduta, effettuare di nuovo l'accesso";
    gui.saveError = const ApiException(ApiClient.unauthorizedCode, expired);
    await pumpProfile(tester, userGui: user, citizenGui: gui);
    await tapAndSettle(tester, find.byKey(ProfileView.credentialsRowKey));

    await fillPasswords(tester);
    await tapAndSettle(tester, find.byKey(ProfileView.saveCredentialsKey));

    expect(user.logouts, 1);
    expect(user.session.isLoggedIn, isFalse);
    expect(find.byType(ProfileView), findsNothing);
    expect(find.text('login page'), findsOneWidget);
    expect(find.text(expired), findsOneWidget);
  });
}
