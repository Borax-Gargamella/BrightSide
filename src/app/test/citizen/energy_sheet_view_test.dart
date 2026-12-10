import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/energy_sheet_generation_view.dart';
import 'package:brightside_app/citizen/energy_sheet_view.dart';
import 'package:brightside_app/citizen/my_properties_view.dart';
import 'package:brightside_app/citizen/property_details_view.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// [ApiClient] that never answers a request: every call of the fake below is
/// overridden, so nothing reaches it.
class SilentApiClient extends ApiClient {
  SilentApiClient() : super(baseUrl: 'http://localhost');

  @override
  Future<dynamic> get(String path) async => null;

  @override
  Future<dynamic> post(String path, Object body) async => null;
}

const PropertyData home = PropertyData(
  id: 7,
  address: 'Via Roma 12, 80033 Cicciano (NA)',
  roofType: 'a falda',
  roofOrientation: 'sud',
  availableArea: 40,
  contractedPower: 3,
  annualConsumption: 3200,
);

final EnergySheetDetails saved = EnergySheetDetails(
  id: 31,
  generationDate: DateTime(2026, 11, 26),
  systemSize: 2.5,
  propertyId: 7,
  address: home.address,
  incentives: 'Detrazione 50%',
);

/// [CitizenGUI] with the sheet [saved] and the list [sheets] in memory.
class FakeSheetGui extends CitizenGUI {
  FakeSheetGui() : super(SilentApiClient());

  List<EnergySheetSummary> sheets = <EnergySheetSummary>[];
  ApiException? sheetError;
  ApiException? listError;
  final List<int> read = <int>[];
  int listCalls = 0;

  @override
  Future<List<PropertyData>> listProperties() async => <PropertyData>[home];

  @override
  Future<EnergySheetDetails> getEnergySheet(int id) async {
    read.add(id);
    final ApiException? failure = sheetError;
    if (failure != null) {
      throw failure;
    }
    return saved;
  }

  @override
  Future<List<EnergySheetSummary>> listEnergySheets() async {
    listCalls++;
    final ApiException? failure = listError;
    if (failure != null) {
      throw failure;
    }
    return sheets;
  }

  @override
  Future<SheetGenerationSummary> startSheetGeneration(int propertyId) async =>
      const SheetGenerationSummary(propertyData: home);

  @override
  Future<EnergySheetSaved> generateEnergySheet(int propertyId) async =>
      const EnergySheetSaved(
        energySheetId: 31,
        message: 'Scheda energetica salvata con successo',
      );
}

EnergySheetSummary summary(int id, int propertyId, DateTime date) =>
    EnergySheetSummary(
      id: id,
      generationDate: date,
      systemSize: 2.5,
      address: home.address,
      propertyId: propertyId,
    );

Future<void> pumpPage(WidgetTester tester, Widget page) async {
  tester.view.physicalSize = const Size(800, 1600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(theme: buildBrightSideTheme(), home: page),
  );
}

Future<void> openSheetsOfHome(WidgetTester tester, FakeSheetGui gui) async {
  await pumpPage(tester, Scaffold(body: MyPropertiesView(citizenGui: gui)));
  await tester.pumpAndSettle();
  await tester.tap(find.text(home.address));
  await tester.pumpAndSettle();
  await tester.tap(find.text(PropertyDetailsView.sheetsTitle));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('RF_GCI_15 the sheet shows its data, kWp and "Non disponibile"', (
    WidgetTester tester,
  ) async {
    final FakeSheetGui gui = FakeSheetGui();
    await pumpPage(tester, EnergySheetView(citizenGui: gui, energySheetId: 31));

    expect(find.byType(LoadingIndicator), findsOneWidget);
    await tester.pumpAndSettle();

    expect(gui.read, <int>[31]);
    expect(find.text(home.address), findsOneWidget);
    expect(find.text('26/11/2026'), findsOneWidget);
    expect(find.text('2,5 kWp'), findsOneWidget);
    expect(find.text('Detrazione 50%'), findsOneWidget);
    expect(find.text(EnergySheetView.notAvailableLabel), findsNWidgets(2));
    expect(find.byTooltip('Assistente'), findsOneWidget);
  });

  testWidgets('RF_GCI_15 an error of the sheet shows "Riprova"', (
    WidgetTester tester,
  ) async {
    final FakeSheetGui gui = FakeSheetGui()
      ..sheetError = const ApiException('NOT_FOUND', 'Risorsa non trovata');
    await pumpPage(tester, EnergySheetView(citizenGui: gui, energySheetId: 31));
    await tester.pumpAndSettle();

    expect(find.text('Risorsa non trovata'), findsOneWidget);
    gui.sheetError = null;
    await tester.tap(find.text(ErrorMessage.retryLabel));
    await tester.pumpAndSettle();

    expect(gui.read, <int>[31, 31]);
    expect(find.text('2,5 kWp'), findsOneWidget);
  });

  testWidgets('RF_GCI_15 the details list the sheets of the property', (
    WidgetTester tester,
  ) async {
    final FakeSheetGui gui = FakeSheetGui()
      ..sheets = <EnergySheetSummary>[
        summary(31, 7, DateTime(2026, 11, 26)),
        summary(32, 8, DateTime(2026, 11, 20)),
      ];
    await openSheetsOfHome(tester, gui);

    expect(gui.listCalls, 1);
    expect(
      find.text(PropertyDetailsView.sheetLabel(DateTime(2026, 11, 26))),
      findsOneWidget,
    );
    expect(
      find.text(PropertyDetailsView.sheetLabel(DateTime(2026, 11, 20))),
      findsNothing,
    );

    await tester.tap(
      find.text(PropertyDetailsView.sheetLabel(DateTime(2026, 11, 26))),
    );
    await tester.pumpAndSettle();

    expect(find.byType(EnergySheetView), findsOneWidget);
    expect(gui.read, <int>[31]);
  });

  testWidgets('RF_GCI_15 the details without sheets say so', (
    WidgetTester tester,
  ) async {
    final FakeSheetGui gui = FakeSheetGui();
    await openSheetsOfHome(tester, gui);

    expect(find.text(PropertyDetailsView.noSheetsMessage), findsOneWidget);
  });

  testWidgets('RF_GCI_15 an error of the sheets list shows "Riprova"', (
    WidgetTester tester,
  ) async {
    final FakeSheetGui gui = FakeSheetGui()
      ..listError = const ApiException(
        ApiClient.networkErrorCode,
        ApiClient.networkErrorMessage,
      );
    await openSheetsOfHome(tester, gui);

    expect(find.text(ApiClient.networkErrorMessage), findsOneWidget);
    gui
      ..listError = null
      ..sheets = <EnergySheetSummary>[summary(31, 7, DateTime(2026, 11, 26))];
    await tester.tap(find.text(ErrorMessage.retryLabel));
    await tester.pumpAndSettle();

    expect(gui.listCalls, 2);
    expect(
      find.text(PropertyDetailsView.sheetLabel(DateTime(2026, 11, 26))),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCI_15 the confirmation opens the saved sheet', (
    WidgetTester tester,
  ) async {
    final FakeSheetGui gui = FakeSheetGui();
    await pumpPage(tester, Scaffold(body: MyPropertiesView(citizenGui: gui)));
    await tester.pumpAndSettle();
    await tester.tap(find.text(MyPropertiesView.generateSheetLabel));
    await tester.pumpAndSettle();
    await tester.tap(
      find.widgetWithText(
        FilledButton,
        EnergySheetGenerationView.generateLabel,
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text(EnergySheetGenerationView.showSheetLabel));
    await tester.pumpAndSettle();

    expect(find.byType(EnergySheetView), findsOneWidget);
    expect(gui.read, <int>[31]);
  });
}
