import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/my_properties_view.dart'
    show formatNumber;
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] without a server: records the requests and answers with
/// [answer].
class FakeApiClient extends ApiClient {
  FakeApiClient(this.answer) : super(baseUrl: 'http://localhost');

  final List<(String, String, Object?)> requests =
      <(String, String, Object?)>[];
  dynamic answer;

  @override
  Future<dynamic> get(String path) async {
    requests.add(('GET', path, null));
    return answer;
  }

  @override
  Future<dynamic> post(String path, Object body) async {
    requests.add(('POST', path, body));
    return answer;
  }
}

const Map<String, Object?> cicciano = <String, Object?>{
  'id': 10,
  'name': 'Cicciano Solare',
  'municipalityId': 3,
  'municipality': 'Cicciano',
  'province': 'NA',
  'openingDate': '2026-11-01',
  'closingDate': '2027-01-31',
  'minEnrollments': 50,
  'enrollmentCount': 42,
  'status': 'OPEN',
  'packages': <Object?>[
    <String, Object?>{'id': 1, 'name': 'Solo impianto', 'description': 'Senza'},
    <String, Object?>{
      'id': 2,
      'name': 'Impianto + batteria',
      'description': 'Con',
    },
  ],
};

final Matcher systemError = throwsA(
  isA<ApiException>().having(
    (ApiException e) => e.code,
    'code',
    ApiClient.internalErrorCode,
  ),
);

void main() {
  test('RF_GCI_4 CitizenGUI.listCampaigns reads the campaigns', () async {
    final FakeApiClient api = FakeApiClient(<Object?>[cicciano]);

    final List<CitizenCampaign> campaigns = await CitizenGUI(api)
        .listCampaigns();

    expect(api.requests.single, ('GET', '/api/citizen/campaigns', null));
    final CitizenCampaign campaign = campaigns.single;
    expect(campaign.id, 10);
    expect(campaign.municipalityId, 3);
    expect(campaign.municipalityLabel, 'Comune di Cicciano (NA)');
    expect(campaign.closingDate, DateTime(2027, 1, 31));
    expect(campaign.enrollmentsLabel, '42/50');
    expect(campaign.packageNames, 'Solo impianto, Impianto + batteria');
    expect(campaign.isOpen, isTrue);
    expect(CampaignStatuses.labelOf(campaign.status), 'Aperta');
  });

  test('RF_GCI_4 CitizenGUI.getCampaign reads one campaign', () async {
    final FakeApiClient api = FakeApiClient(cicciano);

    final CitizenCampaign campaign = await CitizenGUI(api).getCampaign(10);

    expect(api.requests.single.$2, '/api/citizen/campaigns/10');
    expect(campaign.name, 'Cicciano Solare');
  });

  test('RF_GCI_5 CitizenGUI.joinCampaign posts the ids in camelCase', () async {
    final FakeApiClient api = FakeApiClient(<String, Object?>{
      'enrollmentId': 99,
      'enrollmentCount': 43,
      'message': 'Adesione registrata con successo',
    });

    final EnrollmentOutcome outcome = await CitizenGUI(api)
        .joinCampaign(campaignId: 10, packageId: 2, energySheetId: 5);

    expect(api.requests.single.$1, 'POST');
    expect(api.requests.single.$2, '/api/citizen/enrollments');
    expect(api.requests.single.$3, <String, Object?>{
      'campaignId': 10,
      'packageId': 2,
      'energySheetId': 5,
    });
    expect(outcome.enrollmentId, 99);
    expect(outcome.enrollmentCount, 43);
    expect(outcome.message, 'Adesione registrata con successo');
  });

  test('RF_GCI_5 CitizenGUI.listEnergySheets reads the sheets', () async {
    final FakeApiClient api = FakeApiClient(<Object?>[
      <String, Object?>{
        'id': 5,
        'generationDate': '2026-11-20',
        'systemSize': 2.5,
        'recZone': 'CER Cicciano',
        'propertyId': 1,
        'address': 'Via Roma 10, 80033 Cicciano (NA)',
        'annualConsumption': 3200,
        'municipalityId': 3,
        'municipality': 'Cicciano',
        'province': 'NA',
      },
      <String, Object?>{
        'id': 6,
        'generationDate': '2026-11-21',
        'systemSize': 3,
        'recZone': null,
        'propertyId': 2,
        'address': 'Via Napoli 1',
        'annualConsumption': null,
        'municipalityId': null,
        'municipality': null,
        'province': null,
      },
    ]);

    final List<EnergySheetSummary> sheets = await CitizenGUI(api)
        .listEnergySheets();

    expect(api.requests.single.$2, '/api/citizen/energy-sheets');
    expect(sheets.first.systemSize, 2.5);
    expect(sheets.first.annualConsumption, 3200);
    expect(sheets.first.municipalityId, 3);
    expect(sheets.last.systemSize, 3);
    expect(sheets.last.annualConsumption, isNull);
    expect(sheets.last.municipalityId, isNull);
  });

  test('RF_GCI_5 an energy sheet without a valid propertyId or recZone is a '
      'system error', () {
    final Map<String, Object?> sheet = <String, Object?>{
      'id': 5,
      'generationDate': '2026-11-20',
      'systemSize': 2.5,
      'recZone': 'CER Cicciano',
      'propertyId': 1,
      'address': 'Via Roma 10, 80033 Cicciano (NA)',
      'annualConsumption': 3200,
      'municipalityId': 3,
      'municipality': 'Cicciano',
      'province': 'NA',
    };
    for (final Map<String, Object?> malformed in <Map<String, Object?>>[
      <String, Object?>{...sheet}..remove('propertyId'),
      <String, Object?>{...sheet, 'propertyId': '1'},
      <String, Object?>{...sheet, 'recZone': 7},
    ]) {
      expect(
        CitizenGUI(FakeApiClient(<Object?>[malformed])).listEnergySheets(),
        systemError,
      );
    }
  });

  test('RF_GCI_4 a malformed answer is a system error', () {
    expect(
      CitizenGUI(FakeApiClient(<String, Object?>{})).listCampaigns(),
      systemError,
    );
    expect(
      CitizenGUI(
        FakeApiClient(<Object?>[
          <String, Object?>{...cicciano, 'closingDate': '31/01/2027'},
        ]),
      ).listCampaigns(),
      systemError,
    );
    expect(
      CitizenGUI(
        FakeApiClient(<Object?>[
          <String, Object?>{...cicciano, 'packages': null},
        ]),
      ).listCampaigns(),
      systemError,
    );
    expect(CitizenGUI(FakeApiClient(null)).getCampaign(10), systemError);
    expect(
      CitizenGUI(FakeApiClient(<String, Object?>{'enrollmentId': 1}))
          .joinCampaign(campaignId: 1, packageId: 1, energySheetId: 1),
      systemError,
    );
    expect(
      CitizenGUI(
        FakeApiClient(<Object?>[
          <String, Object?>{'id': 5, 'municipalityId': 'tre'},
        ]),
      ).listEnergySheets(),
      systemError,
    );
  });

  test('RF_GCI_4 dates and numbers are written the Italian way', () {
    expect(formatDate(DateTime(2027, 1, 5)), '05/01/2027');
    expect(formatNumber(4.5), '4,5');
    expect(formatNumber(3200), '3.200');
    expect(formatNumber(1234567.5), '1.234.567,5');
    expect(formatNumber(950), '950');
  });
}
