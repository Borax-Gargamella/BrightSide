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

const InstallerData data = InstallerData(
  companyName: 'SoleSud S.r.l.',
  vatNumber: '05218790652',
  certifiedEmail: 'solesud@pec.it',
  contactPerson: 'Vincenzo Esposito',
  operatingArea: 'Salerno',
);

void main() {
  test('RF_GR_4 registerInstaller sends the form in camelCase and reads the '
      'credentials', () async {
    final _RecordingApi api = _RecordingApi({
      'installerId': 3,
      'username': 'solesud@pec.it',
      'password': 'Xk7#pQ2m!aR9',
      'message': 'Azienda registrata con successo',
    });

    final InstallerRegistered registered = await RegionGUI(api)
        .registerInstaller(data);

    final (String method, String path, Object? body) = api.requests.single;
    expect(method, 'POST');
    expect(path, '/api/region/installers');
    expect(body, {
      'companyName': 'SoleSud S.r.l.',
      'vatNumber': '05218790652',
      'certifiedEmail': 'solesud@pec.it',
      'contactPerson': 'Vincenzo Esposito',
      'operatingArea': 'Salerno',
    });
    expect(registered.installerId, 3);
    expect(registered.username, 'solesud@pec.it');
    expect(registered.password, 'Xk7#pQ2m!aR9');
    expect(registered.message, 'Azienda registrata con successo');
  });

  test('RF_GR_4 an area not chosen is sent as null', () {
    const InstallerData noArea = InstallerData(
      companyName: 'A',
      vatNumber: 'B',
      certifiedEmail: 'C',
      contactPerson: 'D',
      operatingArea: null,
    );

    expect(noArea.toJson()['operatingArea'], isNull);
    expect(noArea.toJson().containsKey('operatingArea'), isTrue);
  });

  test('RF_GR_4 listInstallers reads the installers', () async {
    final _RecordingApi api = _RecordingApi([
      {
        'id': 1,
        'companyName': 'SoleSud S.r.l.',
        'vatNumber': '01234567890',
        'certifiedEmail': 'solesud@pec.example.com',
        'contactPerson': 'Vincenzo',
        'operatingArea': 'Campania',
      },
    ]);

    final List<InstallerSummary> installers = await RegionGUI(api)
        .listInstallers();

    expect(api.requests.single, ('GET', '/api/region/installers', null));
    final InstallerSummary installer = installers.single;
    expect(installer.id, 1);
    expect(installer.companyName, 'SoleSud S.r.l.');
    expect(installer.vatNumber, '01234567890');
    expect(installer.certifiedEmail, 'solesud@pec.example.com');
    expect(installer.contactPerson, 'Vincenzo');
    expect(installer.operatingArea, 'Campania');
    expect(installer.operatingAreaLabel, 'Campania - Tutte le province');
  });

  test('RF_GR_4 an unknown area keeps its name as label', () {
    expect(OperatingAreas.labelOf('Napoli'), 'Provincia di Napoli');
    expect(OperatingAreas.labelOf('Roma'), 'Roma');
  });

  for (final (String name, dynamic response) in <(String, dynamic)>[
    ('not an object', [1]),
    (
      'without the password',
      {'installerId': 3, 'username': 'a', 'message': 'm'},
    ),
    (
      'with an id that is not a number',
      {'installerId': '3', 'username': 'a', 'password': 'p', 'message': 'm'},
    ),
  ]) {
    test('RF_GR_4 a registration response $name is a system error', () {
      expect(
        RegionGUI(_RecordingApi(response)).registerInstaller(data),
        throwsA(
          isA<ApiException>().having(
            (error) => error.code,
            'code',
            ApiClient.internalErrorCode,
          ),
        ),
      );
    });
  }

  for (final (String name, dynamic response) in <(String, dynamic)>[
    ('not a list', {'id': 1}),
    ('with an item that is not an object', ['x']),
    (
      'with a missing field',
      [
        {
          'id': 1,
          'companyName': 'A',
          'vatNumber': 'B',
          'certifiedEmail': 'C',
          'contactPerson': 'D',
        },
      ],
    ),
  ]) {
    test('RF_GR_4 a list response $name is a system error', () {
      expect(
        RegionGUI(_RecordingApi(response)).listInstallers(),
        throwsA(
          isA<ApiException>().having(
            (error) => error.code,
            'code',
            ApiClient.internalErrorCode,
          ),
        ),
      );
    });
  }
}
