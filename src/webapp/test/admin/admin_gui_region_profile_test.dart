import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/admin/admin_gui.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] that records the requests and answers with [response].
class _RecordingApi extends ApiClient {
  _RecordingApi(this.response) : super(baseUrl: 'http://localhost');

  final dynamic response;
  final List<(String, String, Object?)> requests =
      <(String, String, Object?)>[];

  @override
  Future<dynamic> post(String path, Object body) async {
    requests.add(('POST', path, body));
    return response;
  }

  @override
  Future<dynamic> put(String path, Object body) async {
    requests.add(('PUT', path, body));
    return response;
  }
}

const RegionData data = RegionData(
  name: 'Regione Campania - Giunta',
  email: 'giunta.campania@example.com',
);

Matcher isSystemError() => isA<ApiException>().having(
  (error) => error.code,
  'code',
  ApiClient.internalErrorCode,
);

void main() {
  test('RF_GA_2 updateRegion sends the form to the region and returns the '
      'message', () async {
    final _RecordingApi api = _RecordingApi({
      'id': 1,
      'name': 'Regione Campania - Giunta',
      'email': 'giunta.campania@example.com',
      'message': 'Regione aggiornata con successo',
    });

    final String message = await AdminGUI(api).updateRegion(1, data);

    final (String method, String path, Object? body) = api.requests.single;
    expect(method, 'PUT');
    expect(path, '/api/admin/regions/1');
    expect(body, {
      'name': 'Regione Campania - Giunta',
      'email': 'giunta.campania@example.com',
    });
    expect(message, 'Regione aggiornata con successo');
  });

  for (final dynamic response in <dynamic>[
    null,
    <dynamic>[],
    {'id': 1},
    {'message': 2},
  ]) {
    test('RF_GA_2 updateRegion refuses the response $response', () {
      expect(
        AdminGUI(_RecordingApi(response)).updateRegion(1, data),
        throwsA(isSystemError()),
      );
    });
  }

  test(
    'RF_GA_2 regenerateRegionCredentials reads the new credentials',
    () async {
      final _RecordingApi api = _RecordingApi({
        'regionId': 1,
        'username': 'regione.campania@example.com',
        'password': 'Nw4!kQ8z#Lp2',
        'message': 'Nuove credenziali generate con successo',
      });

      final RegionRegistered credentials = await AdminGUI(api)
          .regenerateRegionCredentials(1);

      final (String method, String path, Object? body) = api.requests.single;
      expect(method, 'POST');
      expect(path, '/api/admin/regions/1/credentials');
      expect(body, isEmpty);
      expect(credentials.regionId, 1);
      expect(credentials.username, 'regione.campania@example.com');
      expect(credentials.password, 'Nw4!kQ8z#Lp2');
      expect(credentials.message, 'Nuove credenziali generate con successo');
    },
  );

  for (final dynamic response in <dynamic>[
    null,
    {'regionId': 1, 'username': 'u', 'message': 'm'},
    {'regionId': '1', 'username': 'u', 'password': 'p', 'message': 'm'},
  ]) {
    test('RF_GA_2 regenerateRegionCredentials refuses the response '
        '$response', () {
      expect(
        AdminGUI(_RecordingApi(response)).regenerateRegionCredentials(1),
        throwsA(isSystemError()),
      );
    });
  }
}
