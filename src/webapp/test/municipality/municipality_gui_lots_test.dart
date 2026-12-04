/// Issue #46: the lot calls of [MunicipalityGUI] (RF_GCO_6).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] that records the requests and answers with [response].
class _RecordingApi extends ApiClient {
  _RecordingApi([this.response]) : super(baseUrl: 'http://localhost');

  final dynamic response;

  /// Method and path of every request, e.g. `GET /api/...`.
  final List<String> requests = <String>[];

  /// Body of every POST or PUT request.
  final List<Object> bodies = <Object>[];

  @override
  Future<dynamic> get(String path) async {
    requests.add('GET $path');
    return response;
  }

  @override
  Future<dynamic> post(String path, Object body) async {
    requests.add('POST $path');
    bodies.add(body);
    return response;
  }

  @override
  Future<dynamic> put(String path, Object body) async {
    requests.add('PUT $path');
    bodies.add(body);
    return response;
  }

  @override
  Future<dynamic> delete(String path) async {
    requests.add('DELETE $path');
    return null;
  }
}

/// A lot as the backend returns it.
const Map<String, Object?> lotJson = <String, Object?>{
  'id': 4,
  'name': 'Lotto Nord',
  'memberCount': 2,
  'totalPowerKwp': 7.5,
  'latitude': 40.96,
  'longitude': 14.54,
  'status': 'OPEN',
  'offersClosingDate': '2027-02-15',
  'packages': <Object?>[
    <String, Object?>{'id': 1, 'name': 'Solo impianto'},
  ],
  'hasOffers': false,
  'enrollmentIds': <Object?>[11, 12],
};

/// `GET /api/municipality/campaigns/3/lots` of "Cicciano Solare".
const Map<String, Object?> lotsJson = <String, Object?>{
  'campaign': <String, Object?>{
    'id': 3,
    'name': 'Cicciano Solare',
    'status': 'OPEN',
    'closingDate': '2027-01-31',
  },
  'lots': <Object?>[lotJson],
  'enrollments': <Object?>[
    <String, Object?>{
      'id': 11,
      'enrollmentDate': '2026-11-12',
      'packageId': 1,
      'package': 'Solo impianto',
      'address': 'Via Roma 1, Cicciano',
      'lotId': 4,
      'latitude': 40.96,
      'longitude': 14.54,
      'systemSize': 3,
    },
    <String, Object?>{
      'id': 13,
      'enrollmentDate': '2026-11-13',
      'packageId': 2,
      'package': 'Impianto + batteria',
      'address': '',
      'lotId': null,
      'latitude': null,
      'longitude': null,
      'systemSize': null,
    },
  ],
};

void main() {
  test('RF_GCO_6 listCampaignLots reads the campaign, its lots and its '
      'enrollments', () async {
    final _RecordingApi api = _RecordingApi(lotsJson);

    final CampaignLotsData data = await MunicipalityGUI(api)
        .listCampaignLots(3);

    expect(api.requests, <String>['GET /api/municipality/campaigns/3/lots']);
    expect(data.campaign.id, 3);
    expect(data.campaign.name, 'Cicciano Solare');
    expect(data.campaign.statusLabel, 'Aperta');
    expect(data.campaign.isCancelled, isFalse);
    expect(data.campaign.closingDate, DateTime(2027, 1, 31));
    final ManagedLot lot = data.lots.single;
    expect(lot.id, 4);
    expect(lot.name, 'Lotto Nord');
    expect(lot.memberCount, 2);
    expect(lot.totalPowerKwp, 7.5);
    expect(lot.latitude, 40.96);
    expect(lot.longitude, 14.54);
    expect(lot.offersClosingDate, DateTime(2027, 2, 15));
    expect(lot.packages.single.id, 1);
    expect(lot.packages.single.name, 'Solo impianto');
    expect(lot.hasOffers, isFalse);
    expect(lot.enrollmentIds, <int>[11, 12]);
    expect(lot.isOpen, isTrue);
    expect(lot.isEditable, isTrue);
    final LotEnrollment inLot = data.enrollments.first;
    expect(inLot.id, 11);
    expect(inLot.enrollmentDate, DateTime(2026, 11, 12));
    expect(inLot.packageId, 1);
    expect(inLot.package, 'Solo impianto');
    expect(inLot.address, 'Via Roma 1, Cicciano');
    expect(inLot.lotId, 4);
    expect(inLot.isFree, isFalse);
    expect(inLot.hasLocation, isTrue);
    expect(inLot.systemSize, 3.0);
    final LotEnrollment free = data.enrollments.last;
    expect(free.isFree, isTrue);
    expect(free.hasLocation, isFalse);
    expect(free.systemSize, isNull);
    expect(free.address, '');
  });

  test('RF_GCO_6 a lot with offers or closed is not editable', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{
      ...lotsJson,
      'lots': <Object?>[
        <String, Object?>{...lotJson, 'hasOffers': true},
        <String, Object?>{...lotJson, 'id': 5, 'status': 'CLOSED'},
      ],
    });

    final List<ManagedLot> lots = (await MunicipalityGUI(
      api,
    ).listCampaignLots(3)).lots;

    expect(lots.map((ManagedLot lot) => lot.isEditable), <bool>[false, false]);
    expect(lots.last.isOpen, isFalse);
  });

  test('RF_GCO_6 a malformed lots response is a system error', () async {
    for (final Object? body in <Object?>[
      <Object?>[],
      <String, Object?>{...lotsJson, 'lots': null},
      <String, Object?>{
        ...lotsJson,
        'lots': <Object?>[
          <String, Object?>{
            ...lotJson,
            'enrollmentIds': <Object?>['11'],
          },
        ],
      },
      <String, Object?>{
        ...lotsJson,
        'enrollments': <Object?>[
          <String, Object?>{'id': 1, 'enrollmentDate': 'ieri'},
        ],
      },
    ]) {
      await expectLater(
        MunicipalityGUI(_RecordingApi(body)).listCampaignLots(3),
        throwsA(
          isA<ApiException>().having(
            (ApiException error) => error.message,
            'message',
            ApiClient.systemErrorMessage,
          ),
        ),
        reason: '$body',
      );
    }
  });

  test('RF_GCO_6 createLot sends the name, the enrollments and the date as '
      'YYYY-MM-DD', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{
      ...lotJson,
      'message': 'Lotto creato con successo',
    });

    final LotSaved saved = await MunicipalityGUI(api).createLot(
      3,
      LotData(
        name: 'Lotto Nord',
        enrollmentIds: const <int>[11, 12],
        offersClosingDate: DateTime(2027, 2, 5),
      ),
    );

    expect(api.requests, <String>['POST /api/municipality/campaigns/3/lots']);
    expect(api.bodies.single, <String, Object?>{
      'name': 'Lotto Nord',
      'enrollmentIds': <int>[11, 12],
      'offersClosingDate': '2027-02-05',
    });
    expect(saved.message, 'Lotto creato con successo');
    expect(saved.lot.id, 4);
  });

  test('RF_GCO_6 createLot sends empty fields too, so that the backend '
      'reports them', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{
      ...lotJson,
      'message': 'Lotto creato con successo',
    });

    await MunicipalityGUI(api).createLot(
      3,
      const LotData(name: '', enrollmentIds: <int>[], offersClosingDate: null),
    );

    expect(api.bodies.single, <String, Object?>{
      'name': '',
      'enrollmentIds': <int>[],
      'offersClosingDate': null,
    });
  });

  test('RF_GCO_6 updateLot sends the enrollments and the date, without the '
      'name', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{
      ...lotJson,
      'message': 'Lotto aggiornato con successo',
    });

    final LotSaved saved = await MunicipalityGUI(api).updateLot(
      4,
      LotData(
        name: 'Lotto Nord',
        enrollmentIds: const <int>[12],
        offersClosingDate: DateTime(2027, 3, 1),
      ),
    );

    expect(api.requests, <String>['PUT /api/municipality/lots/4']);
    expect(api.bodies.single, <String, Object?>{
      'enrollmentIds': <int>[12],
      'offersClosingDate': '2027-03-01',
    });
    expect(saved.message, 'Lotto aggiornato con successo');
  });

  test('RF_GCO_6 a write without the message is a system error', () async {
    await expectLater(
      MunicipalityGUI(_RecordingApi(lotJson)).updateLot(
        4,
        const LotData(
          name: '',
          enrollmentIds: <int>[11],
          offersClosingDate: null,
        ),
      ),
      throwsA(isA<ApiException>()),
    );
  });

  test('RF_GCO_6 deleteLot calls DELETE on the lot', () async {
    final _RecordingApi api = _RecordingApi();

    await MunicipalityGUI(api).deleteLot(4);

    expect(api.requests, <String>['DELETE /api/municipality/lots/4']);
  });
}
