import 'dart:async';
import 'dart:convert';

import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:mockito/annotations.dart';
import 'package:mockito/mockito.dart';

import 'api_client_test.mocks.dart';

@GenerateMocks([http.Client])
void main() {
  const baseUrl = 'https://api.test';

  late MockClient httpClient;
  late ApiClient apiClient;

  http.Response jsonResponse(Object? body, int status) => http.Response.bytes(
    utf8.encode(jsonEncode(body)),
    status,
    headers: {'content-type': 'application/json; charset=utf-8'},
  );

  Map<String, dynamic> errorBody(
    String code,
    String message, [
    List<String> fields = const [],
  ]) => {
    'error': {'code': code, 'message': message, 'fields': fields},
  };

  void whenGet(Future<http.Response> Function(Invocation) answer) {
    when(httpClient.get(any, headers: anyNamed('headers'))).thenAnswer(answer);
  }

  Map<String, String> sentGetHeaders() =>
      verify(httpClient.get(any, headers: captureAnyNamed('headers')))
              .captured
              .single
          as Map<String, String>;

  setUp(() {
    httpClient = MockClient();
    apiClient = ApiClient(baseUrl: baseUrl, client: httpClient);
  });

  group('success', () {
    test('get returns the decoded JSON body', () async {
      whenGet((_) async => jsonResponse({'status': 'ok'}, 200));

      final result = await apiClient.get('/api/health');

      expect(result, {'status': 'ok'});
      verify(
        httpClient.get(
          Uri.parse('$baseUrl/api/health'),
          headers: anyNamed('headers'),
        ),
      ).called(1);
    });

    test('post sends the body as JSON and returns the response', () async {
      when(
        httpClient.post(
          any,
          headers: anyNamed('headers'),
          body: anyNamed('body'),
        ),
      ).thenAnswer((_) async => jsonResponse({'id': 1}, 201));

      final result = await apiClient.post('/api/campaigns', {'name': 'Città'});

      expect(result, {'id': 1});
      final captured = verify(
        httpClient.post(
          Uri.parse('$baseUrl/api/campaigns'),
          headers: captureAnyNamed('headers'),
          body: captureAnyNamed('body'),
        ),
      ).captured;
      final headers = captured[0] as Map<String, String>;
      expect(headers['Content-Type'], startsWith('application/json'));
      expect(jsonDecode(captured[1] as String), {'name': 'Città'});
    });

    test('put sends the body as JSON and returns the response', () async {
      when(
        httpClient.put(
          any,
          headers: anyNamed('headers'),
          body: anyNamed('body'),
        ),
      ).thenAnswer((_) async => jsonResponse({'id': 1, 'name': 'B'}, 200));

      final result = await apiClient.put('/api/campaigns/1', {'name': 'B'});

      expect(result, {'id': 1, 'name': 'B'});
      final body = verify(
        httpClient.put(
          Uri.parse('$baseUrl/api/campaigns/1'),
          headers: anyNamed('headers'),
          body: captureAnyNamed('body'),
        ),
      ).captured.single;
      expect(jsonDecode(body as String), {'name': 'B'});
    });

    test('delete with an empty response returns null', () async {
      when(httpClient.delete(any, headers: anyNamed('headers')))
          .thenAnswer((_) async => http.Response('', 204));

      final result = await apiClient.delete('/api/campaigns/1');

      expect(result, isNull);
      verify(
        httpClient.delete(
          Uri.parse('$baseUrl/api/campaigns/1'),
          headers: anyNamed('headers'),
        ),
      ).called(1);
    });

    test('a trailing slash in the base URL is ignored', () async {
      apiClient = ApiClient(baseUrl: '$baseUrl/', client: httpClient);
      whenGet((_) async => jsonResponse({'status': 'ok'}, 200));

      await apiClient.get('api/health');

      verify(
        httpClient.get(
          Uri.parse('$baseUrl/api/health'),
          headers: anyNamed('headers'),
        ),
      ).called(1);
    });
  });

  group('error codes of docs/conventions.md section 4.1', () {
    const cases = [
      (400, 'INVALID_DATA', 'Dati non validi, controllare i campi evidenziati'),
      (400, 'INCONSISTENT_DATES', 'Le date inserite non sono coerenti'),
      (500, 'DATA_PERSISTENCE_ERROR', 'Errore di sistema, riprovare più tardi'),
      (
        502,
        'UNGROUNDED_ANSWER',
        'Informazione non disponibile, contattare gli uffici competenti',
      ),
      (
        503,
        'DATABASE_CONNECTION_ERROR',
        'Impossibile connettersi al database, riprovare più tardi',
      ),
      (404, 'NOT_FOUND', 'Risorsa non trovata'),
      (405, 'METHOD_NOT_ALLOWED', 'Metodo non consentito'),
      (500, 'INTERNAL_ERROR', 'Errore di sistema, riprovare più tardi'),
    ];

    for (final (status, code, message) in cases) {
      test('$status $code becomes an ApiException', () async {
        whenGet((_) async => jsonResponse(errorBody(code, message), status));

        await expectLater(
          apiClient.get('/api/anything'),
          throwsA(
            isA<ApiException>()
                .having((e) => e.code, 'code', code)
                .having((e) => e.message, 'message', message)
                .having((e) => e.fields, 'fields', isEmpty),
          ),
        );
      });
    }

    test('the invalid fields are kept', () async {
      whenGet(
        (_) async => jsonResponse(
          errorBody('INVALID_DATA', 'Compilare il nome', [
            'name',
            'opening_date',
          ]),
          400,
        ),
      );

      await expectLater(
        apiClient.get('/api/anything'),
        throwsA(
          isA<ApiException>().having((e) => e.fields, 'fields', [
            'name',
            'opening_date',
          ]),
        ),
      );
    });

    test(
      'an error without a valid error body becomes INTERNAL_ERROR',
      () async {
        whenGet((_) async => http.Response('<html>Bad Gateway</html>', 502));

        await expectLater(
          apiClient.get('/api/anything'),
          throwsA(
            isA<ApiException>()
                .having((e) => e.code, 'code', 'INTERNAL_ERROR')
                .having(
                  (e) => e.message,
                  'message',
                  'Errore di sistema, riprovare più tardi',
                ),
          ),
        );
      },
    );

    const malformedFields = {
      'without fields': {'code': 'INVALID_DATA', 'message': 'Dati non validi'},
      'with fields that is not a list': {
        'code': 'INVALID_DATA',
        'message': 'Dati non validi',
        'fields': 'name',
      },
      'with a field that is not a string': {
        'code': 'INVALID_DATA',
        'message': 'Dati non validi',
        'fields': ['name', 42],
      },
    };

    for (final MapEntry(key: description, value: error)
        in malformedFields.entries) {
      test('an error body $description becomes INTERNAL_ERROR', () async {
        whenGet((_) async => jsonResponse({'error': error}, 400));

        await expectLater(
          apiClient.get('/api/anything'),
          throwsA(
            isA<ApiException>()
                .having((e) => e.code, 'code', 'INTERNAL_ERROR')
                .having(
                  (e) => e.message,
                  'message',
                  'Errore di sistema, riprovare più tardi',
                )
                .having((e) => e.fields, 'fields', isEmpty),
          ),
        );
      });
    }
  });

  group('network failure', () {
    final networkError = isA<ApiException>()
        .having((e) => e.code, 'code', 'NETWORK_ERROR')
        .having(
          (e) => e.message,
          'message',
          'Impossibile contattare il server, riprovare più tardi',
        );

    test('a connection error becomes NETWORK_ERROR', () async {
      whenGet((_) async => throw http.ClientException('Connection refused'));

      await expectLater(apiClient.get('/api/health'), throwsA(networkError));
    });

    // testWidgets runs on a fake clock, so the 30 s wait takes no real time.
    testWidgets('no response within 30 seconds becomes NETWORK_ERROR', (
      tester,
    ) async {
      whenGet((_) => Completer<http.Response>().future);
      Object? error;
      unawaited(
        apiClient
            .get('/api/health')
            .then<void>((_) {}, onError: (Object e) => error = e),
      );

      await tester.pump(const Duration(seconds: 29));
      expect(error, isNull);

      await tester.pump(const Duration(seconds: 2));
      expect(error, networkError);
    });
  });

  group('access token', () {
    test('no Authorization header before login', () async {
      whenGet((_) async => jsonResponse({}, 200));

      await apiClient.get('/api/health');

      expect(sentGetHeaders().containsKey('Authorization'), isFalse);
    });

    test('Authorization: Bearer header after login', () async {
      whenGet((_) async => jsonResponse({}, 200));
      apiClient.token = 'abc123';

      await apiClient.get('/api/health');

      expect(sentGetHeaders()['Authorization'], 'Bearer abc123');
    });

    test('no Authorization header after logout', () async {
      whenGet((_) async => jsonResponse({}, 200));
      apiClient.token = 'abc123';
      apiClient.token = null;

      await apiClient.get('/api/health');

      expect(sentGetHeaders().containsKey('Authorization'), isFalse);
    });
  });
}
