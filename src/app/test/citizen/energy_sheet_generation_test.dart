import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] without a server: records each request as "METHOD path" with
/// its body and answers with [answer].
class RecordingApiClient extends ApiClient {
  RecordingApiClient() : super(baseUrl: 'http://localhost');

  final List<String> requests = <String>[];
  final List<Object?> bodies = <Object?>[];
  dynamic answer;

  Future<dynamic> _record(String request, [Object? body]) async {
    requests.add(request);
    bodies.add(body);
    return answer;
  }

  @override
  Future<dynamic> get(String path) => _record('GET $path');

  @override
  Future<dynamic> post(String path, Object body) => _record('POST $path', body);
}

/// Matcher of the error of a response that does not have the expected shape.
final Matcher isSystemError = isA<ApiException>().having(
  (ApiException error) => error.code,
  'code',
  ApiClient.internalErrorCode,
);

const Map<String, Object?> frameData = <String, Object?>{
  'id': 7,
  'address': 'Via Roma 12, 80033 Cicciano (NA)',
  'roofType': 'Falda inclinata',
  'roofOrientation': 'Sud',
  'availableArea': 40,
  'contractedPower': 3.0,
  'annualConsumption': 3200,
};

void main() {
  group('CitizenGUI calls of UC_GCI_15', () {
    test('RF_GCI_15 startSheetGeneration reads the summary', () async {
      final RecordingApiClient api = RecordingApiClient()
        ..answer = <String, Object?>{'propertyData': frameData};

      final SheetGenerationSummary summary = await CitizenGUI(api)
          .startSheetGeneration(7);

      expect(api.requests, <String>[
        'GET /api/citizen/properties/7/energy-sheet/summary',
      ]);
      final PropertyData data = summary.propertyData;
      expect(data.id, 7);
      expect(data.address, 'Via Roma 12, 80033 Cicciano (NA)');
      expect(data.roofType, 'Falda inclinata');
      expect(data.roofOrientation, 'Sud');
      expect(data.availableArea, 40.0);
      expect(data.contractedPower, 3.0);
      expect(data.annualConsumption, 3200.0);
    });

    test('RF_GCI_15 a malformed summary is a system error', () async {
      for (final Object? answer in <Object?>[
        null,
        <Object?>[],
        <String, Object?>{},
        <String, Object?>{
          'propertyData': <String, Object?>{...frameData, 'id': '7'},
        },
      ]) {
        final RecordingApiClient api = RecordingApiClient()..answer = answer;

        await expectLater(
          CitizenGUI(api).startSheetGeneration(7),
          throwsA(isSystemError),
          reason: '$answer',
        );
      }
    });

    test('RF_GCI_15 generateEnergySheet posts to the property', () async {
      final RecordingApiClient api = RecordingApiClient()
        ..answer = <String, Object?>{
          'energySheetId': 31,
          'message': 'Scheda energetica salvata con successo',
        };

      final EnergySheetSaved saved = await CitizenGUI(api)
          .generateEnergySheet(7);

      expect(api.requests, <String>[
        'POST /api/citizen/properties/7/energy-sheet',
      ]);
      expect(api.bodies, <Object?>[<String, Object?>{}]);
      expect(saved.energySheetId, 31);
      expect(saved.message, 'Scheda energetica salvata con successo');
    });

    test('RF_GCI_15 a malformed outcome is a system error', () async {
      for (final Object? answer in <Object?>[
        null,
        <String, Object?>{'energySheetId': 31},
        <String, Object?>{'energySheetId': '31', 'message': 'ok'},
      ]) {
        final RecordingApiClient api = RecordingApiClient()..answer = answer;

        await expectLater(
          CitizenGUI(api).generateEnergySheet(7),
          throwsA(isSystemError),
          reason: '$answer',
        );
      }
    });

    test('RF_GCI_15 getEnergySheet reads every key', () async {
      final RecordingApiClient api = RecordingApiClient()
        ..answer = <String, Object?>{
          'id': 31,
          'generationDate': '2026-11-26',
          'systemSize': 2.5,
          'batteryBenefit': null,
          'incentives': 'Detrazione 50%',
          'recZone': null,
          'propertyId': 7,
          'address': 'Via Roma 12, 80033 Cicciano (NA)',
        };

      final EnergySheetDetails sheet = await CitizenGUI(api).getEnergySheet(31);

      expect(api.requests, <String>['GET /api/citizen/energy-sheets/31']);
      expect(sheet.id, 31);
      expect(sheet.generationDate, DateTime(2026, 11, 26));
      expect(sheet.systemSize, 2.5);
      expect(sheet.batteryBenefit, isNull);
      expect(sheet.incentives, 'Detrazione 50%');
      expect(sheet.recZone, isNull);
      expect(sheet.propertyId, 7);
      expect(sheet.address, 'Via Roma 12, 80033 Cicciano (NA)');
    });

    test('RF_GCI_15 a malformed sheet is a system error', () async {
      const Map<String, Object?> sheet = <String, Object?>{
        'id': 31,
        'generationDate': '2026-11-26',
        'systemSize': 2.5,
        'propertyId': 7,
        'address': 'Via Roma 12',
      };
      for (final Object? answer in <Object?>[
        null,
        <String, Object?>{...sheet, 'recZone': 4},
        <String, Object?>{...sheet, 'generationDate': 'ieri'},
        <String, Object?>{...sheet, 'propertyId': null},
      ]) {
        final RecordingApiClient api = RecordingApiClient()..answer = answer;

        await expectLater(
          CitizenGUI(api).getEnergySheet(31),
          throwsA(isSystemError),
          reason: '$answer',
        );
      }
    });

    test('RF_GCI_15 the sheets of the list keep their property', () async {
      final RecordingApiClient api = RecordingApiClient()
        ..answer = <Object?>[
          <String, Object?>{
            'id': 31,
            'generationDate': '2026-11-26',
            'systemSize': 2.5,
            'recZone': null,
            'propertyId': 7,
            'address': 'Via Roma 12',
            'annualConsumption': 3200,
            'municipalityId': null,
            'municipality': null,
            'province': null,
          },
        ];

      final List<EnergySheetSummary> sheets = await CitizenGUI(api)
          .listEnergySheets();

      expect(sheets.single.propertyId, 7);
    });
  });
}
