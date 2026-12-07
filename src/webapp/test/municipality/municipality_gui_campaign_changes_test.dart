/// Issue #75: the calls of [MunicipalityGUI] that change a campaign
/// (RF_GCO_2) or cancel it (RF_GCO_3).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] that records the requests and answers with [response].
class _RecordingApi extends ApiClient {
  _RecordingApi([this.response]) : super(baseUrl: 'http://localhost');

  final dynamic response;

  /// Method and path of every request, e.g. `PUT /api/...`.
  final List<String> requests = <String>[];

  /// Body of every PUT or POST request.
  final List<Object> bodies = <Object>[];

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
}

final CampaignData _data = CampaignData(
  name: 'Nola Sole 2027',
  openingDate: DateTime(2027, 4, 1),
  closingDate: DateTime(2027, 5, 31),
  minEnrollments: 70,
  packageIds: const <int>[2],
);

void main() {
  test('RF_GCO_2 updateCampaign sends PUT with the form data and returns the '
      'message', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{
      'id': 7,
      'name': 'Nola Sole 2027',
      'openingDate': '2027-04-01',
      'closingDate': '2027-05-31',
      'minEnrollments': 70,
      'status': 'SCHEDULED',
      'packages': <Object?>['Impianto + batteria'],
      'message': 'Campagna modificata con successo',
    });

    final String message = await MunicipalityGUI(api).updateCampaign(7, _data);

    expect(api.requests, <String>['PUT /api/municipality/campaigns/7']);
    expect(api.bodies.single, <String, Object?>{
      'name': 'Nola Sole 2027',
      'openingDate': '2027-04-01',
      'closingDate': '2027-05-31',
      'minEnrollments': 70,
      'packageIds': <int>[2],
    });
    expect(message, 'Campagna modificata con successo');
  });

  test('RF_GCO_2 updateCampaign without a message is a system error', () async {
    for (final dynamic body in <dynamic>[
      null,
      <Object?>[],
      <String, Object?>{'id': 7},
      <String, Object?>{'message': 3},
    ]) {
      await expectLater(
        MunicipalityGUI(_RecordingApi(body)).updateCampaign(7, _data),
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

  test('RF_GCO_3 cancelCampaign posts to /cancellation and reads the '
      'outcome', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{
      'campaignId': 7,
      'status': 'CANCELLED',
      'notification': 'NOT_SENT',
      'message': 'Campagna annullata con successo',
    });

    final CampaignCancelled outcome = await MunicipalityGUI(api)
        .cancelCampaign(7);

    expect(api.requests, <String>[
      'POST /api/municipality/campaigns/7/cancellation',
    ]);
    expect(api.bodies.single, <String, Object?>{});
    expect(outcome.campaignId, 7);
    expect(outcome.status, 'CANCELLED');
    expect(outcome.notification, CampaignCancelled.notSent);
    expect(outcome.message, 'Campagna annullata con successo');
  });

  test('RF_GCO_3 cancelCampaign with an incomplete answer is a system '
      'error', () async {
    for (final dynamic body in <dynamic>[
      null,
      <Object?>[],
      <String, Object?>{
        'campaignId': 7,
        'status': 'CANCELLED',
        'message': 'Campagna annullata con successo',
      },
      <String, Object?>{
        'campaignId': '7',
        'status': 'CANCELLED',
        'notification': 'SENT',
        'message': 'Campagna annullata con successo',
      },
    ]) {
      await expectLater(
        MunicipalityGUI(_RecordingApi(body)).cancelCampaign(7),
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
}
