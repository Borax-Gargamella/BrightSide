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
}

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
}
