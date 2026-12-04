import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/consumption_view.dart';
import 'package:brightside_app/citizen/my_properties_view.dart';
import 'package:brightside_app/citizen/property_details_view.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// [ApiClient] without a server: records the PUT requests and answers with
/// [answer].
class FakeApiClient extends ApiClient {
  FakeApiClient() : super(baseUrl: 'http://localhost');

  final List<(String, Object)> requests = <(String, Object)>[];
  dynamic answer;

  @override
  Future<dynamic> put(String path, Object body) async {
    requests.add((path, body));
    return answer;
  }
}

/// [CitizenGUI] that keeps [properties] in memory; [error] makes
/// [updateConsumption] fail.
class FakeCitizenGui extends CitizenGUI {
  FakeCitizenGui(this.properties)
    : super(ApiClient(baseUrl: 'http://localhost'));

  List<PropertyData> properties;
  final List<(int, double)> updates = <(int, double)>[];
  ApiException? error;

  @override
  Future<List<PropertyData>> listProperties() async => properties;

  @override
  Future<PropertyData> updateConsumption(int propertyId, double value) async {
    updates.add((propertyId, value));
    final ApiException? failure = error;
    if (failure != null) {
      throw failure;
    }
    final PropertyData old = properties.firstWhere(
      (PropertyData item) => item.id == propertyId,
    );
    final PropertyData saved = PropertyData(
      id: old.id,
      address: old.address,
      availableArea: old.availableArea,
      annualConsumption: value,
    );
    properties = <PropertyData>[
      for (final PropertyData item in properties)
        item.id == propertyId ? saved : item,
    ];
    return saved;
  }
}

const PropertyData home = PropertyData(
  id: 1,
  address: 'Via Roma 10, 80033 Cicciano (NA)',
  availableArea: 30,
);

Future<void> showList(WidgetTester tester, FakeCitizenGui gui) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: buildBrightSideTheme(),
      home: Scaffold(body: MyPropertiesView(citizenGui: gui)),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> typeAndSave(WidgetTester tester, String text) async {
  await tester.enterText(find.byKey(ConsumptionView.fieldKey), text);
  await tester.tap(
    find.widgetWithText(FilledButton, ConsumptionView.saveLabel),
  );
  await tester.pumpAndSettle();
}

void main() {
  test(
    'RF_GCI_2 CitizenGUI.updateConsumption puts the value in camelCase',
    () async {
      final FakeApiClient api = FakeApiClient()
        ..answer = <String, Object?>{
          'id': 1,
          'address': 'Via Roma 10',
          'annualConsumption': 3200.0,
        };

      final PropertyData saved = await CitizenGUI(api)
          .updateConsumption(1, 3200);

      expect(api.requests, hasLength(1));
      expect(api.requests.single.$1, '/api/citizen/properties/1/consumption');
      expect(api.requests.single.$2, <String, Object?>{
        'annualConsumption': 3200.0,
      });
      expect(saved.annualConsumption, 3200.0);
    },
  );

  test('RF_GCI_2 CitizenGUI.updateConsumption: an unexpected body is a system error', () async {
    for (final Object? answer in <Object?>[
      <Object?>[],
      <String, Object?>{'id': 1, 'address': 'Via Roma 10'},
    ]) {
      final FakeApiClient api = FakeApiClient()..answer = answer;

      await expectLater(
        CitizenGUI(api).updateConsumption(1, 3200),
        throwsA(
          isA<ApiException>().having(
            (ApiException e) => e.code,
            'code',
            ApiClient.internalErrorCode,
          ),
        ),
        reason: '$answer',
      );
    }
  });

  testWidgets('RF_GCI_2 save: back to the list with the new value', (
    WidgetTester tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui(<PropertyData>[home]);
    await showList(tester, gui);
    expect(find.text(MyPropertiesView.missingConsumptionLabel), findsOneWidget);

    await tester.tap(find.text(MyPropertiesView.insertConsumptionLabel));
    await tester.pumpAndSettle();
    expect(find.text(ConsumptionView.fieldLabel), findsOneWidget);
    expect(find.text(ConsumptionView.hint), findsOneWidget);
    await typeAndSave(tester, '3200,5');

    expect(gui.updates, <(int, double)>[(1, 3200.5)]);
    expect(find.byType(ConsumptionView), findsNothing);
    expect(find.text('3.200,5 kWh/anno'), findsOneWidget);
    expect(find.text(MyPropertiesView.editConsumptionLabel), findsOneWidget);
    expect(
      find.widgetWithText(SnackBar, ConsumptionView.successMessage),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCI_2 save: back to the details with the new value', (
    WidgetTester tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui(<PropertyData>[home]);
    await showList(tester, gui);
    await tester.tap(find.text(home.address));
    await tester.pumpAndSettle();
    expect(find.byType(PropertyDetailsView), findsOneWidget);

    final Finder insert = find.text(MyPropertiesView.insertConsumptionLabel);
    await tester.ensureVisible(insert);
    await tester.tap(insert);
    await tester.pumpAndSettle();
    await typeAndSave(tester, '3200,5');

    expect(gui.updates, <(int, double)>[(1, 3200.5)]);
    expect(find.byType(ConsumptionView), findsNothing);
    expect(find.byType(PropertyDetailsView), findsOneWidget);
    expect(find.text('3.200,5 kWh/anno'), findsOneWidget);
    expect(find.text(MyPropertiesView.editConsumptionLabel), findsOneWidget);
    expect(
      find.widgetWithText(SnackBar, ConsumptionView.successMessage),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCI_2 "Modifica consumi" shows the saved value', (
    WidgetTester tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui(<PropertyData>[
      const PropertyData(
        id: 1,
        address: 'Via Roma 10',
        annualConsumption: 3200,
      ),
    ]);
    await showList(tester, gui);

    await tester.tap(find.text(MyPropertiesView.editConsumptionLabel));
    await tester.pumpAndSettle();

    final TextField field = tester.widget(find.byKey(ConsumptionView.fieldKey));
    expect(field.controller!.text, '3200');
  });

  testWidgets('RF_GCI_2 field error from the API goes under the field', (
    WidgetTester tester,
  ) async {
    const String message = 'Dati non validi, controllare i campi evidenziati';
    final FakeCitizenGui gui = FakeCitizenGui(<PropertyData>[home])
      ..error = const ApiException('INVALID_DATA', message, <String>[
        'annualConsumption',
      ]);
    await showList(tester, gui);
    await tester.tap(find.text(MyPropertiesView.insertConsumptionLabel));
    await tester.pumpAndSettle();

    await typeAndSave(tester, '0');

    expect(gui.updates, <(int, double)>[(1, 0)]);
    expect(find.byType(ConsumptionView), findsOneWidget);
    expect(find.text(message), findsOneWidget);
  });

  testWidgets('RF_GCI_2 a value that is not a number is not sent', (
    WidgetTester tester,
  ) async {
    final FakeCitizenGui gui = FakeCitizenGui(<PropertyData>[home]);
    await showList(tester, gui);
    await tester.tap(find.text(MyPropertiesView.insertConsumptionLabel));
    await tester.pumpAndSettle();

    await typeAndSave(tester, 'tanti');

    expect(gui.updates, isEmpty);
    expect(find.text(ConsumptionView.notANumberMessage), findsOneWidget);
  });

  testWidgets('RF_GCI_2 another error is shown in a message and the page '
      'stays', (WidgetTester tester) async {
    final FakeCitizenGui gui = FakeCitizenGui(<PropertyData>[home])
      ..error = const ApiException(
        ApiClient.networkErrorCode,
        ApiClient.networkErrorMessage,
      );
    await showList(tester, gui);
    await tester.tap(find.text(MyPropertiesView.insertConsumptionLabel));
    await tester.pumpAndSettle();

    await typeAndSave(tester, '3200');

    expect(find.byType(ConsumptionView), findsOneWidget);
    expect(
      find.widgetWithText(SnackBar, ApiClient.networkErrorMessage),
      findsOneWidget,
    );
  });
}
