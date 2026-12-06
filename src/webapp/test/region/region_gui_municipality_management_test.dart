import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/region/region_gui.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] that records the requests and answers with [response].
class _RecordingApi extends ApiClient {
  _RecordingApi(this.response) : super(baseUrl: 'http://localhost');

  final dynamic response;
  final List<(String, String, Object?)> requests =
      <(String, String, Object?)>[];

  @override
  Future<dynamic> put(String path, Object body) async {
    requests.add(('PUT', path, body));
    return response;
  }

  @override
  Future<dynamic> post(String path, Object body) async {
    requests.add(('POST', path, body));
    return response;
  }
}

/// [ApiClient] whose `GET` answers with [response] (issue #74).
class _ListApi extends ApiClient {
  _ListApi(this.response) : super(baseUrl: 'http://localhost');

  final dynamic response;

  @override
  Future<dynamic> get(String path) async => response;
}

Map<String, Object?> _cicciano({Object? active, bool withActive = true}) =>
    <String, Object?>{
      'id': 1,
      'name': 'Cicciano',
      'province': 'NA',
      'email': 'comune.cicciano@example.com',
      if (withActive) 'active': active,
    };

const MunicipalityData data = MunicipalityData(
  name: 'Cicciano Nuova',
  province: 'NA',
  email: 'protocollo.cicciano@pec.it',
);

Matcher get _systemError => throwsA(
  isA<ApiException>().having(
    (error) => error.code,
    'code',
    ApiClient.internalErrorCode,
  ),
);

void main() {
  test('RF_GR_1 updateMunicipality sends the form to the municipality and '
      'returns the message', () async {
    final _RecordingApi api = _RecordingApi({
      'id': 1,
      'name': 'Cicciano Nuova',
      'province': 'NA',
      'email': 'protocollo.cicciano@pec.it',
      'message': 'Comune aggiornato con successo',
    });

    final String message = await RegionGUI(api).updateMunicipality(1, data);

    final (String method, String path, Object? body) = api.requests.single;
    expect(method, 'PUT');
    expect(path, '/api/region/municipalities/1');
    expect(body, {
      'name': 'Cicciano Nuova',
      'province': 'NA',
      'email': 'protocollo.cicciano@pec.it',
    });
    expect(message, 'Comune aggiornato con successo');
  });

  for (final dynamic response in <dynamic>[
    null,
    <dynamic>[],
    {'id': 1},
    {'message': 2},
  ]) {
    test('RF_GR_1 updateMunicipality refuses the response $response', () {
      expect(
        RegionGUI(_RecordingApi(response)).updateMunicipality(1, data),
        _systemError,
      );
    });
  }

  test('RF_GR_2 regenerateMunicipalityCredentials posts to the credentials '
      'of the municipality and returns them', () async {
    final _RecordingApi api = _RecordingApi({
      'municipalityId': 1,
      'username': 'comune.cicciano@example.com',
      'password': 'Qr7#vN3x!Kb5',
      'message': 'Nuove credenziali generate',
    });

    final MunicipalityRegistered credentials = await RegionGUI(api)
        .regenerateMunicipalityCredentials(1);

    final (String method, String path, Object? body) = api.requests.single;
    expect(method, 'POST');
    expect(path, '/api/region/municipalities/1/credentials');
    expect(body, isEmpty);
    expect(credentials.municipalityId, 1);
    expect(credentials.username, 'comune.cicciano@example.com');
    expect(credentials.password, 'Qr7#vN3x!Kb5');
    expect(credentials.message, 'Nuove credenziali generate');
  });

  for (final dynamic response in <dynamic>[
    null,
    <dynamic>[],
    {'municipalityId': 1, 'username': 'u', 'password': 'p'},
    {'municipalityId': '1', 'username': 'u', 'password': 'p', 'message': 'm'},
    {'municipalityId': 1, 'username': 'u', 'password': 2, 'message': 'm'},
  ]) {
    test('RF_GR_2 regenerateMunicipalityCredentials refuses the response '
        '$response', () {
      expect(
        RegionGUI(_RecordingApi(response)).regenerateMunicipalityCredentials(1),
        _systemError,
      );
    });
  }

  for (final (String action, String message) in <(String, String)>[
    ('disable', 'Comune disabilitato'),
    ('enable', 'Comune riabilitato'),
  ]) {
    test('RF_GR_3 ${action}Municipality posts to /$action of the '
        'municipality and returns the message', () async {
      final _RecordingApi api = _RecordingApi({
        'id': 1,
        'active': action == 'enable',
        'message': message,
      });
      final RegionGUI gui = RegionGUI(api);

      final String result = action == 'disable'
          ? await gui.disableMunicipality(1)
          : await gui.enableMunicipality(1);

      final (String method, String path, Object? body) = api.requests.single;
      expect(method, 'POST');
      expect(path, '/api/region/municipalities/1/$action');
      expect(body, isEmpty);
      expect(result, message);
    });
  }

  for (final dynamic response in <dynamic>[
    null,
    <dynamic>[],
    {'id': 1, 'active': false},
    {'message': false},
  ]) {
    test('RF_GR_3 disableMunicipality and enableMunicipality refuse the '
        'response $response', () {
      final RegionGUI gui = RegionGUI(_RecordingApi(response));
      expect(gui.disableMunicipality(1), _systemError);
      expect(gui.enableMunicipality(1), _systemError);
    });
  }

  test('RF_GR_3 listMunicipalities reads active, true when missing', () async {
    final List<MunicipalitySummary> listed = await RegionGUI(
      _ListApi([
        _cicciano(active: false),
        {..._cicciano(active: true), 'id': 2},
        {..._cicciano(withActive: false), 'id': 3},
      ]),
    ).listMunicipalities();

    expect(listed.map((m) => (m.id, m.active)), [
      (1, false),
      (2, true),
      (3, true),
    ]);
  });

  for (final Object? active in <Object?>[null, 'false', 0]) {
    test('RF_GR_3 listMunicipalities refuses active $active', () {
      expect(
        RegionGUI(_ListApi([_cicciano(active: active)])).listMunicipalities(),
        _systemError,
      );
    });
  }

  test('RF_GR_3 a MunicipalitySummary is active unless told otherwise', () {
    const MunicipalitySummary municipality = MunicipalitySummary(
      id: 1,
      name: 'Cicciano',
      province: 'NA',
      email: 'comune.cicciano@example.com',
    );

    expect(municipality.active, isTrue);
  });
}
