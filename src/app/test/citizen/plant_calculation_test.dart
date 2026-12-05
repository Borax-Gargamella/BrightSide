import 'dart:async';

import 'package:brightside_app/assistant/assistant_access_button.dart';
import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/my_properties_view.dart';
import 'package:brightside_app/citizen/plant_calculation_view.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// [ApiClient] without a server: records the GET paths and answers [answer].
class FakeApiClient extends ApiClient {
  FakeApiClient() : super(baseUrl: 'http://localhost');

  final List<String> paths = <String>[];
  dynamic answer;

  @override
  Future<dynamic> get(String path) async {
    paths.add(path);
    return answer;
  }
}

/// [CitizenGUI] with one property; [calculatePlant] waits for [pending] when
/// set, then returns [result] or throws [error].
class FakeCitizenGui extends CitizenGUI {
  FakeCitizenGui() : super(ApiClient(baseUrl: 'http://localhost'));

  PlantResult result = const PlantResult(
    systemSize: 2,
    annualYield: 1300,
    estimatedProduction: 2600,
    limitedBy: 'consumption',
  );
  ApiException? error;
  Completer<void>? pending;
  int calls = 0;

  @override
  Future<List<PropertyData>> listProperties() async => <PropertyData>[home];

  @override
  Future<PlantResult> calculatePlant(int propertyId) async {
    calls++;
    await pending?.future;
    final ApiException? failure = error;
    if (failure != null) {
      throw failure;
    }
    return result;
  }
}

const PropertyData home = PropertyData(
  id: 1,
  address: 'Via Roma 10, 80033 Cicciano (NA)',
  availableArea: 30,
  annualConsumption: 3200,
);

Future<void> openCalculation(WidgetTester tester, FakeCitizenGui gui) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: buildBrightSideTheme(),
      home: Scaffold(body: MyPropertiesView(citizenGui: gui)),
    ),
  );
  await tester.pumpAndSettle();
  await tester.tap(find.text(MyPropertiesView.calculatePlantLabel));
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 500));
}

void main() {
  test(
    'RF_GCI_7 CitizenGUI.calculatePlant reads the answer of the API',
    () async {
      final FakeApiClient api = FakeApiClient()
        ..answer = <String, Object?>{
          'systemSize': 4.5,
          'annualYield': 1300,
          'estimatedProduction': 5850.0,
          'limitedBy': 'roof',
          'note': 'La potenza impegnata potrebbe dover essere aumentata',
        };

      final PlantResult result = await CitizenGUI(api).calculatePlant(1);

      expect(api.paths, <String>['/api/citizen/properties/1/plant']);
      expect(result.systemSize, 4.5);
      expect(result.annualYield, 1300.0);
      expect(result.estimatedProduction, 5850.0);
      expect(result.limitedBy, 'roof');
      expect(
        result.note,
        'La potenza impegnata potrebbe dover essere aumentata',
      );
    },
  );

  for (final dynamic answer in <dynamic>[
    null,
    <String, Object?>{'systemSize': 2},
    <String, Object?>{
      'systemSize': 2,
      'annualYield': 1300,
      'estimatedProduction': 2600,
      'limitedBy': 'sun',
    },
  ]) {
    test('RF_GCI_7 an unexpected answer is a system error: $answer', () async {
      final FakeApiClient api = FakeApiClient()..answer = answer;

      await expectLater(
        CitizenGUI(api).calculatePlant(1),
        throwsA(
          isA<ApiException>().having(
            (ApiException e) => e.code,
            'code',
            ApiClient.internalErrorCode,
          ),
        ),
      );
    });
  }

  testWidgets('RF_GCI_7 result: size, production and what limited it', (
    WidgetTester tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui();

    await openCalculation(tester, gui);

    expect(gui.calls, 1);
    expect(find.text('2 kWp'), findsOneWidget);
    expect(find.text('Produzione stimata: 2.600 kWh/anno'), findsOneWidget);
    expect(
      find.text(PlantCalculationView.limitedByConsumption),
      findsOneWidget,
    );
    expect(find.byType(AssistantAccessButton), findsOneWidget);
  });

  testWidgets('RF_GCI_7 result limited by the roof, with the note', (
    WidgetTester tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui()
      ..result = const PlantResult(
        systemSize: 4.5,
        annualYield: 1300,
        estimatedProduction: 5850,
        limitedBy: 'roof',
        note: 'La potenza impegnata potrebbe dover essere aumentata',
      );

    await openCalculation(tester, gui);

    expect(find.text('4,5 kWp'), findsOneWidget);
    expect(find.text(PlantCalculationView.limitedByRoof), findsOneWidget);
    expect(
      find.text('La potenza impegnata potrebbe dover essere aumentata'),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCI_7 while waiting it says the calculation is running', (
    WidgetTester tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui()..pending = Completer<void>();

    await openCalculation(tester, gui);

    expect(find.byType(LoadingIndicator), findsOneWidget);
    expect(find.text(PlantCalculationView.waitingMessage), findsOneWidget);
    gui.pending!.complete();
    await tester.pumpAndSettle();
    expect(find.text('2 kWp'), findsOneWidget);
  });

  testWidgets('RF_GCI_7 missing data are listed in plain words', (
    WidgetTester tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui()
      ..error = const ApiException(
        'INVALID_DATA',
        'Dati non validi, controllare i campi evidenziati',
        <String>['roofType', 'latitude', 'longitude'],
      );

    await openCalculation(tester, gui);

    expect(
      find.text(
        '${PlantCalculationView.missingDataMessage} '
        "tipologia del tetto, posizione dell'immobile",
      ),
      findsOneWidget,
    );
    expect(find.text(ErrorMessage.retryLabel), findsNothing);
  });

  testWidgets('RF_GCI_7 service error with "Riprova", which calculates again', (
    WidgetTester tester,
  ) async {
    const String message =
        'Il servizio di calcolo non risponde, riprovare più tardi';
    final FakeCitizenGui gui = FakeCitizenGui()
      ..error = const ApiException('EXTERNAL_SERVICE_ERROR', message);

    await openCalculation(tester, gui);
    expect(find.text(message), findsOneWidget);

    gui.error = null;
    await tester.tap(find.text(ErrorMessage.retryLabel));
    await tester.pumpAndSettle();

    expect(gui.calls, 2);
    expect(find.text('2 kWp'), findsOneWidget);
  });
}
