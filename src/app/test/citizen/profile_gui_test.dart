import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] without a server: records the requests and answers with
/// [answer].
class FakeApiClient extends ApiClient {
  FakeApiClient(this.answer) : super(baseUrl: 'http://localhost');

  final List<(String, String, Object?)> requests =
      <(String, String, Object?)>[];
  dynamic answer;

  @override
  Future<dynamic> get(String path) async {
    requests.add(('GET', path, null));
    return answer;
  }

  @override
  Future<dynamic> put(String path, Object body) async {
    requests.add(('PUT', path, body));
    return answer;
  }
}

final Matcher systemError = throwsA(
  isA<ApiException>()
      .having((ApiException e) => e.code, 'code', ApiClient.internalErrorCode)
      .having(
        (ApiException e) => e.message,
        'message',
        ApiClient.systemErrorMessage,
      ),
);

void main() {
  test('RF_GCI_13 CitizenGUI.getProfile reads the profile', () async {
    final FakeApiClient api = FakeApiClient(<String, Object?>{
      'firstName': 'Giulia',
      'lastName': 'Esposito',
      'email': 'giulia@example.com',
      'iseeBand': 'LOWER_MIDDLE',
    });

    final CitizenProfile profile = await CitizenGUI(api).getProfile();

    expect(api.requests.single, ('GET', '/api/citizen/profile', null));
    expect(profile.firstName, 'Giulia');
    expect(profile.lastName, 'Esposito');
    expect(profile.email, 'giulia@example.com');
    expect(profile.iseeBand, 'LOWER_MIDDLE');

    api.answer = <String, Object?>{
      'firstName': 'Giulia',
      'lastName': 'Esposito',
      'email': 'giulia@example.com',
      'iseeBand': null,
    };
    expect((await CitizenGUI(api).getProfile()).iseeBand, isNull);
  });

  test('RF_GCI_13 CitizenGUI.updateProfile puts the names', () async {
    final FakeApiClient api = FakeApiClient(<String, Object?>{
      'firstName': 'Giuliana',
      'lastName': 'Esposito',
      'email': 'giulia@example.com',
      'iseeBand': null,
      'message': 'Dati personali aggiornati con successo',
    });

    final String message = await CitizenGUI(api)
        .updateProfile(firstName: 'Giuliana', lastName: 'Esposito');

    expect(message, 'Dati personali aggiornati con successo');
    final (String method, String path, Object? body) = api.requests.single;
    expect((method, path), ('PUT', '/api/citizen/profile'));
    expect(body, <String, Object?>{
      'firstName': 'Giuliana',
      'lastName': 'Esposito',
    });
  });

  test('RF_GCI_11 CitizenGUI.updateCredentials puts camelCase keys with null '
      'newPassword', () async {
    final FakeApiClient api = FakeApiClient(<String, Object?>{
      'email': 'giulia.e@example.com',
      'message': 'Credenziali aggiornate con successo',
    });

    final String message = await CitizenGUI(api).updateCredentials(
      currentPassword: 'Sole2026',
      newEmail: 'giulia.e@example.com',
    );

    expect(message, 'Credenziali aggiornate con successo');
    final (String method, String path, Object? body) = api.requests.single;
    expect((method, path), ('PUT', '/api/citizen/credentials'));
    expect(body, <String, Object?>{
      'currentPassword': 'Sole2026',
      'newPassword': null,
      'newEmail': 'giulia.e@example.com',
    });
  });

  test('RF_GCI_11 a malformed answer is a system error', () async {
    final FakeApiClient api = FakeApiClient(<String, Object?>{'email': 1});
    final CitizenGUI gui = CitizenGUI(api);

    await expectLater(gui.getProfile(), systemError);
    await expectLater(
      gui.updateProfile(firstName: 'Giulia', lastName: 'Esposito'),
      systemError,
    );
    await expectLater(
      gui.updateCredentials(currentPassword: 'x', newPassword: 'Luna2027'),
      systemError,
    );

    api.answer = <Object?>[];
    await expectLater(gui.getProfile(), systemError);
    api.answer = <String, Object?>{
      'firstName': 'Giulia',
      'lastName': null,
      'email': 'giulia@example.com',
    };
    await expectLater(gui.getProfile(), systemError);
    api.answer = <String, Object?>{
      'firstName': 'Giulia',
      'lastName': 'Esposito',
      'email': 'giulia@example.com',
      'iseeBand': 3,
    };
    await expectLater(gui.getProfile(), systemError);
  });
}
