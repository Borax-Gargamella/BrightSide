import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/my_properties_view.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// [ApiClient] without a server: records the GET paths and answers with
/// [answer], or throws [error].
class FakeApiClient extends ApiClient {
  FakeApiClient() : super(baseUrl: 'http://localhost');

  final List<String> paths = <String>[];
  dynamic answer;
  ApiException? error;

  @override
  Future<dynamic> get(String path) async {
    paths.add(path);
    final ApiException? failure = error;
    if (failure != null) {
      throw failure;
    }
    return answer;
  }
}

/// [CitizenGUI] whose [listProperties] returns [properties], or throws
/// [error]; [calls] counts the loads.
class FakeCitizenGui extends CitizenGUI {
  FakeCitizenGui() : super(ApiClient(baseUrl: 'http://localhost'));

  List<PropertyData> properties = <PropertyData>[];
  ApiException? error;
  int calls = 0;

  @override
  Future<List<PropertyData>> listProperties() async {
    calls++;
    final ApiException? failure = error;
    if (failure != null) {
      throw failure;
    }
    return properties;
  }
}

const PropertyData home = PropertyData(
  id: 1,
  address: 'Via Roma 10, 80033 Cicciano (NA)',
  roofType: 'a falda',
  roofOrientation: 'sud',
  availableArea: 30,
  contractedPower: 3,
  annualConsumption: 3200,
);

Future<void> showView(WidgetTester tester, CitizenGUI? gui) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: buildBrightSideTheme(),
      home: Scaffold(body: MyPropertiesView(citizenGui: gui)),
    ),
  );
}

void main() {
  group('CitizenGUI.listProperties', () {
    test('reads the properties of GET /api/citizen/properties', () async {
      final FakeApiClient api = FakeApiClient()
        ..answer = <Object?>[
          <String, Object?>{
            'id': 1,
            'address': 'Via Roma 10',
            'municipalityId': 3,
            'roofType': 'a falda',
            'roofOrientation': 'sud',
            'availableArea': 30,
            'contractedPower': 3.0,
            'annualConsumption': 3200.5,
            'latitude': 40.9622,
            'longitude': 14.5378,
          },
          <String, Object?>{
            'id': 2,
            'address': 'Via Napoli 2',
            'roofType': null,
            'roofOrientation': null,
            'availableArea': null,
            'contractedPower': null,
            'annualConsumption': null,
            'latitude': null,
            'longitude': null,
          },
        ];

      final List<PropertyData> properties = await CitizenGUI(api)
          .listProperties();

      expect(api.paths, <String>['/api/citizen/properties']);
      expect(properties, hasLength(2));
      expect(properties[0].id, 1);
      expect(properties[0].address, 'Via Roma 10');
      expect(properties[0].municipalityId, 3);
      expect(properties[0].roofType, 'a falda');
      expect(properties[0].roofOrientation, 'sud');
      expect(properties[0].availableArea, 30.0);
      expect(properties[0].contractedPower, 3.0);
      expect(properties[0].annualConsumption, 3200.5);
      expect(properties[1].address, 'Via Napoli 2');
      expect(properties[1].roofType, isNull);
      expect(properties[1].municipalityId, isNull);
      expect(properties[1].availableArea, isNull);
      expect(properties[1].annualConsumption, isNull);
    });

    for (final dynamic answer in <dynamic>[
      null,
      <String, Object?>{'id': 1},
      <Object?>[
        <String, Object?>{'id': '1', 'address': 'Via Roma 10'},
      ],
      <Object?>[
        <String, Object?>{
          'id': 1,
          'address': 'Via Roma 10',
          'availableArea': '30',
        },
      ],
    ]) {
      test('an unexpected body gives the system error: $answer', () async {
        final FakeApiClient api = FakeApiClient()..answer = answer;

        await expectLater(
          CitizenGUI(api).listProperties(),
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
  });

  group('MyPropertiesView', () {
    testWidgets('with no properties it shows the empty state', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui();

      await showView(tester, gui);
      await tester.pumpAndSettle();

      expect(gui.calls, 1);
      expect(find.text('Non hai ancora aggiunto immobili'), findsOneWidget);
      expect(
        find.widgetWithText(
          FilledButton,
          MyPropertiesView.addFirstPropertyLabel,
        ),
        findsOneWidget,
      );
    });

    testWidgets('it lists each property with its area and consumption', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..properties = <PropertyData>[
          home,
          const PropertyData(id: 2, address: 'Via Napoli 2'),
        ];

      await showView(tester, gui);
      await tester.pumpAndSettle();

      expect(find.text('Via Roma 10, 80033 Cicciano (NA)'), findsOneWidget);
      expect(find.text('30 m²'), findsOneWidget);
      expect(find.text('3.200 kWh/anno'), findsOneWidget);
      expect(find.text('Via Napoli 2'), findsOneWidget);
      expect(find.text(MyPropertiesView.missingAreaLabel), findsOneWidget);
      expect(
        find.text(MyPropertiesView.missingConsumptionLabel),
        findsOneWidget,
      );
      expect(find.text('Non hai ancora aggiunto immobili'), findsNothing);
      expect(
        find.widgetWithText(FilledButton, MyPropertiesView.addPropertyLabel),
        findsOneWidget,
      );
    });

    testWidgets('while loading it shows the loading indicator', (
      WidgetTester tester,
    ) async {
      await showView(
        tester,
        FakeCitizenGui()..properties = <PropertyData>[home],
      );

      expect(find.byType(LoadingIndicator), findsOneWidget);
      await tester.pumpAndSettle();
      expect(find.byType(LoadingIndicator), findsNothing);
    });

    testWidgets('an error shows its message and "Riprova" loads again', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..error = const ApiException(
          ApiClient.networkErrorCode,
          ApiClient.networkErrorMessage,
        );

      await showView(tester, gui);
      await tester.pumpAndSettle();

      expect(find.text(ApiClient.networkErrorMessage), findsOneWidget);
      gui
        ..error = null
        ..properties = <PropertyData>[home];
      await tester.tap(find.text(ErrorMessage.retryLabel));
      await tester.pumpAndSettle();

      expect(gui.calls, 2);
      expect(find.text(ApiClient.networkErrorMessage), findsNothing);
      expect(find.text('Via Roma 10, 80033 Cicciano (NA)'), findsOneWidget);
    });

    testWidgets('"Aggiungi immobile" says the form is coming', (
      WidgetTester tester,
    ) async {
      await showView(
        tester,
        FakeCitizenGui()..properties = <PropertyData>[home],
      );
      await tester.pumpAndSettle();

      await tester.tap(
        find.widgetWithText(FilledButton, MyPropertiesView.addPropertyLabel),
      );
      await tester.pump();

      expect(find.widgetWithText(SnackBar, 'In arrivo'), findsOneWidget);
    });
  });

  group('formatNumber', () {
    test('writes numbers the Italian way', () {
      expect(formatNumber(30), '30');
      expect(formatNumber(25.5), '25,5');
      expect(formatNumber(3200), '3.200');
      expect(formatNumber(1234567.25), '1.234.567,25');
      expect(formatNumber(0.75), '0,75');
    });
  });
}
