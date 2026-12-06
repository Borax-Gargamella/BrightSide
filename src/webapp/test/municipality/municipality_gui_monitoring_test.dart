/// Issue #60: the JSON reading of the monitoring calls of [MunicipalityGUI]
/// (RF_GCO_4), with the responses of the backend of #40–#43.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] that records the GET requests and answers with [response].
class _RecordingApi extends ApiClient {
  _RecordingApi([this.response]) : super(baseUrl: 'http://localhost');

  final dynamic response;

  /// Path of every GET request.
  final List<String> requests = <String>[];

  @override
  Future<dynamic> get(String path) async {
    requests.add(path);
    return response;
  }
}

/// An enrollment of "Cicciano Solare" as the seed returns it.
const Map<String, Object?> enrollmentJson = <String, Object?>{
  'address': 'Via Roma 10, 80033 Cicciano (NA)',
  'enrollmentDate': '2026-11-21',
  'iseeBand': 'LOWER_MIDDLE',
  'package': 'Impianto + batteria',
  'status': 'ACTIVE',
};

/// `GET /api/municipality/campaigns/1/statistics`, as fixed by #41 and #42.
const Map<String, Object?> statisticsJson = <String, Object?>{
  'byStatus': <String, Object?>{'ACTIVE': 10, 'WITHDRAWN': 1},
  'byPackage': <String, Object?>{'Solo impianto': 4, 'Impianto + batteria': 6},
  'lowIseeShare': 0.25,
  'activeEnrollments': 10,
  'minEnrollments': 50,
  'thresholdReached': false,
};

/// A point of `GET /api/municipality/campaigns/1/map` of the seed.
const Map<String, Object?> pointJson = <String, Object?>{
  'latitude': 40.9622,
  'longitude': 14.5378,
  'package': 'Impianto + batteria',
  'status': 'ACTIVE',
};

/// Expects [call] to throw the system error of a malformed response.
Future<void> expectSystemError(Future<Object?> call, Object? body) {
  return expectLater(
    call,
    throwsA(
      isA<ApiException>()
          .having(
            (ApiException error) => error.code,
            'code',
            ApiClient.internalErrorCode,
          )
          .having(
            (ApiException error) => error.message,
            'message',
            ApiClient.systemErrorMessage,
          ),
    ),
    reason: '$body',
  );
}

void main() {
  test(
    'RF_GCO_4 listEnrollments reads the enrollments of the campaign',
    () async {
      final _RecordingApi api = _RecordingApi(<Object?>[
        enrollmentJson,
        <String, Object?>{
          ...enrollmentJson,
          'address': 'Via Fontanelle 19, 80033 Cicciano (NA)',
          'iseeBand': null,
          'package': 'Solo impianto',
          'status': 'WITHDRAWN',
        },
      ]);

      final List<CampaignEnrollment> enrollments = await MunicipalityGUI(api)
          .listEnrollments(1);

      expect(api.requests, <String>[
        '/api/municipality/campaigns/1/enrollments',
      ]);
      expect(enrollments, hasLength(2));
      expect(enrollments.first.enrollmentDate, DateTime(2026, 11, 21));
      expect(enrollments.first.address, 'Via Roma 10, 80033 Cicciano (NA)');
      expect(enrollments.first.package, 'Impianto + batteria');
      expect(enrollments.first.status, 'ACTIVE');
      expect(enrollments.first.iseeBand, 'LOWER_MIDDLE');
      expect(enrollments.last.iseeBand, isNull);
      expect(enrollments.last.status, 'WITHDRAWN');
    },
  );

  test('RF_GCO_4 a malformed enrollments response is a system error', () async {
    for (final Object? body in <Object?>[
      <String, Object?>{},
      <Object?>[
        <String, Object?>{...enrollmentJson}..remove('package'),
      ],
      <Object?>[
        <String, Object?>{...enrollmentJson, 'enrollmentDate': 'ieri'},
      ],
      <Object?>[
        <String, Object?>{...enrollmentJson, 'iseeBand': 1},
      ],
    ]) {
      await expectSystemError(
        MunicipalityGUI(_RecordingApi(body)).listEnrollments(1),
        body,
      );
    }
  });

  test(
    'RF_GCO_4 getEnrollmentStatistics reads the counters and the threshold',
    () async {
      final _RecordingApi api = _RecordingApi(statisticsJson);

      final EnrollmentStatistics statistics = await MunicipalityGUI(api)
          .getEnrollmentStatistics(1);

      expect(api.requests, <String>[
        '/api/municipality/campaigns/1/statistics',
      ]);
      expect(statistics.byStatus, <String, int>{'ACTIVE': 10, 'WITHDRAWN': 1});
      expect(statistics.byPackage, <String, int>{
        'Solo impianto': 4,
        'Impianto + batteria': 6,
      });
      expect(statistics.lowIseeShare, 0.25);
      expect(statistics.lowIseePercent, 25);
      expect(statistics.activeEnrollments, 10);
      expect(statistics.minEnrollments, 50);
      expect(statistics.thresholdReached, isFalse);
    },
  );

  test('RF_GCO_4 a malformed statistics response is a system error', () async {
    for (final String key in statisticsJson.keys) {
      final Map<String, Object?> body = <String, Object?>{...statisticsJson}
        ..remove(key);
      await expectSystemError(
        MunicipalityGUI(_RecordingApi(body)).getEnrollmentStatistics(1),
        body,
      );
    }
    for (final Object? body in <Object?>[
      <Object?>[],
      <String, Object?>{
        ...statisticsJson,
        'byStatus': <String, Object?>{'ACTIVE': '10'},
      },
      <String, Object?>{...statisticsJson, 'activeEnrollments': 10.5},
      <String, Object?>{...statisticsJson, 'thresholdReached': 'no'},
    ]) {
      await expectSystemError(
        MunicipalityGUI(_RecordingApi(body)).getEnrollmentStatistics(1),
        body,
      );
    }
  });

  test(
    'RF_GCO_4 getEnrollmentMap reads the points and those without position',
    () async {
      final _RecordingApi api = _RecordingApi(<String, Object?>{
        'points': <Object?>[
          pointJson,
          <String, Object?>{
            ...pointJson,
            'latitude': 40.9619,
            'longitude': 14.5481,
            'package': 'Solo impianto',
          },
        ],
        'withoutLocation': 1,
      });

      final EnrollmentMap map = await MunicipalityGUI(api).getEnrollmentMap(1);

      expect(api.requests, <String>['/api/municipality/campaigns/1/map']);
      expect(map.points, hasLength(2));
      expect(map.points.first.latitude, 40.9622);
      expect(map.points.first.longitude, 14.5378);
      expect(map.points.first.package, 'Impianto + batteria');
      expect(map.points.first.status, 'ACTIVE');
      expect(map.points.last.package, 'Solo impianto');
      expect(map.withoutLocation, 1);
    },
  );

  test('RF_GCO_4 a malformed map response is a system error', () async {
    for (final Object? body in <Object?>[
      <Object?>[],
      <String, Object?>{
        'points': <Object?>[pointJson],
      },
      <String, Object?>{'withoutLocation': 0},
      <String, Object?>{
        'points': <Object?>[
          <String, Object?>{...pointJson}..remove('latitude'),
        ],
        'withoutLocation': 0,
      },
      <String, Object?>{
        'points': <Object?>[
          <String, Object?>{...pointJson, 'package': 3},
        ],
        'withoutLocation': 0,
      },
    ]) {
      await expectSystemError(
        MunicipalityGUI(_RecordingApi(body)).getEnrollmentMap(1),
        body,
      );
    }
  });
}
