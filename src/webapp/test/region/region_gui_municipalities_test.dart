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

const MunicipalityData data = MunicipalityData(
  name: "Pomigliano d'Arco",
  province: 'NA',
  email: 'comune.pomigliano@pec.it',
);

Matcher get _systemError => throwsA(
  isA<ApiException>().having(
    (error) => error.code,
    'code',
    ApiClient.internalErrorCode,
  ),
);

void main() {
  test('RF_GR_5 createMunicipality sends the form and reads the '
      'credentials', () async {
    final _RecordingApi api = _RecordingApi({
      'municipalityId': 5,
      'username': 'comune.pomigliano@pec.it',
      'password': 'Mz4!tQ8w#Lp2',
      'message': 'Comune registrato con successo',
    });

    final MunicipalityRegistered registered = await RegionGUI(api)
        .createMunicipality(data);

    final (String method, String path, Object? body) = api.requests.single;
    expect(method, 'POST');
    expect(path, '/api/region/municipalities');
    expect(body, {
      'name': "Pomigliano d'Arco",
      'province': 'NA',
      'email': 'comune.pomigliano@pec.it',
    });
    expect(registered.municipalityId, 5);
    expect(registered.username, 'comune.pomigliano@pec.it');
    expect(registered.password, 'Mz4!tQ8w#Lp2');
    expect(registered.message, 'Comune registrato con successo');
  });

  test('RF_GR_5 a province not chosen is sent as null', () {
    const MunicipalityData noProvince = MunicipalityData(
      name: 'A',
      province: null,
      email: 'B',
    );

    expect(noProvince.toJson()['province'], isNull);
    expect(noProvince.toJson().containsKey('province'), isTrue);
  });

  test('RF_GR_5 listMunicipalities reads the municipalities', () async {
    final _RecordingApi api = _RecordingApi([
      {
        'id': 1,
        'name': 'Cicciano',
        'province': 'NA',
        'email': 'comune.cicciano@example.com',
      },
    ]);

    final List<MunicipalitySummary> municipalities = await RegionGUI(api)
        .listMunicipalities();

    expect(api.requests.single, ('GET', '/api/region/municipalities', null));
    final MunicipalitySummary municipality = municipalities.single;
    expect(municipality.id, 1);
    expect(municipality.name, 'Cicciano');
    expect(municipality.province, 'NA');
    expect(municipality.email, 'comune.cicciano@example.com');
    expect(municipality.provinceLabel, 'Napoli (NA)');
  });

  test('RF_GR_5 the five provinces of Campania, an unknown one keeps its '
      'code', () {
    expect(Provinces.labels.keys, ['AV', 'BN', 'CE', 'NA', 'SA']);
    expect(Provinces.labelOf('SA'), 'Salerno (SA)');
    expect(Provinces.labelOf('RM'), 'RM');
  });

  for (final (String name, dynamic response) in <(String, dynamic)>[
    ('not an object', [1]),
    (
      'without the password',
      {'municipalityId': 5, 'username': 'a', 'message': 'm'},
    ),
    (
      'with an id that is not a number',
      {'municipalityId': '5', 'username': 'a', 'password': 'p', 'message': 'm'},
    ),
  ]) {
    test('RF_GR_5 a malformed creation response $name is a system error', () {
      expect(
        RegionGUI(_RecordingApi(response)).createMunicipality(data),
        _systemError,
      );
    });
  }

  for (final (String name, dynamic response) in <(String, dynamic)>[
    ('not a list', {'id': 1}),
    ('with an item that is not an object', ['x']),
    (
      'with a missing field',
      [
        {'id': 1, 'name': 'Cicciano', 'province': 'NA'},
      ],
    ),
  ]) {
    test('RF_GR_5 a malformed list response $name is a system error', () {
      expect(
        RegionGUI(_RecordingApi(response)).listMunicipalities(),
        _systemError,
      );
    });
  }
}
