import 'dart:convert';

import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  const forbidden = {
    'error': {
      'code': 'FORBIDDEN',
      'message': 'Operazione non consentita',
      'fields': <String>[],
    },
  };

  ApiClient clientAnswering(int status, Object? body) => ApiClient(
    baseUrl: 'https://api.test',
    client: MockClient(
      (request) async => http.Response.bytes(
        utf8.encode(jsonEncode(body)),
        status,
        headers: {'content-type': 'application/json; charset=utf-8'},
      ),
    ),
  );

  test(
    'RNF_AF_2 onError receives the ApiException before it is thrown',
    () async {
      final api = clientAnswering(403, forbidden);
      final received = <ApiException>[];
      api.onError = received.add;

      ApiException? thrown;
      try {
        await api.get('/api/region/installers');
      } on ApiException catch (error) {
        // The listener has already run when the caller gets the error.
        expect(received, hasLength(1));
        thrown = error;
      }

      expect(thrown, isNotNull);
      expect(received.single, same(thrown));
      expect(thrown!.code, ApiClient.forbiddenCode);
      expect(thrown.message, 'Operazione non consentita');
    },
  );

  test('RNF_AF_2 onError receives the network errors too', () async {
    final api = ApiClient(
      baseUrl: 'https://api.test',
      client: MockClient((request) async => throw http.ClientException('x')),
    );
    final received = <ApiException>[];
    api.onError = received.add;

    await expectLater(
      api.delete('/api/municipality/lots/1'),
      throwsA(isA<ApiException>()),
    );

    expect(received.single.code, ApiClient.networkErrorCode);
  });

  test('RNF_AF_2 onError is not called for a success', () async {
    final api = clientAnswering(200, {'status': 'ok'});
    final received = <ApiException>[];
    api.onError = received.add;

    expect(await api.get('/api/health'), {'status': 'ok'});
    expect(received, isEmpty);
  });

  test(
    'RNF_AF_2 without onError the ApiException is thrown as before',
    () async {
      final api = clientAnswering(403, forbidden);

      expect(api.onError, isNull);
      await expectLater(
        api.post('/api/admin/regions', const {}),
        throwsA(
          isA<ApiException>()
              .having((error) => error.code, 'code', ApiClient.forbiddenCode)
              .having(
                (error) => error.message,
                'message',
                'Operazione non consentita',
              ),
        ),
      );
    },
  );
}
