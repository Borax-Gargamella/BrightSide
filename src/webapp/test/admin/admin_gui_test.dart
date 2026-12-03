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
  Future<dynamic> get(String path) async {
    requests.add(('GET', path, null));
    return response;
  }

  @override
  Future<dynamic> post(String path, Object body) async {
    requests.add(('POST', path, body));
    return response;
  }
}

const RegionData data = RegionData(
  name: 'Regione Lazio',
  email: 'regione.lazio@example.com',
);

Matcher isSystemError() => isA<ApiException>().having(
  (error) => error.code,
  'code',
  ApiClient.internalErrorCode,
);

void main() {
  test(
    'RF_GA_1 createRegion sends the form and reads the credentials',
    () async {
      final _RecordingApi api = _RecordingApi({
        'regionId': 2,
        'username': 'regione.lazio@example.com',
        'password': 'Xk7#pQ2m!aR9',
        'message': 'Regione registrata con successo',
      });

      final RegionRegistered registered = await AdminGUI(api)
          .createRegion(data);

      final (String method, String path, Object? body) = api.requests.single;
      expect(method, 'POST');
      expect(path, '/api/admin/regions');
      expect(body, {
        'name': 'Regione Lazio',
        'email': 'regione.lazio@example.com',
      });
      expect(registered.regionId, 2);
      expect(registered.username, 'regione.lazio@example.com');
      expect(registered.password, 'Xk7#pQ2m!aR9');
      expect(registered.message, 'Regione registrata con successo');
    },
  );

  for (final dynamic response in <dynamic>[
    null,
    <dynamic>[],
    {'regionId': '2', 'username': 'u', 'password': 'p', 'message': 'm'},
    {'regionId': 2, 'username': 'u', 'password': null, 'message': 'm'},
    {'regionId': 2, 'password': 'p', 'message': 'm'},
  ]) {
    test('RF_GA_1 createRegion refuses the response $response', () {
      expect(
        AdminGUI(_RecordingApi(response)).createRegion(data),
        throwsA(isSystemError()),
      );
    });
  }

  test('RF_GA_1 listRegions reads the regions', () async {
    final _RecordingApi api = _RecordingApi([
      {
        'id': 1,
        'name': 'Regione Campania',
        'email': 'regione.campania@example.com',
      },
      {'id': 2, 'name': 'Regione Lazio', 'email': 'regione.lazio@example.com'},
    ]);

    final List<RegionSummary> regions = await AdminGUI(api).listRegions();

    expect(api.requests.single, ('GET', '/api/admin/regions', null));
    expect(regions.map((region) => region.id), [1, 2]);
    expect(regions.first.name, 'Regione Campania');
    expect(regions.first.email, 'regione.campania@example.com');
  });

  for (final dynamic response in <dynamic>[
    null,
    {'id': 1},
    ['Regione Campania'],
    [
      {'id': 1, 'name': 'Regione Campania'},
    ],
    [
      {'id': '1', 'name': 'Regione Campania', 'email': 'e'},
    ],
  ]) {
    test('RF_GA_1 listRegions refuses the response $response', () {
      expect(
        AdminGUI(_RecordingApi(response)).listRegions(),
        throwsA(isSystemError()),
      );
    });
  }
}
