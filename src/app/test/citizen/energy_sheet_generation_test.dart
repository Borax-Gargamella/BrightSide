import 'dart:async';

import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/consumption_view.dart';
import 'package:brightside_app/citizen/energy_sheet_generation_view.dart';
import 'package:brightside_app/citizen/my_properties_view.dart';
import 'package:brightside_app/citizen/property_details_view.dart';
import 'package:brightside_app/citizen/property_form_view.dart';
import 'package:brightside_app/routes.dart';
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

/// Message of `INVALID_DATA` for incomplete data (`docs/conventions.md` 4.2).
const String incompleteMessage =
    'Dati dell\'immobile incompleti: completali prima di generare la scheda';

/// Success message of step 4.
const String savedMessage = 'Scheda energetica salvata con successo';

/// Message of flow 4.b1.
const String systemErrorMessage = 'Errore di sistema, riprovare più tardi';

/// Property of the right frame of `cp_UC_GCI_15.md`.
const PropertyData frame = PropertyData(
  id: 7,
  address: 'Via Roma 12, 80033 Cicciano (NA)',
  municipalityId: 1,
  roofType: 'Falda inclinata',
  roofOrientation: 'Sud',
  availableArea: 40,
  contractedPower: 3,
  annualConsumption: 3200,
);

/// [frame] with one datum missing, as in TC_GCI_15_1 to TC_GCI_15_6.
PropertyData frameWithout(String field) => PropertyData(
  id: frame.id,
  address: field == 'address' ? '' : frame.address,
  municipalityId: frame.municipalityId,
  roofType: field == 'roofType' ? null : frame.roofType,
  roofOrientation: field == 'roofOrientation' ? null : frame.roofOrientation,
  availableArea: field == 'availableArea' ? null : frame.availableArea,
  contractedPower: field == 'contractedPower' ? null : frame.contractedPower,
  annualConsumption: field == 'annualConsumption'
      ? null
      : frame.annualConsumption,
);

/// [CitizenGUI] that answers in memory, on a [RecordingApiClient] so that no
/// request ever leaves the test.
class FakeSheetGui extends CitizenGUI {
  FakeSheetGui(this.properties) : super(RecordingApiClient());

  List<PropertyData> properties;

  /// Error of the summary, for example `INVALID_DATA` with the missing data.
  ApiException? startError;

  /// Error of the generation; cleared to make "Riprova" succeed.
  ApiException? generateError;

  /// When set, the generation waits for it.
  Completer<void>? pending;

  final List<int> started = <int>[];
  final List<int> generated = <int>[];

  @override
  Future<List<PropertyData>> listProperties() async => properties;

  @override
  Future<List<MunicipalityData>> listMunicipalities() async =>
      const <MunicipalityData>[
        MunicipalityData(id: 1, name: 'Cicciano', province: 'NA'),
      ];

  @override
  Future<SheetGenerationSummary> startSheetGeneration(int propertyId) async {
    started.add(propertyId);
    final ApiException? failure = startError;
    if (failure != null) {
      throw failure;
    }
    return SheetGenerationSummary(
      propertyData: properties.firstWhere(
        (PropertyData item) => item.id == propertyId,
      ),
    );
  }

  @override
  Future<EnergySheetSaved> generateEnergySheet(int propertyId) async {
    generated.add(propertyId);
    await pending?.future;
    final ApiException? failure = generateError;
    if (failure != null) {
      throw failure;
    }
    return const EnergySheetSaved(energySheetId: 31, message: savedMessage);
  }

  @override
  Future<List<EnergySheetSummary>> listEnergySheets() async =>
      <EnergySheetSummary>[];
}

/// "I miei immobili" with [gui], on a screen tall enough for every page.
Future<void> showList(WidgetTester tester, FakeSheetGui gui) async {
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

/// Taps "Genera scheda" on the card of the property.
Future<void> selectProperty(WidgetTester tester) async {
  await tester.tap(find.text(MyPropertiesView.generateSheetLabel));
  await tester.pumpAndSettle();
}

/// The incomplete data of [field] give the warning with its label.
Future<void> expectWarning(
  WidgetTester tester,
  String field,
  String label,
) async {
  final FakeSheetGui gui = FakeSheetGui(<PropertyData>[frameWithout(field)])
    ..startError = ApiException('INVALID_DATA', incompleteMessage, <String>[
      field,
    ]);
  await showList(tester, gui);

  await selectProperty(tester);

  expect(gui.started, <int>[7]);
  final Finder dialog = find.byType(AlertDialog);
  expect(
    find.descendant(
      of: dialog,
      matching: find.text(MyPropertiesView.incompleteDataTitle),
    ),
    findsOneWidget,
  );
  expect(
    find.descendant(of: dialog, matching: find.text(incompleteMessage)),
    findsOneWidget,
  );
  expect(
    find.descendant(of: dialog, matching: find.text('• $label')),
    findsOneWidget,
  );
  expect(find.byType(EnergySheetGenerationView), findsNothing);
  expect(gui.generated, isEmpty);
}

/// The warning offers the property form, not the consumption screen.
Future<void> expectPropertyFormOffered(WidgetTester tester) async {
  expect(find.text(MyPropertiesView.completeConsumptionLabel), findsNothing);
  await tester.tap(find.text(MyPropertiesView.completePropertyLabel));
  await tester.pumpAndSettle();
  expect(find.byType(PropertyFormView), findsOneWidget);
}

/// Opens the summary of the right frame.
Future<FakeSheetGui> openSummary(WidgetTester tester) async {
  final FakeSheetGui gui = FakeSheetGui(<PropertyData>[frame]);
  await showList(tester, gui);
  await selectProperty(tester);
  expect(find.byType(EnergySheetGenerationView), findsOneWidget);
  return gui;
}

Future<void> confirm(WidgetTester tester) async {
  await tester.tap(
    find.widgetWithText(FilledButton, EnergySheetGenerationView.generateLabel),
  );
  await tester.pumpAndSettle();
}

/// [UserGUI] without a backend: counts the logouts.
class FakeUserGui extends UserGUI {
  FakeUserGui()
    : super(
        ApiClient(baseUrl: 'http://localhost'),
        Session(token: 't', role: 'CITIZEN'),
      );

  int logouts = 0;

  @override
  Future<void> logout() async {
    logouts++;
  }
}

/// Message of an expired token (`docs/conventions.md` 3.4).
const String expiredMessage = "Sessione scaduta, effettuare di nuovo l'accesso";

/// "I miei immobili" with [gui] and [user], with a login page to go back to.
Future<void> showListWithLogin(
  WidgetTester tester,
  FakeSheetGui gui,
  FakeUserGui user,
) async {
  tester.view.physicalSize = const Size(800, 1600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      theme: buildBrightSideTheme(),
      routes: <String, WidgetBuilder>{
        Routes.login: (_) => const Scaffold(body: Text('login page')),
      },
      home: Scaffold(
        body: MyPropertiesView(citizenGui: gui, userGui: user),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

/// The data refused by the calculation give the message of the server with
/// "Completa dati immobile", which opens the property form, and no
/// "Riprova" nor "Dati mancanti".
Future<void> expectRefused(WidgetTester tester, ApiException error) async {
  final FakeSheetGui gui = await openSummary(tester);
  gui.generateError = error;

  await confirm(tester);

  expect(find.text(error.message), findsOneWidget);
  expect(find.textContaining(MyPropertiesView.missingDataIntro), findsNothing);
  expect(find.text(ErrorMessage.retryLabel), findsNothing);
  expect(find.text(savedMessage), findsNothing);

  await tester.tap(
    find.widgetWithText(FilledButton, MyPropertiesView.completePropertyLabel),
  );
  await tester.pumpAndSettle();

  expect(find.byType(PropertyFormView), findsOneWidget);
  expect(gui.generated, <int>[7]);
}

void main() {
  group('UC_GCI_15 incomplete data (flow 2.a1)', () {
    testWidgets('TC_GCI_15_1 missing address warns and offers the property '
        'form', (WidgetTester tester) async {
      await expectWarning(tester, 'address', 'Indirizzo');
      await expectPropertyFormOffered(tester);
    });

    testWidgets('TC_GCI_15_2 missing roof type warns with its label', (
      WidgetTester tester,
    ) async {
      await expectWarning(tester, 'roofType', 'Tipologia del tetto');
      await expectPropertyFormOffered(tester);
    });

    testWidgets('TC_GCI_15_3 missing roof orientation warns with its label', (
      WidgetTester tester,
    ) async {
      await expectWarning(tester, 'roofOrientation', 'Orientamento del tetto');
      await expectPropertyFormOffered(tester);
    });

    testWidgets('TC_GCI_15_4 missing available area warns with its label', (
      WidgetTester tester,
    ) async {
      await expectWarning(tester, 'availableArea', 'Superficie disponibile');
      await expectPropertyFormOffered(tester);
    });

    testWidgets('TC_GCI_15_5 missing contracted power warns with its label', (
      WidgetTester tester,
    ) async {
      await expectWarning(tester, 'contractedPower', 'Potenza impegnata');
      await expectPropertyFormOffered(tester);
    });

    testWidgets('TC_GCI_15_6 missing consumption offers the consumption '
        'screen', (WidgetTester tester) async {
      await expectWarning(tester, 'annualConsumption', 'Consumi annui');

      expect(find.text(MyPropertiesView.completePropertyLabel), findsNothing);
      await tester.tap(find.text(MyPropertiesView.completeConsumptionLabel));
      await tester.pumpAndSettle();

      expect(find.byType(ConsumptionView), findsOneWidget);
    });

    testWidgets('RF_GCI_15 "Chiudi" closes the warning on the list', (
      WidgetTester tester,
    ) async {
      await expectWarning(tester, 'annualConsumption', 'Consumi annui');

      await tester.tap(find.text(MyPropertiesView.closeLabel));
      await tester.pumpAndSettle();

      expect(find.byType(AlertDialog), findsNothing);
      expect(find.byType(MyPropertiesView), findsOneWidget);
    });
  });

  group('UC_GCI_15 summary and generation', () {
    testWidgets('RF_GCI_15 the summary shows the data of step 2', (
      WidgetTester tester,
    ) async {
      await openSummary(tester);

      for (final String text in <String>[
        EnergySheetGenerationView.summaryHeading,
        'Via Roma 12, 80033 Cicciano (NA)',
        'Falda inclinata',
        'Sud',
        '40 m²',
        '3 kW',
        '3.200 kWh/anno',
        ...EnergySheetGenerationView.fieldLabels.values,
      ]) {
        expect(find.text(text), findsOneWidget, reason: text);
      }
      expect(find.byTooltip('Assistente'), findsOneWidget);
    });

    testWidgets('TC_GCI_15_7 Annulla returns to the user area without '
        'saving', (WidgetTester tester) async {
      final FakeSheetGui gui = await openSummary(tester);

      await tester.tap(
        find.widgetWithText(
          OutlinedButton,
          EnergySheetGenerationView.cancelLabel,
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(EnergySheetGenerationView), findsNothing);
      expect(find.byType(MyPropertiesView), findsOneWidget);
      expect(gui.generated, isEmpty);
    });

    testWidgets('TC_GCI_15_8 save error shows the message and Riprova', (
      WidgetTester tester,
    ) async {
      final FakeSheetGui gui = await openSummary(tester);
      gui.generateError = const ApiException(
        'DATA_PERSISTENCE_ERROR',
        systemErrorMessage,
      );

      await confirm(tester);

      expect(find.text(systemErrorMessage), findsOneWidget);
      expect(find.text(ErrorMessage.retryLabel), findsOneWidget);
      expect(find.text(savedMessage), findsNothing);

      gui.generateError = null;
      await tester.tap(find.text(ErrorMessage.retryLabel));
      await tester.pumpAndSettle();

      expect(gui.generated, <int>[7, 7]);
      expect(find.text(systemErrorMessage), findsNothing);
      expect(find.text(EnergySheetGenerationView.doneHeading), findsOneWidget);
    });

    testWidgets('TC_GCI_15_9 Genera scheda shows the success message', (
      WidgetTester tester,
    ) async {
      final FakeSheetGui gui = await openSummary(tester);

      await confirm(tester);

      expect(gui.generated, <int>[7]);
      expect(find.widgetWithText(SnackBar, savedMessage), findsOneWidget);
      expect(find.text(EnergySheetGenerationView.doneHeading), findsOneWidget);
      expect(
        find.text(EnergySheetGenerationView.linkedTo(frame.address)),
        findsOneWidget,
      );

      await tester.tap(find.text(EnergySheetGenerationView.backToListLabel));
      await tester.pumpAndSettle();

      expect(find.byType(EnergySheetGenerationView), findsNothing);
      expect(find.byType(MyPropertiesView), findsOneWidget);
    });

    testWidgets('RF_GCI_15 while saving a loading indicator and disabled '
        'buttons', (WidgetTester tester) async {
      final FakeSheetGui gui = await openSummary(tester);
      gui.pending = Completer<void>();

      await tester.tap(
        find.widgetWithText(
          FilledButton,
          EnergySheetGenerationView.generateLabel,
        ),
      );
      await tester.pump();

      expect(find.byType(LoadingIndicator), findsOneWidget);
      expect(
        find.text(EnergySheetGenerationView.savingMessage),
        findsOneWidget,
      );
      final FilledButton generate = tester.widget(
        find.widgetWithText(
          FilledButton,
          EnergySheetGenerationView.generateLabel,
        ),
      );
      final OutlinedButton cancel = tester.widget(
        find.widgetWithText(
          OutlinedButton,
          EnergySheetGenerationView.cancelLabel,
        ),
      );
      expect(generate.onPressed, isNull);
      expect(cancel.onPressed, isNull);

      gui.pending!.complete();
      await tester.pumpAndSettle();
      expect(find.byType(LoadingIndicator), findsNothing);
      expect(gui.generated, <int>[7]);
    });

    testWidgets('RF_GCI_15 PVGIS down shows its message and Riprova', (
      WidgetTester tester,
    ) async {
      final FakeSheetGui gui = await openSummary(tester);
      gui.generateError = const ApiException(
        'EXTERNAL_SERVICE_ERROR',
        'Il servizio di calcolo non risponde, riprovare più tardi',
      );

      await confirm(tester);

      expect(
        find.text('Il servizio di calcolo non risponde, riprovare più tardi'),
        findsOneWidget,
      );
      expect(find.text(ErrorMessage.retryLabel), findsOneWidget);
    });

    testWidgets('RF_GCI_15 data missing at the confirmation are listed', (
      WidgetTester tester,
    ) async {
      final FakeSheetGui gui = await openSummary(tester);
      gui.generateError = const ApiException(
        'INVALID_DATA',
        incompleteMessage,
        <String>['annualConsumption'],
      );

      await confirm(tester);

      expect(
        find.text(
          '$incompleteMessage\n${MyPropertiesView.missingDataIntro} '
          'Consumi annui',
        ),
        findsOneWidget,
      );
    });

    testWidgets('RF_GCI_15 an error of the summary is shown in a message', (
      WidgetTester tester,
    ) async {
      final FakeSheetGui gui = FakeSheetGui(<PropertyData>[frame])
        ..startError = const ApiException(
          ApiClient.networkErrorCode,
          ApiClient.networkErrorMessage,
        );
      await showList(tester, gui);

      await selectProperty(tester);

      expect(
        find.widgetWithText(SnackBar, ApiClient.networkErrorMessage),
        findsOneWidget,
      );
      expect(find.byType(EnergySheetGenerationView), findsNothing);
    });

    testWidgets('RF_GCI_15 "Genera scheda" of the details starts the same '
        'flow, and Annulla goes back to the list', (WidgetTester tester) async {
      final FakeSheetGui gui = FakeSheetGui(<PropertyData>[frame]);
      await showList(tester, gui);
      await tester.tap(find.text(frame.address));
      await tester.pumpAndSettle();
      expect(find.byType(PropertyDetailsView), findsOneWidget);

      await tester.tap(
        find.widgetWithText(
          FilledButton,
          PropertyDetailsView.generateSheetLabel,
        ),
      );
      await tester.pumpAndSettle();
      expect(gui.started, <int>[7]);
      expect(find.byType(EnergySheetGenerationView), findsOneWidget);

      await tester.tap(
        find.widgetWithText(
          OutlinedButton,
          EnergySheetGenerationView.cancelLabel,
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(PropertyDetailsView), findsNothing);
      expect(find.byType(MyPropertiesView), findsOneWidget);
      expect(gui.generated, isEmpty);
    });
  });

  group('UC_GCI_15 data refused by the calculation and expired session', () {
    testWidgets('RF_GCI_15 coordinates refused show the message and Completa '
        'dati immobile', (WidgetTester tester) async {
      await expectRefused(
        tester,
        const ApiException(
          'INVALID_DATA',
          'Coordinate fuori dalla copertura del servizio di calcolo',
          <String>['latitude', 'longitude'],
        ),
      );
    });

    testWidgets('RF_GCI_15 roof refused shows the message and Completa dati '
        'immobile', (WidgetTester tester) async {
      await expectRefused(
        tester,
        const ApiException(
          'INVALID_DATA',
          'Dati non validi, controllare i campi evidenziati',
          <String>['roofType'],
        ),
      );
    });

    test('RF_GCI_15 the completeness message is not refused data', () {
      expect(
        EnergySheetGenerationView.isRefusedData(
          const ApiException('INVALID_DATA', incompleteMessage, <String>[
            'roofType',
          ]),
        ),
        isFalse,
      );
      expect(
        EnergySheetGenerationView.isRefusedData(
          const ApiException('DATA_PERSISTENCE_ERROR', systemErrorMessage),
        ),
        isFalse,
      );
    });

    testWidgets('RF_GCI_15 an expired session at the start clears the '
        'session and opens the login page', (WidgetTester tester) async {
      final FakeUserGui user = FakeUserGui();
      final FakeSheetGui gui = FakeSheetGui(<PropertyData>[frame])
        ..startError = const ApiException(
          ApiClient.unauthorizedCode,
          expiredMessage,
        );
      await showListWithLogin(tester, gui, user);

      await selectProperty(tester);

      expect(user.logouts, 1);
      expect(find.text('login page'), findsOneWidget);
      expect(find.text(expiredMessage), findsOneWidget);
      expect(find.byType(MyPropertiesView), findsNothing);
      expect(find.byType(EnergySheetGenerationView), findsNothing);
    });

    testWidgets('RF_GCI_15 an expired session at the generation clears the '
        'session and opens the login page', (WidgetTester tester) async {
      final FakeUserGui user = FakeUserGui();
      final FakeSheetGui gui = FakeSheetGui(<PropertyData>[frame]);
      await showListWithLogin(tester, gui, user);
      await selectProperty(tester);
      expect(find.byType(EnergySheetGenerationView), findsOneWidget);
      gui.generateError = const ApiException(
        ApiClient.unauthorizedCode,
        expiredMessage,
      );

      await confirm(tester);

      expect(gui.generated, <int>[7]);
      expect(user.logouts, 1);
      expect(find.text('login page'), findsOneWidget);
      expect(find.text(expiredMessage), findsOneWidget);
      expect(find.byType(EnergySheetGenerationView), findsNothing);
      expect(find.text(ErrorMessage.retryLabel), findsNothing);
    });
  });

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
