import 'dart:convert';

import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Every request the fake server received.
final List<http.Request> requests = <http.Request>[];

UserGUI guiAnswering(
  http.Response Function(http.Request request) answer, {
  Session? session,
}) {
  final MockClient client = MockClient((request) async {
    requests.add(request);
    return answer(request);
  });
  return UserGUI(
    ApiClient(baseUrl: 'http://api.test', client: client),
    session ?? Session(),
  );
}

http.Response json(Object body, int status) => http.Response(
  jsonEncode(body),
  status,
  headers: <String, String>{'content-type': 'application/json'},
);

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues(<String, Object>{});
    requests.clear();
  });

  test('RF_GU_1 login posts the credentials and saves the session', () async {
    final UserGUI gui = guiAnswering(
      (_) => json(<String, Object>{
        'token': 'abc',
        'role': 'CITIZEN',
        'userId': 4,
      }, 200),
    );

    final String role = await gui.login('giulia@example.com', 'secret');

    expect(role, 'CITIZEN');
    expect(requests.single.method, 'POST');
    expect(requests.single.url.path, '/api/user/login');
    expect(jsonDecode(requests.single.body), <String, String>{
      'username': 'giulia@example.com',
      'password': 'secret',
    });
    expect(gui.api.token, 'abc');
    final Session restored = Session();
    await restored.load();
    expect(restored.token, 'abc');
    expect(restored.role, 'CITIZEN');
    expect(restored.userId, 4);
  });

  test('RF_GU_1 admin login has no user id', () async {
    final UserGUI gui = guiAnswering(
      (_) => json(<String, Object?>{
        'token': 'abc',
        'role': 'ADMIN',
        'userId': null,
      }, 200),
    );

    await gui.login('admin@example.com', 'secret');

    expect(gui.session.userId, isNull);
    expect(gui.session.role, 'ADMIN');
  });

  test(
    'RF_GU_1 wrong credentials throw the API error and keep no session',
    () async {
      final UserGUI gui = guiAnswering(
        (_) => json(<String, Object>{
          'error': <String, Object>{
            'code': 'UNAUTHORIZED',
            'message': 'Credenziali non valide',
            'fields': <String>[],
          },
        }, 401),
      );

      await expectLater(
        gui.login('giulia@example.com', 'wrong'),
        throwsA(
          isA<ApiException>().having(
            (e) => e.message,
            'message',
            'Credenziali non valide',
          ),
        ),
      );
      expect(gui.session.isLoggedIn, isFalse);
      expect(gui.api.token, isNull);
    },
  );

  test('RF_GU_1 a malformed answer is a system error', () async {
    final UserGUI gui = guiAnswering(
      (_) => json(<String, Object>{'token': 5, 'role': 'CITIZEN'}, 200),
    );

    await expectLater(
      gui.login('giulia@example.com', 'secret'),
      throwsA(
        isA<ApiException>().having(
          (e) => e.code,
          'code',
          ApiClient.internalErrorCode,
        ),
      ),
    );
    expect(gui.session.isLoggedIn, isFalse);
  });

  for (final MapEntry<String, Map<String, Object?>> answer
      in <String, Map<String, Object?>>{
        'without userId': <String, Object?>{'token': 'abc', 'role': 'CITIZEN'},
        'of a citizen with a null userId': <String, Object?>{
          'token': 'abc',
          'role': 'CITIZEN',
          'userId': null,
        },
        'of the admin with a userId': <String, Object?>{
          'token': 'abc',
          'role': 'ADMIN',
          'userId': 1,
        },
      }.entries) {
    test('RF_GU_1 a login answer ${answer.key} is a system error', () async {
      final UserGUI gui = guiAnswering((_) => json(answer.value, 200));

      await expectLater(
        gui.login('giulia@example.com', 'secret'),
        throwsA(
          isA<ApiException>().having(
            (e) => e.code,
            'code',
            ApiClient.internalErrorCode,
          ),
        ),
      );
      expect(gui.session.isLoggedIn, isFalse);
      expect(gui.api.token, isNull);
    });
  }

  test('RF_GU_1 the client starts with the saved token', () {
    final UserGUI gui = guiAnswering(
      (_) => http.Response('', 204),
      session: Session(token: 'saved', role: 'CITIZEN'),
    );

    expect(gui.api.token, 'saved');
  });

  test('RF_GU_4 logout calls the backend and clears the session', () async {
    final Session session = Session(token: 'abc', role: 'CITIZEN', userId: 4);
    await session.save();
    final UserGUI gui = guiAnswering(
      (_) => http.Response('', 204),
      session: session,
    );

    await gui.logout();

    expect(requests.single.url.path, '/api/user/logout');
    expect(requests.single.headers['Authorization'], 'Bearer abc');
    expect(gui.api.token, isNull);
    expect(session.isLoggedIn, isFalse);
    final Session restored = Session();
    await restored.load();
    expect(restored.isLoggedIn, isFalse);
    expect(restored.userId, isNull);
  });

  test(
    'RF_GU_4 logout clears the session even when the server fails',
    () async {
      final Session session = Session(token: 'abc', role: 'CITIZEN');
      final UserGUI gui = guiAnswering(
        (_) => throw http.ClientException('no connection'),
        session: session,
      );

      await gui.logout();

      expect(session.isLoggedIn, isFalse);
      expect(gui.api.token, isNull);
    },
  );

  test('RF_GU_4 logout without a token sends nothing', () async {
    final UserGUI gui = guiAnswering((_) => http.Response('', 204));

    await gui.logout();

    expect(requests, isEmpty);
  });

  test('RF_GU_1 me reads the citizen profile', () async {
    final UserGUI gui = guiAnswering(
      (_) => json(<String, Object>{
        'role': 'CITIZEN',
        'userId': 1,
        'firstName': 'Giulia',
        'lastName': 'Esposito',
        'email': 'giulia@example.com',
        'municipality': 'Cicciano',
        'province': 'NA',
      }, 200),
      session: Session(token: 'abc', role: 'CITIZEN'),
    );

    final UserProfile profile = await gui.me();

    expect(requests.single.method, 'GET');
    expect(requests.single.url.path, '/api/user/me');
    expect(requests.single.headers['Authorization'], 'Bearer abc');
    expect(profile.fullName, 'Giulia Esposito');
    expect(profile.initials, 'GE');
    expect(profile.email, 'giulia@example.com');
    expect(profile.municipalityLabel, 'Cicciano (NA)');
  });

  test('RF_GU_1 me of another role has no citizen data', () async {
    final UserGUI gui = guiAnswering(
      (_) => json(<String, Object?>{'role': 'ADMIN', 'userId': null}, 200),
    );

    final UserProfile profile = await gui.me();

    expect(profile.role, 'ADMIN');
    expect(profile.fullName, '');
    expect(profile.municipalityLabel, isNull);
  });

  test('RF_GU_1 a malformed me answer is a system error', () async {
    final UserGUI gui = guiAnswering(
      (_) => json(<String, Object>{'userId': 'x'}, 200),
    );

    await expectLater(
      gui.me(),
      throwsA(
        isA<ApiException>().having(
          (e) => e.code,
          'code',
          ApiClient.internalErrorCode,
        ),
      ),
    );
  });

  for (final MapEntry<String, Map<String, Object?>> answer
      in <String, Map<String, Object?>>{
        'without userId': <String, Object?>{'role': 'CITIZEN'},
        'of a citizen with a null userId': <String, Object?>{
          'role': 'CITIZEN',
          'userId': null,
        },
        'of the admin with a userId': <String, Object?>{
          'role': 'ADMIN',
          'userId': 1,
        },
      }.entries) {
    test('RF_GU_1 a me answer ${answer.key} is a system error', () async {
      final UserGUI gui = guiAnswering(
        (_) => json(answer.value, 200),
        session: Session(token: 'abc', role: 'CITIZEN'),
      );

      await expectLater(
        gui.me(),
        throwsA(
          isA<ApiException>().having(
            (e) => e.code,
            'code',
            ApiClient.internalErrorCode,
          ),
        ),
      );
    });
  }
}
