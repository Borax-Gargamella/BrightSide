import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/my_properties_view.dart';
import 'package:brightside_app/citizen/property_details_view.dart';
import 'package:brightside_app/citizen/property_form_view.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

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

  @override
  Future<dynamic> put(String path, Object body) => _record('PUT $path', body);

  @override
  Future<dynamic> delete(String path) => _record('DELETE $path');
}

/// [CitizenGUI] that keeps [properties] in memory; [saveError] and
/// [removeError] make the save and the removal fail. The energy sheet calls
/// of issue #48 are answered in memory too, so that no request is sent.
class FakeCitizenGui extends CitizenGUI {
  FakeCitizenGui() : super(ApiClient(baseUrl: 'http://localhost'));

  List<PropertyData> properties = <PropertyData>[];
  List<MunicipalityData> municipalities = <MunicipalityData>[cicciano, nola];
  ApiException? municipalitiesError;
  ApiException? saveError;
  ApiException? removeError;
  final List<PropertyInput> added = <PropertyInput>[];
  final List<(int, PropertyInput)> updated = <(int, PropertyInput)>[];
  final List<int> removed = <int>[];
  int municipalityCalls = 0;

  @override
  Future<List<PropertyData>> listProperties() async => properties;

  @override
  Future<List<MunicipalityData>> listMunicipalities() async {
    municipalityCalls++;
    final ApiException? failure = municipalitiesError;
    if (failure != null) {
      throw failure;
    }
    return municipalities;
  }

  @override
  Future<PropertyData> addProperty(PropertyInput data) async {
    final ApiException? failure = saveError;
    if (failure != null) {
      throw failure;
    }
    added.add(data);
    final PropertyData saved = _saved(properties.length + 10, data);
    properties = <PropertyData>[...properties, saved];
    return saved;
  }

  @override
  Future<PropertyData> updateProperty(int id, PropertyInput data) async {
    final ApiException? failure = saveError;
    if (failure != null) {
      throw failure;
    }
    updated.add((id, data));
    final PropertyData saved = _saved(id, data);
    properties = <PropertyData>[
      for (final PropertyData item in properties) item.id == id ? saved : item,
    ];
    return saved;
  }

  @override
  Future<void> removeProperty(int id) async {
    final ApiException? failure = removeError;
    if (failure != null) {
      throw failure;
    }
    removed.add(id);
    properties = properties.where((PropertyData p) => p.id != id).toList();
  }

  /// The summary of a complete property, or `INVALID_DATA` with the missing
  /// data in `fields`, as the backend (issue #48).
  @override
  Future<SheetGenerationSummary> startSheetGeneration(int propertyId) async {
    final PropertyData property = properties.firstWhere(
      (PropertyData item) => item.id == propertyId,
    );
    final List<String> missing = <String>[
      if (property.address.trim().isEmpty) 'address',
      if (property.roofType == null) 'roofType',
      if (property.roofOrientation == null) 'roofOrientation',
      if (property.availableArea == null) 'availableArea',
      if (property.contractedPower == null) 'contractedPower',
      if (property.annualConsumption == null) 'annualConsumption',
    ];
    if (missing.isNotEmpty) {
      throw ApiException(
        'INVALID_DATA',
        "Dati dell'immobile incompleti: completali prima di generare la "
            'scheda',
        missing,
      );
    }
    return SheetGenerationSummary(propertyData: property);
  }

  @override
  Future<EnergySheetSaved> generateEnergySheet(int propertyId) async =>
      const EnergySheetSaved(
        energySheetId: 1,
        message: 'Scheda energetica salvata con successo',
      );

  @override
  Future<List<EnergySheetSummary>> listEnergySheets() async =>
      <EnergySheetSummary>[];

  @override
  Future<EnergySheetDetails> getEnergySheet(int id) async =>
      throw const ApiException('NOT_FOUND', 'Risorsa non trovata');

  static PropertyData _saved(int id, PropertyInput data) => PropertyData(
    id: id,
    address: data.address,
    municipalityId: data.municipalityId,
    roofType: data.roofType,
    roofOrientation: data.roofOrientation,
    availableArea: data.availableArea,
    contractedPower: data.contractedPower,
  );
}

const MunicipalityData cicciano = MunicipalityData(
  id: 1,
  name: 'Cicciano',
  province: 'NA',
);
const MunicipalityData nola = MunicipalityData(
  id: 2,
  name: 'Nola',
  province: 'NA',
);

const PropertyData home = PropertyData(
  id: 1,
  address: 'Via Roma 10',
  municipalityId: 1,
  roofType: 'a falda',
  roofOrientation: 'sud',
  availableArea: 30,
  contractedPower: 3,
  annualConsumption: 3200,
);

/// Shows "I miei immobili" on a screen tall enough for the whole form.
Future<void> showList(WidgetTester tester, CitizenGUI gui) async {
  tester.view.physicalSize = const Size(800, 1600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      theme: buildBrightSideTheme(),
      home: Scaffold(body: MyPropertiesView(citizenGui: gui)),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> choose(WidgetTester tester, Key field, String item) async {
  await tester.tap(find.byKey(field));
  await tester.pumpAndSettle();
  await tester.tap(find.text(item).last);
  await tester.pumpAndSettle();
}

Future<void> openForm(WidgetTester tester) async {
  await tester.tap(
    find.widgetWithText(FilledButton, MyPropertiesView.addFirstPropertyLabel),
  );
  await tester.pumpAndSettle();
}

Future<void> save(WidgetTester tester) async {
  await tester.tap(find.byKey(PropertyFormView.saveKey));
  await tester.pumpAndSettle();
}

void main() {
  group('CitizenGUI, properties', () {
    const PropertyInput input = PropertyInput(
      address: 'Via Roma 10',
      municipalityId: 1,
      roofType: 'a falda',
      availableArea: 25.5,
    );
    const Map<String, Object?> savedJson = <String, Object?>{
      'id': 7,
      'address': 'Via Roma 10',
      'municipalityId': 1,
      'roofType': 'a falda',
      'roofOrientation': null,
      'availableArea': 25.5,
      'contractedPower': null,
      'annualConsumption': null,
      'latitude': 40.96,
      'longitude': 14.54,
    };

    test('addProperty posts the data and reads the saved property', () async {
      final RecordingApiClient api = RecordingApiClient()..answer = savedJson;

      final PropertyData saved = await CitizenGUI(api).addProperty(input);

      expect(api.requests, <String>['POST /api/citizen/properties']);
      expect(api.bodies.single, <String, Object?>{
        'address': 'Via Roma 10',
        'municipalityId': 1,
        'roofType': 'a falda',
        'roofOrientation': null,
        'availableArea': 25.5,
        'contractedPower': null,
      });
      expect(saved.id, 7);
      expect(saved.availableArea, 25.5);
      expect((saved.latitude, saved.longitude), (40.96, 14.54));
    });

    test('updateProperty puts the data on the property', () async {
      final RecordingApiClient api = RecordingApiClient()..answer = savedJson;

      await CitizenGUI(api).updateProperty(7, input);

      expect(api.requests, <String>['PUT /api/citizen/properties/7']);
      expect(api.bodies.single, input.toJson());
    });

    test('removeProperty deletes the property', () async {
      final RecordingApiClient api = RecordingApiClient();

      await CitizenGUI(api).removeProperty(7);

      expect(api.requests, <String>['DELETE /api/citizen/properties/7']);
    });

    test('listMunicipalities reads GET /api/citizen/municipalities', () async {
      final RecordingApiClient api = RecordingApiClient()
        ..answer = <Object?>[
          <String, Object?>{'id': 1, 'name': 'Cicciano', 'province': 'NA'},
          <String, Object?>{'id': 2, 'name': 'Nola', 'province': 'NA'},
        ];

      final List<MunicipalityData> list = await CitizenGUI(api)
          .listMunicipalities();

      expect(api.requests, <String>['GET /api/citizen/municipalities']);
      expect(list.map((MunicipalityData m) => m.label), <String>[
        'Cicciano (NA)',
        'Nola (NA)',
      ]);
      expect(list.first.id, 1);
    });

    final Matcher systemError = throwsA(
      isA<ApiException>().having(
        (ApiException e) => e.code,
        'code',
        ApiClient.internalErrorCode,
      ),
    );

    for (final dynamic answer in <dynamic>[
      null,
      <String, Object?>{'id': 1, 'name': 'Cicciano'},
      <Object?>[
        <String, Object?>{'id': '1', 'name': 'Cicciano', 'province': 'NA'},
      ],
      <Object?>[
        <String, Object?>{'id': 1, 'name': 'Cicciano'},
      ],
    ]) {
      test('an unexpected list of municipalities: $answer', () async {
        final RecordingApiClient api = RecordingApiClient()..answer = answer;

        await expectLater(CitizenGUI(api).listMunicipalities(), systemError);
      });
    }

    test('an unexpected saved property gives the system error', () async {
      final RecordingApiClient api = RecordingApiClient()..answer = null;

      await expectLater(CitizenGUI(api).addProperty(input), systemError);
    });

    test(
      'a saved property with wrong coordinates gives the system error',
      () async {
        final RecordingApiClient api = RecordingApiClient()
          ..answer = <String, Object?>{...savedJson, 'latitude': '40,96'};

        await expectLater(CitizenGUI(api).addProperty(input), systemError);
      },
    );
  });

  group('PropertyFormView', () {
    testWidgets('a new property is saved and the list loads it again', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui();
      await showList(tester, gui);
      await openForm(tester);

      expect(find.text(PropertyFormView.addTitle), findsOneWidget);
      await tester.enterText(
        find.byKey(PropertyFormView.addressFieldKey),
        '  Via Napoli 2  ',
      );
      await choose(tester, PropertyFormView.municipalityFieldKey, 'Nola (NA)');
      await choose(tester, PropertyFormView.roofTypeFieldKey, 'A shed');
      await choose(
        tester,
        PropertyFormView.roofOrientationFieldKey,
        'Sud-ovest',
      );
      await tester.enterText(
        find.byKey(PropertyFormView.availableAreaFieldKey),
        '25,5',
      );
      await save(tester);

      final PropertyInput sent = gui.added.single;
      expect(sent.address, 'Via Napoli 2');
      expect(sent.municipalityId, 2);
      expect(sent.roofType, 'a shed');
      expect(sent.roofOrientation, 'sud-ovest');
      expect(sent.availableArea, 25.5);
      expect(sent.contractedPower, isNull);
      expect(find.byType(PropertyFormView), findsNothing);
      expect(find.text('Via Napoli 2'), findsOneWidget);
      expect(find.text('25,5 m²'), findsOneWidget);
      expect(find.text(PropertyFormView.savedMessage), findsOneWidget);
    });

    testWidgets('required fields and numbers are checked before sending', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui();
      await showList(tester, gui);
      await openForm(tester);

      await tester.enterText(
        find.byKey(PropertyFormView.availableAreaFieldKey),
        '0',
      );
      await tester.enterText(
        find.byKey(PropertyFormView.contractedPowerFieldKey),
        'tre',
      );
      await save(tester);

      expect(
        find.text(PropertyFormView.requiredFieldMessage),
        findsNWidgets(2),
      );
      expect(
        find.text(PropertyFormView.positiveNumberMessage),
        findsNWidgets(2),
      );
      expect(gui.added, isEmpty);
      expect(find.byType(PropertyFormView), findsOneWidget);
    });

    testWidgets('the field errors of the API go under their fields', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..saveError = const ApiException(
          'INVALID_DATA',
          'Indirizzo non trovato',
          <String>['address'],
        );
      await showList(tester, gui);
      await openForm(tester);

      await tester.enterText(
        find.byKey(PropertyFormView.addressFieldKey),
        'Via Inesistente 1',
      );
      await choose(
        tester,
        PropertyFormView.municipalityFieldKey,
        'Cicciano (NA)',
      );
      await save(tester);

      final TextField address = tester.widget(
        find.byKey(PropertyFormView.addressFieldKey),
      );
      expect(address.decoration?.errorText, 'Indirizzo non trovato');
      expect(find.byType(PropertyFormView), findsOneWidget);
    });

    testWidgets('an error that is not about fields is shown in a SnackBar', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..saveError = const ApiException(
          'EXTERNAL_SERVICE_ERROR',
          'Impossibile connettersi al Servizio Mappe, riprovare più tardi',
        );
      await showList(tester, gui);
      await openForm(tester);

      await tester.enterText(
        find.byKey(PropertyFormView.addressFieldKey),
        'Via Roma 10',
      );
      await choose(
        tester,
        PropertyFormView.municipalityFieldKey,
        'Cicciano (NA)',
      );
      await save(tester);

      expect(
        find.widgetWithText(
          SnackBar,
          'Impossibile connettersi al Servizio Mappe, riprovare più tardi',
        ),
        findsOneWidget,
      );
      expect(find.byType(PropertyFormView), findsOneWidget);
    });

    testWidgets('municipalities not loaded: "Riprova" loads them again', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..municipalitiesError = const ApiException(
          ApiClient.networkErrorCode,
          ApiClient.networkErrorMessage,
        );
      await showList(tester, gui);
      await openForm(tester);

      expect(find.text(ApiClient.networkErrorMessage), findsOneWidget);
      gui.municipalitiesError = null;
      await tester.tap(find.text(ErrorMessage.retryLabel));
      await tester.pumpAndSettle();

      expect(gui.municipalityCalls, 2);
      expect(find.byKey(PropertyFormView.addressFieldKey), findsOneWidget);
    });
  });

  group('PropertyDetailsView', () {
    Future<void> openHome(WidgetTester tester, FakeCitizenGui gui) async {
      await showList(tester, gui);
      await tester.tap(find.text('Via Roma 10'));
      await tester.pumpAndSettle();
    }

    testWidgets('it shows the data and an enabled "Genera scheda"', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..properties = <PropertyData>[
          const PropertyData(id: 1, address: 'Via Roma 10', roofType: 'piano'),
        ];
      await openHome(tester, gui);

      expect(find.text(PropertyDetailsView.title), findsOneWidget);
      expect(find.text('Piano'), findsOneWidget);
      expect(find.text(PropertyDetailsView.missingLabel), findsNWidgets(4));
      final FilledButton generate = tester.widget(
        find.widgetWithText(
          FilledButton,
          PropertyDetailsView.generateSheetLabel,
        ),
      );
      // Issue #48: "Genera scheda" starts UC_GCI_15; the missing data of
      // this property are listed (flow 2.a1).
      expect(generate.onPressed, isNotNull);
      await tester.tap(
        find.widgetWithText(
          FilledButton,
          PropertyDetailsView.generateSheetLabel,
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text(MyPropertiesView.incompleteDataTitle), findsOneWidget);
    });

    testWidgets('"Modifica" opens the filled form and shows the saved data', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..properties = <PropertyData>[home];
      await openHome(tester, gui);

      await tester.tap(find.text(PropertyDetailsView.editLabel));
      await tester.pumpAndSettle();
      expect(find.text(PropertyFormView.editTitle), findsOneWidget);
      expect(find.text('Cicciano (NA)'), findsOneWidget);
      await tester.enterText(
        find.byKey(PropertyFormView.availableAreaFieldKey),
        '40',
      );
      await save(tester);

      final (int id, PropertyInput sent) = gui.updated.single;
      expect(id, 1);
      expect(sent.address, 'Via Roma 10');
      expect(sent.municipalityId, 1);
      expect(sent.roofType, 'a falda');
      expect(sent.contractedPower, 3);
      expect(sent.availableArea, 40);
      expect(find.text(PropertyDetailsView.title), findsOneWidget);
      expect(find.text('40 m²'), findsOneWidget);
    });

    testWidgets('"Rimuovi" asks for confirmation, then deletes', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..properties = <PropertyData>[home];
      await openHome(tester, gui);

      await tester.tap(find.text(PropertyDetailsView.removeLabel));
      await tester.pumpAndSettle();
      expect(find.text(PropertyDetailsView.confirmTitle), findsOneWidget);
      await tester.tap(find.text(PropertyDetailsView.cancelLabel));
      await tester.pumpAndSettle();
      expect(gui.removed, isEmpty);
      expect(find.text(PropertyDetailsView.title), findsOneWidget);

      await tester.tap(find.text(PropertyDetailsView.removeLabel));
      await tester.pumpAndSettle();
      await tester.tap(
        find.descendant(
          of: find.byType(AlertDialog),
          matching: find.text(PropertyDetailsView.removeLabel),
        ),
      );
      await tester.pumpAndSettle();

      expect(gui.removed, <int>[1]);
      expect(find.byType(PropertyDetailsView), findsNothing);
      expect(find.text('Non hai ancora aggiunto immobili'), findsOneWidget);
      expect(find.text(PropertyDetailsView.removedMessage), findsOneWidget);
    });

    testWidgets('a refused removal shows the error and keeps the details', (
      WidgetTester tester,
    ) async {
      final FakeCitizenGui gui = FakeCitizenGui()
        ..properties = <PropertyData>[home]
        ..removeError = const ApiException(
          ApiClient.internalErrorCode,
          ApiClient.systemErrorMessage,
        );
      await openHome(tester, gui);

      await tester.tap(find.text(PropertyDetailsView.removeLabel));
      await tester.pumpAndSettle();
      await tester.tap(
        find.descendant(
          of: find.byType(AlertDialog),
          matching: find.text(PropertyDetailsView.removeLabel),
        ),
      );
      await tester.pumpAndSettle();

      expect(
        find.widgetWithText(SnackBar, ApiClient.systemErrorMessage),
        findsOneWidget,
      );
      expect(find.text(PropertyDetailsView.title), findsOneWidget);
    });
  });
}
