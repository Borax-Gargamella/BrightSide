import 'dart:async';

import 'package:brightside_app/citizen/campaign_details_view.dart';
import 'package:brightside_app/citizen/campaigns_view.dart';
import 'package:brightside_app/citizen/citizen_gui.dart';
import 'package:brightside_app/citizen/enrollment_view.dart';
import 'package:brightside_app/home_shell.dart';
import 'package:brightside_app/routes.dart';
import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const CampaignPackage solo = CampaignPackage(
  id: 1,
  name: 'Solo impianto',
  description: 'Impianto fotovoltaico senza accumulo',
);
const CampaignPackage battery = CampaignPackage(
  id: 2,
  name: 'Impianto + batteria',
  description: 'Impianto fotovoltaico con batteria di accumulo',
);

CitizenCampaign campaign({
  int id = 10,
  String name = 'Cicciano Solare',
  int municipalityId = 3,
  String status = 'OPEN',
  int enrollmentCount = 42,
  List<CampaignPackage> packages = const <CampaignPackage>[solo, battery],
}) => CitizenCampaign(
  id: id,
  name: name,
  municipalityId: municipalityId,
  municipality: 'Cicciano',
  province: 'NA',
  openingDate: DateTime(2026, 11, 1),
  closingDate: DateTime(2027, 1, 31),
  minEnrollments: 50,
  enrollmentCount: enrollmentCount,
  status: status,
  packages: packages,
);

EnergySheetSummary sheet({int id = 5, int? municipalityId = 3}) =>
    EnergySheetSummary(
      id: id,
      generationDate: DateTime(2026, 11, 20),
      systemSize: 4.5,
      address: 'Via Roma $id, Cicciano (NA)',
      annualConsumption: 3200,
      municipalityId: municipalityId,
      municipality: 'Cicciano',
      province: 'NA',
    );

/// [CitizenGUI] without a backend for the campaign pages.
class FakeCampaignsGui extends CitizenGUI {
  FakeCampaignsGui() : super(ApiClient(baseUrl: 'http://localhost'));

  List<CitizenCampaign> campaigns = <CitizenCampaign>[];
  List<EnergySheetSummary> sheets = <EnergySheetSummary>[];
  ApiException? listError;
  ApiException? joinError;
  Completer<EnrollmentOutcome>? joinGate;
  int listCalls = 0;
  final List<(int, int, int)> joins = <(int, int, int)>[];

  @override
  Future<List<CitizenCampaign>> listCampaigns() async {
    listCalls++;
    final ApiException? error = listError;
    if (error != null) {
      throw error;
    }
    return campaigns;
  }

  @override
  Future<CitizenCampaign> getCampaign(int id) async =>
      campaigns.firstWhere((CitizenCampaign item) => item.id == id);

  @override
  Future<List<EnergySheetSummary>> listEnergySheets() async => sheets;

  @override
  Future<EnrollmentOutcome> joinCampaign({
    required int campaignId,
    required int packageId,
    required int energySheetId,
  }) async {
    joins.add((campaignId, packageId, energySheetId));
    final ApiException? error = joinError;
    if (error != null) {
      throw error;
    }
    final Completer<EnrollmentOutcome>? gate = joinGate;
    if (gate != null) {
      return gate.future;
    }
    return const EnrollmentOutcome(
      enrollmentId: 99,
      enrollmentCount: 43,
      message: 'Adesione registrata con successo',
    );
  }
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

/// Opens the "Campagne" tab of the home shell, on a phone.
Future<void> pumpCampaigns(WidgetTester tester, FakeCampaignsGui gui) async {
  tester.view.physicalSize = const Size(1080, 2340);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      theme: buildBrightSideTheme(),
      home: HomeShell(initialTab: HomeTab.campaigns, citizenGui: gui),
    ),
  );
  await tester.pumpAndSettle();
}

Future<void> tapText(WidgetTester tester, String text) async {
  final Finder finder = find.text(text).last;
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

/// From the list to the enrollment page of the first campaign.
Future<void> openEnrollment(WidgetTester tester) async {
  await tapText(tester, CampaignsView.selectLabel);
  await tapText(tester, CampaignDetailsView.joinLabel);
}

void main() {
  testWidgets(
    'RF_GCI_4 empty list: "Nessuna campagna aperta nei tuoi Comuni"',
    (WidgetTester tester) async {
      await pumpCampaigns(tester, FakeCampaignsGui());

      expect(
        find.text('Nessuna campagna aperta nei tuoi Comuni'),
        findsOneWidget,
      );
      expect(find.text(CampaignsView.selectLabel), findsNothing);
    },
  );

  testWidgets('RF_GCI_4 the list shows name, closing date, enrollments and '
      'packages', (WidgetTester tester) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..campaigns = <CitizenCampaign>[
        campaign(),
        campaign(
          id: 11,
          name: 'Nola Energia',
          packages: <CampaignPackage>[solo],
        ),
      ];

    await pumpCampaigns(tester, gui);

    expect(find.text(CampaignsView.intro), findsOneWidget);
    expect(find.text('Cicciano Solare'), findsOneWidget);
    expect(find.text('Nola Energia'), findsOneWidget);
    expect(find.text('Aperta'), findsNWidgets(2));
    expect(find.text('Comune di Cicciano (NA)'), findsNWidgets(2));
    expect(find.textContaining('31/01/2027', findRichText: true), findsWidgets);
    expect(find.textContaining('42/50', findRichText: true), findsWidgets);
    expect(
      find.textContaining(
        'Solo impianto, Impianto + batteria',
        findRichText: true,
      ),
      findsOneWidget,
    );
    expect(find.text(CampaignsView.selectLabel), findsNWidgets(2));
  });

  testWidgets('RF_GCI_4 a list error shows "Riprova", which reads again', (
    WidgetTester tester,
  ) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..listError = const ApiException(
        'DATABASE_CONNECTION_ERROR',
        'Impossibile connettersi al database, riprovare più tardi',
      );
    await pumpCampaigns(tester, gui);

    expect(
      find.text('Impossibile connettersi al database, riprovare più tardi'),
      findsOneWidget,
    );

    gui
      ..listError = null
      ..campaigns = <CitizenCampaign>[campaign()];
    await tapText(tester, ErrorMessage.retryLabel);

    expect(find.text('Cicciano Solare'), findsOneWidget);
    expect(gui.listCalls, 2);
  });

  testWidgets('RF_GCI_4 details show dates, threshold, packages and '
      '"Aderisci"', (WidgetTester tester) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..campaigns = <CitizenCampaign>[campaign()];
    await pumpCampaigns(tester, gui);

    await tapText(tester, CampaignsView.selectLabel);

    expect(find.byType(CampaignDetailsView), findsOneWidget);
    expect(
      find.textContaining('01/11/2026', findRichText: true),
      findsOneWidget,
    );
    expect(
      find.textContaining('31/01/2027', findRichText: true),
      findsOneWidget,
    );
    expect(
      find.textContaining('Soglia minima', findRichText: true),
      findsOneWidget,
    );
    expect(
      find.text('Impianto fotovoltaico con batteria di accumulo'),
      findsOneWidget,
    );
    expect(find.text(CampaignDetailsView.joinLabel), findsOneWidget);
    expect(find.byTooltip('Assistente'), findsOneWidget);

    await tapText(tester, CampaignDetailsView.backLabel);
    expect(find.byType(CampaignDetailsView), findsNothing);
    expect(gui.listCalls, 2);
  });

  testWidgets('RF_GCI_4 a campaign that has closed cannot be joined', (
    WidgetTester tester,
  ) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..campaigns = <CitizenCampaign>[campaign(status: 'CLOSED')];
    await pumpCampaigns(tester, gui);

    await tapText(tester, CampaignsView.selectLabel);

    expect(find.text('Chiusa'), findsOneWidget);
    expect(find.text(CampaignDetailsView.joinLabel), findsNothing);
    expect(find.text(CampaignDetailsView.closedMessage), findsOneWidget);
  });

  testWidgets('RF_GCI_5 join success: the outcome, then "Torna alle Campagne" '
      'reads the list again', (WidgetTester tester) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..campaigns = <CitizenCampaign>[campaign()]
      ..sheets = <EnergySheetSummary>[sheet()];
    await pumpCampaigns(tester, gui);
    await openEnrollment(tester);

    expect(find.text(EnrollmentView.packageTitle), findsOneWidget);
    expect(find.text('Immobile: Via Roma 5, Cicciano (NA)'), findsOneWidget);
    expect(
      find.text(
        'Impianto: 4,5 kWp (Consumi: 3.200 kWh) · generata il 20/11/2026',
      ),
      findsOneWidget,
    );
    // Two packages: none is chosen yet, so "Aderisci" waits.
    expect(find.text(EnrollmentView.chooseHint), findsOneWidget);

    await tapText(tester, 'Impianto + batteria');
    await tapText(tester, EnrollmentView.joinLabel);

    expect(gui.joins, <(int, int, int)>[(10, 2, 5)]);
    expect(find.text(EnrollmentView.outcomeTitle), findsOneWidget);
    expect(
      find.text('Scheda energetica inviata alla campagna “Cicciano Solare”.'),
      findsOneWidget,
    );
    expect(find.textContaining('43/50', findRichText: true), findsOneWidget);

    await tapText(tester, EnrollmentView.backToCampaignsLabel);

    expect(find.byType(EnrollmentView), findsNothing);
    expect(find.byType(CampaignDetailsView), findsNothing);
    expect(find.text(CampaignsView.intro), findsOneWidget);
    expect(gui.listCalls, 2);
  });

  testWidgets('RF_GCI_5 conflict: the message under "ATTENZIONE!", the sheet '
      'highlighted and the choices kept', (WidgetTester tester) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..campaigns = <CitizenCampaign>[
        campaign(packages: <CampaignPackage>[solo]),
      ]
      ..sheets = <EnergySheetSummary>[sheet()]
      ..joinError = const ApiException(
        'CONFLICT',
        'Hai già aderito a questa campagna con questa scheda energetica',
        <String>['energySheetId'],
      );
    await pumpCampaigns(tester, gui);
    await openEnrollment(tester);

    // One package and one sheet: both are already chosen.
    await tapText(tester, EnrollmentView.joinLabel);

    expect(find.text(EnrollmentView.warningTitle), findsOneWidget);
    expect(
      find.text(
        'Hai già aderito a questa campagna con questa scheda energetica',
      ),
      findsOneWidget,
    );
    final Card sheets = tester.widget<Card>(
      find.descendant(
        of: find.byKey(EnrollmentView.sheetSectionKey),
        matching: find.byType(Card),
      ),
    );
    expect(
      (sheets.shape! as RoundedRectangleBorder).side.color,
      brightSideError,
    );
    final Card packages = tester.widget<Card>(
      find.descendant(
        of: find.byKey(EnrollmentView.packageSectionKey),
        matching: find.byType(Card),
      ),
    );
    expect(packages.shape, isNull);
    expect(find.text(EnrollmentView.outcomeTitle), findsNothing);

    gui.joinError = null;
    await tapText(tester, EnrollmentView.joinLabel);
    expect(gui.joins, <(int, int, int)>[(10, 1, 5), (10, 1, 5)]);
    expect(find.text(EnrollmentView.outcomeTitle), findsOneWidget);
  });

  testWidgets('RF_GCI_5 only the sheets of the municipality of the campaign '
      'are offered', (WidgetTester tester) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..campaigns = <CitizenCampaign>[campaign()]
      ..sheets = <EnergySheetSummary>[
        sheet(),
        sheet(id: 6, municipalityId: 4),
        sheet(id: 7, municipalityId: null),
      ];
    await pumpCampaigns(tester, gui);
    await openEnrollment(tester);

    expect(find.text('Immobile: Via Roma 5, Cicciano (NA)'), findsOneWidget);
    expect(find.text('Immobile: Via Roma 6, Cicciano (NA)'), findsNothing);
    expect(find.text('Immobile: Via Roma 7, Cicciano (NA)'), findsNothing);
  });

  testWidgets('RF_GCI_5 without energy sheets: "Genera prima la scheda '
      'energetica di un immobile" opens the "Immobili" tab', (
    WidgetTester tester,
  ) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..campaigns = <CitizenCampaign>[campaign()];
    await pumpCampaigns(tester, gui);
    await openEnrollment(tester);

    expect(find.text(EnrollmentView.noSheetHeading), findsOneWidget);
    expect(find.text(EnrollmentView.joinLabel), findsNothing);

    await tapText(tester, EnrollmentView.openPropertiesLabel);

    expect(find.byType(EnrollmentView), findsNothing);
    expect(
      find.descendant(
        of: find.byType(AppBar),
        matching: find.text('Gestione Immobile'),
      ),
      findsOneWidget,
    );
  });

  testWidgets('RNF_US_1 while joining the button shows progress and the '
      'choices cannot change', (WidgetTester tester) async {
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..campaigns = <CitizenCampaign>[campaign()]
      ..sheets = <EnergySheetSummary>[sheet()]
      ..joinGate = Completer<EnrollmentOutcome>();
    await pumpCampaigns(tester, gui);
    await openEnrollment(tester);
    await tapText(tester, 'Solo impianto');

    final Finder join = find.widgetWithText(
      FilledButton,
      EnrollmentView.joinLabel,
    );
    await tester.ensureVisible(join);
    await tester.tap(join);
    await tester.pump();

    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    await tester.tap(find.text('Impianto + batteria'));
    await tester.pump();
    gui.joinGate!.complete(
      const EnrollmentOutcome(
        enrollmentId: 1,
        enrollmentCount: 43,
        message: 'ok',
      ),
    );
    await tester.pumpAndSettle();

    expect(gui.joins.single.$2, solo.id);
    expect(
      find.textContaining('Solo impianto', findRichText: true),
      findsOneWidget,
    );
  });

  testWidgets('RF_GU_1 an expired session on the list clears the session and '
      'opens the login page with its message', (WidgetTester tester) async {
    const String expired = "Sessione scaduta, effettuare di nuovo l'accesso";
    final FakeUserGui user = FakeUserGui();
    final FakeCampaignsGui gui = FakeCampaignsGui()
      ..listError = const ApiException(ApiClient.unauthorizedCode, expired);
    await tester.pumpWidget(
      MaterialApp(
        routes: <String, WidgetBuilder>{
          Routes.login: (_) => const Scaffold(body: Text('login page')),
        },
        home: Scaffold(
          body: CampaignsView(citizenGui: gui, userGui: user),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(user.logouts, 1);
    expect(find.text('login page'), findsOneWidget);
    expect(find.text(expired), findsOneWidget);
    expect(find.byType(CampaignsView), findsNothing);
  });

  testWidgets('RF_GCI_4 coming back to the "Campagne" tab reads the list '
      'again', (WidgetTester tester) async {
    final FakeCampaignsGui gui = FakeCampaignsGui();
    await pumpCampaigns(tester, gui);
    expect(gui.listCalls, 1);

    Finder tab(HomeTab item) => find.descendant(
      of: find.byKey(HomeShell.tabBarKey),
      matching: find.text(item.label),
    );
    await tester.tap(tab(HomeTab.home));
    await tester.pumpAndSettle();
    expect(gui.listCalls, 1);
    await tester.tap(tab(HomeTab.campaigns));
    await tester.pumpAndSettle();
    expect(gui.listCalls, 2);
    // Tapping the tab that is already shown does not read the list again.
    await tester.tap(tab(HomeTab.campaigns));
    await tester.pumpAndSettle();
    expect(gui.listCalls, 2);
  });
}
