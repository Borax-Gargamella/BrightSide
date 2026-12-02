import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/municipality/campaign_creation_form_view.dart';
import 'package:brightside_webapp/municipality/municipality_dashboard_view.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_municipality_gui.dart';

/// Pumps the web app of the Comune di Cicciano on its dashboard, in a window
/// of [size].
Future<FakeMunicipalityGui> pumpDashboard(
  WidgetTester tester, {
  List<CampaignSummary>? campaigns,
  Size size = const Size(1440, 900),
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final FakeMunicipalityGui gui = FakeMunicipalityGui(campaigns: campaigns);
  await tester.pumpWidget(
    WebApp(
      session: Session(token: 't', role: 'MUNICIPALITY'),
      municipalityGui: gui,
    ),
  );
  await tester.pumpAndSettle();
  return gui;
}

/// Opens the form from the dashboard (SD_GCO_1, step 1).
Future<void> openForm(WidgetTester tester) async {
  await tester.tap(find.byKey(MunicipalityDashboardView.newCampaignKey));
  await tester.pumpAndSettle();
}

/// Picks [day] of the month the date picker opens on.
Future<void> pickDay(WidgetTester tester, Key field, int day) async {
  await tester.tap(find.byKey(field));
  await tester.pumpAndSettle();
  await tester.tap(find.text('$day'));
  await tester.tap(find.text('OK'));
  await tester.pumpAndSettle();
}

/// Fills in the form with valid data; the pickers open on today's month.
Future<void> fillValidForm(WidgetTester tester) async {
  final DateTime today = DateTime.now();
  final int day = today.day;
  await tester.enterText(
    find.byKey(CampaignCreationFormView.nameKey),
    'Cicciano Solare',
  );
  await pickDay(tester, CampaignCreationFormView.openingDateKey, day);
  await pickDay(tester, CampaignCreationFormView.closingDateKey, day);
  await tester.enterText(
    find.byKey(CampaignCreationFormView.minEnrollmentsKey),
    '50',
  );
  await tester.tap(find.byKey(CampaignCreationFormView.packageKey(1)));
  await tester.pumpAndSettle();
}

Future<void> confirm(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(CampaignCreationFormView.confirmKey));
  await tester.tap(find.byKey(CampaignCreationFormView.confirmKey));
  await tester.pumpAndSettle();
}

/// Border colour of the text field with [key].
Color borderOf(WidgetTester tester, Key key) {
  final TextField field = tester.widget(find.byKey(key));
  return field.decoration!.enabledBorder!.borderSide.color;
}

const Color gold = Color(0xFFF4AF25);
const Color red = Color(0xFF941C1C);

void main() {
  testWidgets(
    'RF_GCO_1 the dashboard lists the campaigns of the municipality',
    (tester) async {
      await pumpDashboard(
        tester,
        campaigns: [
          CampaignSummary(
            id: 1,
            name: 'Cicciano Solare',
            openingDate: DateTime(2026, 11, 1),
            closingDate: DateTime(2027, 1, 31),
            minEnrollments: 50,
            status: 'OPEN',
            packages: const ['Solo impianto', 'Impianto + batteria'],
          ),
        ],
      );

      expect(find.text(MunicipalityDashboardView.title), findsOneWidget);
      expect(find.text('MENU COMUNE'), findsOneWidget);
      for (final String text in [
        'Cicciano Solare',
        'Aperta',
        '01/11/2026',
        '31/01/2027',
        '50',
        'Solo impianto, Impianto + batteria',
      ]) {
        expect(find.text(text), findsOneWidget, reason: text);
      }
    },
  );

  testWidgets('RF_GCO_1 the table takes the whole width of the page', (
    tester,
  ) async {
    await pumpDashboard(
      tester,
      campaigns: [
        CampaignSummary(
          id: 1,
          name: 'Cicciano Solare',
          openingDate: DateTime(2026, 11, 1),
          closingDate: DateTime(2027, 1, 31),
          minEnrollments: 50,
          status: 'OPEN',
          packages: const ['Solo impianto'],
        ),
      ],
      size: const Size(1920, 1080),
    );

    final Rect table = tester.getRect(find.byType(Table));
    final Rect button = tester.getRect(
      find.byKey(MunicipalityDashboardView.newCampaignKey),
    );
    // In a 1920 px window: wider than the 952 px of the web UI spec (the
    // space of a 1440 px window), up to the right edge of the header, where
    // "Nuova Campagna" ends.
    expect(table.width, greaterThan(952));
    expect(table.right, moreOrLessEquals(button.right, epsilon: 2));
  });

  testWidgets('RF_GCO_1 the "+" of "Nuova Campagna" is an icon centred on '
      'the text', (tester) async {
    await pumpDashboard(tester);

    final Finder button = find.byKey(MunicipalityDashboardView.newCampaignKey);
    final Finder icon = find.descendant(
      of: button,
      matching: find.byIcon(Icons.add),
    );
    final Finder label = find.descendant(
      of: button,
      matching: find.text(MunicipalityDashboardView.newCampaignLabel),
    );
    expect(icon, findsOneWidget);
    expect(find.textContaining('+'), findsNothing);
    expect(
      tester.getCenter(icon).dy,
      moreOrLessEquals(tester.getCenter(label).dy, epsilon: 0.5),
    );
    expect(
      tester.getCenter(icon).dy,
      moreOrLessEquals(tester.getCenter(button).dy, epsilon: 0.5),
    );
  });

  testWidgets('RF_GCO_1 a database error on the dashboard can be retried', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1440, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final FakeMunicipalityGui gui = FakeMunicipalityGui()
      ..listError = const ApiException(
        'INTERNAL_ERROR',
        'Errore di sistema, riprovare più tardi',
      );
    await tester.pumpWidget(
      WebApp(
        session: Session(token: 't', role: 'MUNICIPALITY'),
        municipalityGui: gui,
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Errore di sistema, riprovare più tardi'), findsOneWidget);
    gui.listError = null;
    await tester.tap(find.text(ErrorMessage.retryLabel));
    await tester.pumpAndSettle();

    expect(find.text(MunicipalityDashboardView.emptyMessage), findsOneWidget);
    expect(gui.listCalls, 2);
  });

  testWidgets('TC_GCO_1_12 success: the campaign is sent, the dashboard shows '
      '"Campagna creata con successo"', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(tester);
    await openForm(tester);

    expect(find.text(CampaignCreationFormView.title), findsOneWidget);
    // The form keeps "Gestione Campagne" highlighted in the menu.
    final ListTile item = tester.widget(
      find.byKey(ValueKey<String>('menu-${Routes.municipalityDashboard.path}')),
    );
    expect(item.selected, isTrue);

    await fillValidForm(tester);
    await confirm(tester);

    expect(gui.created, hasLength(1));
    final Map<String, Object?> body = gui.created.single.toJson();
    final String today = isoDate(DateTime.now());
    expect(body, {
      'name': 'Cicciano Solare',
      'openingDate': today,
      'closingDate': today,
      'minEnrollments': 50,
      'packageIds': [1],
    });
    expect(find.byType(MunicipalityDashboardView), findsOneWidget);
    expect(find.text('Campagna creata con successo'), findsOneWidget);
    expect(gui.listCalls, 2);
  });

  testWidgets('TC_GCO_1_5 date error: both dates in red and the warning', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = await pumpDashboard(tester);
    gui.createError = const ApiException(
      'INCONSISTENT_DATES',
      'Date di validità non coerenti. La Data di Chiusura non può precedere '
          'la Data di Apertura.',
      ['openingDate', 'closingDate'],
    );
    await openForm(tester);
    await fillValidForm(tester);

    await confirm(tester);

    expect(find.byKey(CampaignCreationFormView.warningKey), findsOneWidget);
    expect(find.text(CampaignCreationFormView.warningTitle), findsOneWidget);
    expect(find.text(gui.createError!.message), findsOneWidget);
    expect(borderOf(tester, CampaignCreationFormView.openingDateKey), red);
    expect(borderOf(tester, CampaignCreationFormView.closingDateKey), red);
    expect(borderOf(tester, CampaignCreationFormView.nameKey), gold);
    expect(find.byType(CampaignCreationFormView), findsOneWidget);
  });

  testWidgets('TC_GCO_1_1 missing fields: the fields of the API in red and '
      'one message', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(tester);
    gui.createError = const ApiException(
      'INVALID_DATA',
      'Compilare tutti i campi obbligatori, inserire una soglia > 0 e '
          'selezionare almeno un pacchetto.',
      ['name', 'minEnrollments', 'packageIds'],
    );
    await openForm(tester);

    await confirm(tester);

    final Map<String, Object?> body = gui.created.single.toJson();
    expect(body['name'], '');
    expect(body['openingDate'], isNull);
    expect(body['minEnrollments'], isNull);
    expect(body['packageIds'], isEmpty);
    expect(find.text(gui.createError!.message), findsOneWidget);
    expect(borderOf(tester, CampaignCreationFormView.nameKey), red);
    expect(borderOf(tester, CampaignCreationFormView.minEnrollmentsKey), red);
    expect(borderOf(tester, CampaignCreationFormView.openingDateKey), gold);
    final Checkbox box = tester.widget(
      find.byKey(CampaignCreationFormView.packageKey(1)),
    );
    expect(box.side!.color, red);
  });

  testWidgets('TC_GCO_1_6 a threshold that is not a number is sent as text, '
      'for the backend to refuse', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(tester);
    gui.createError = const ApiException(
      'INVALID_DATA',
      'Inserire la soglia minima di adesioni come numero intero',
      ['minEnrollments'],
    );
    await openForm(tester);
    await tester.enterText(
      find.byKey(CampaignCreationFormView.minEnrollmentsKey),
      'cinquanta',
    );

    await confirm(tester);

    expect(gui.created.single.toJson()['minEnrollments'], 'cinquanta');
    expect(find.text(gui.createError!.message), findsOneWidget);
  });

  testWidgets('TC_GCO_1_6 a hexadecimal or signed threshold is sent as text', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = await pumpDashboard(tester);
    gui.createError = const ApiException(
      'INVALID_DATA',
      'Inserire la soglia minima di adesioni come numero intero',
      ['minEnrollments'],
    );
    await openForm(tester);
    for (final String threshold in ['0x10', '+5']) {
      await tester.enterText(
        find.byKey(CampaignCreationFormView.minEnrollmentsKey),
        threshold,
      );

      await confirm(tester);

      expect(gui.created.last.toJson()['minEnrollments'], threshold);
    }
  });

  testWidgets('RNF_PA_2 the form keeps its data when the window narrows '
      'below 720 px', (tester) async {
    await pumpDashboard(tester, size: const Size(1000, 900));
    await openForm(tester);
    await tester.enterText(
      find.byKey(CampaignCreationFormView.nameKey),
      'Cicciano Solare',
    );
    await tester.enterText(
      find.byKey(CampaignCreationFormView.minEnrollmentsKey),
      '50',
    );

    tester.view.physicalSize = const Size(600, 900);
    await tester.pumpAndSettle();

    expect(find.text('Cicciano Solare'), findsOneWidget);
    expect(find.text('50'), findsOneWidget);

    tester.view.physicalSize = const Size(1000, 900);
    await tester.pumpAndSettle();

    expect(find.text('Cicciano Solare'), findsOneWidget);
    expect(find.text('50'), findsOneWidget);
  });

  testWidgets('TC_GCO_1_10 database error: the message at the top of the '
      'page, the data kept', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(tester);
    gui.createError = const ApiException(
      'DATA_PERSISTENCE_ERROR',
      'Impossibile salvare la campagna a causa di un errore di sistema. '
          'Riprovare più tardi',
    );
    await openForm(tester);
    await fillValidForm(tester);

    await confirm(tester);

    expect(find.byKey(CampaignCreationFormView.systemErrorKey), findsOneWidget);
    expect(find.text(gui.createError!.message), findsOneWidget);
    expect(find.byKey(CampaignCreationFormView.warningKey), findsNothing);
    expect(find.text('Cicciano Solare'), findsOneWidget);
    expect(find.byType(CampaignCreationFormView), findsOneWidget);
  });

  testWidgets('TC_GCO_1_14 "Annulla" returns to the dashboard without '
      'calling createCampaign', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(tester);
    await openForm(tester);
    await fillValidForm(tester);

    await tester.ensureVisible(find.byKey(CampaignCreationFormView.cancelKey));
    await tester.tap(find.byKey(CampaignCreationFormView.cancelKey));
    await tester.pumpAndSettle();

    expect(gui.created, isEmpty);
    expect(find.byType(CampaignCreationFormView), findsNothing);
    expect(find.byType(MunicipalityDashboardView), findsOneWidget);
    expect(find.text('Campagna creata con successo'), findsNothing);
  });

  testWidgets('RF_GCO_1 the date picker is in Italian', (tester) async {
    await pumpDashboard(tester);
    await openForm(tester);

    await tester.tap(find.byKey(CampaignCreationFormView.openingDateKey));
    await tester.pumpAndSettle();

    expect(find.text('Annulla'), findsWidgets);
    expect(find.text('OK'), findsOneWidget);
  });

  testWidgets('RF_GCO_1 the closing date can be picked after midnight', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1440, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    DateTime today = DateTime(2026, 11, 26);
    await tester.pumpWidget(
      MaterialApp(
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        supportedLocales: const [Locale('it', 'IT')],
        locale: const Locale('it', 'IT'),
        home: Scaffold(
          body: CampaignCreationFormView(
            gui: FakeMunicipalityGui(),
            onCreated: (_) {},
            onCancel: () {},
            onSessionExpired: (_) {},
            today: () => today,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await pickDay(tester, CampaignCreationFormView.openingDateKey, 26);

    // The form stays open past midnight: the opening date is now yesterday.
    today = DateTime(2026, 11, 27);
    await pickDay(tester, CampaignCreationFormView.closingDateKey, 28);

    expect(tester.takeException(), isNull);
    expect(find.text('28/11/2026'), findsOneWidget);
  });

  group('RF_GU_1 a 401 opens the login page', () {
    const ApiException expired = ApiException(
      'UNAUTHORIZED',
      'Autenticazione richiesta',
    );

    Future<_LogoutCounter> pumpExpired(
      WidgetTester tester,
      FakeMunicipalityGui gui,
    ) async {
      tester.view.physicalSize = const Size(1440, 900);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final Session session = Session(token: 't', role: 'MUNICIPALITY');
      final _LogoutCounter userGui = _LogoutCounter(session);
      await tester.pumpWidget(
        WebApp(session: session, userGui: userGui, municipalityGui: gui),
      );
      await tester.pumpAndSettle();
      return userGui;
    }

    void expectLogin(WidgetTester tester, _LogoutCounter userGui) {
      expect(userGui.logouts, 1);
      expect(find.byType(LoginView), findsOneWidget);
      expect(find.text('Autenticazione richiesta'), findsOneWidget);
      expect(find.text(ErrorMessage.retryLabel), findsNothing);
    }

    testWidgets('from the list of the campaigns', (tester) async {
      final _LogoutCounter userGui = await pumpExpired(
        tester,
        FakeMunicipalityGui()..listError = expired,
      );

      expectLogin(tester, userGui);
    });

    testWidgets('from the packages of the form', (tester) async {
      final FakeMunicipalityGui gui = FakeMunicipalityGui();
      final _LogoutCounter userGui = await pumpExpired(tester, gui);
      gui.packagesError = expired;

      await openForm(tester);

      expectLogin(tester, userGui);
    });

    testWidgets('from "Conferma"', (tester) async {
      final FakeMunicipalityGui gui = FakeMunicipalityGui();
      final _LogoutCounter userGui = await pumpExpired(tester, gui);
      gui.createError = expired;
      await openForm(tester);
      await fillValidForm(tester);

      await confirm(tester);

      expect(gui.created, hasLength(1));
      expectLogin(tester, userGui);
      expect(find.byKey(CampaignCreationFormView.systemErrorKey), findsNothing);
    });

    /// Pumps [view] alone: its `onSessionExpired` does not navigate, so the
    /// page stays as it is while the logout is still in progress.
    Future<void> pumpBeforeLogin(WidgetTester tester, Widget view) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: buildBrightSideTheme(),
          home: Scaffold(body: view),
        ),
      );
      await tester.pumpAndSettle();
    }

    testWidgets('no "Riprova" on the list before the login page opens', (
      tester,
    ) async {
      final List<String> expiredMessages = <String>[];
      await pumpBeforeLogin(
        tester,
        MunicipalityDashboardView(
          gui: FakeMunicipalityGui()..listError = expired,
          onNewCampaign: () {},
          onSessionExpired: expiredMessages.add,
        ),
      );

      expect(expiredMessages, <String>['Autenticazione richiesta']);
      expect(find.text('Autenticazione richiesta'), findsOneWidget);
      expect(find.text(ErrorMessage.retryLabel), findsNothing);
    });

    testWidgets('no "Riprova" on the packages before the login page opens', (
      tester,
    ) async {
      final List<String> expiredMessages = <String>[];
      await pumpBeforeLogin(
        tester,
        CampaignCreationFormView(
          gui: FakeMunicipalityGui()..packagesError = expired,
          onCreated: (_) {},
          onCancel: () {},
          onSessionExpired: expiredMessages.add,
        ),
      );

      expect(expiredMessages, <String>['Autenticazione richiesta']);
      expect(find.text('Autenticazione richiesta'), findsOneWidget);
      expect(find.text(ErrorMessage.retryLabel), findsNothing);
    });
  });

  group('RNF_PA_2 on a phone (360 x 740)', () {
    const Size phone = Size(360, 740);
    final CampaignSummary campaign = CampaignSummary(
      id: 1,
      name: 'Cicciano Solare',
      openingDate: DateTime(2026, 11, 1),
      closingDate: DateTime(2027, 1, 31),
      minEnrollments: 50,
      status: 'OPEN',
      packages: const ['Solo impianto', 'Impianto + batteria'],
    );

    testWidgets('the dashboard shows each campaign as a card', (tester) async {
      await pumpDashboard(tester, campaigns: [campaign], size: phone);

      expect(tester.takeException(), isNull);
      expect(find.byType(Table), findsNothing);
      for (final String text in [
        'Cicciano Solare',
        'Aperta',
        '01/11/2026',
        '31/01/2027',
        '50',
        'Solo impianto, Impianto + batteria',
      ]) {
        expect(find.text(text), findsOneWidget, reason: text);
      }
      expect(
        tester.getRect(find.byKey(const ValueKey<int>(1))).right,
        lessThanOrEqualTo(phone.width),
      );
    });

    testWidgets('the form is filled in and sent without overflows', (
      tester,
    ) async {
      final FakeMunicipalityGui gui = await pumpDashboard(tester, size: phone);
      await openForm(tester);
      expect(tester.takeException(), isNull);
      // The two dates are one under the other.
      expect(
        tester
            .getTopLeft(find.byKey(CampaignCreationFormView.closingDateKey))
            .dy,
        greaterThan(
          tester
              .getBottomLeft(
                find.byKey(CampaignCreationFormView.openingDateKey),
              )
              .dy,
        ),
      );

      await fillValidForm(tester);
      await confirm(tester);

      expect(tester.takeException(), isNull);
      expect(gui.created, hasLength(1));
      expect(find.text('Campagna creata con successo'), findsOneWidget);
    });

    testWidgets('the date errors fit the page', (tester) async {
      final FakeMunicipalityGui gui = await pumpDashboard(tester, size: phone);
      gui.createError = const ApiException(
        'INCONSISTENT_DATES',
        'Date di validità non coerenti. La Data di Chiusura non può '
            'precedere la Data di Apertura.',
        ['openingDate', 'closingDate'],
      );
      await openForm(tester);
      await fillValidForm(tester);

      await confirm(tester);

      expect(tester.takeException(), isNull);
      expect(find.byKey(CampaignCreationFormView.warningKey), findsOneWidget);
    });
  });

  test('RF_GCO_1 MunicipalityGUI sends ISO dates and reads the statuses', () {
    final CampaignData data = CampaignData(
      name: 'Cicciano Solare 2027',
      openingDate: DateTime(2027, 1, 10),
      closingDate: DateTime(2027, 2, 28),
      minEnrollments: 40,
      packageIds: const [1],
    );

    expect(data.toJson()['openingDate'], '2027-01-10');
    expect(data.toJson()['closingDate'], '2027-02-28');
    expect(CampaignStatuses.labelOf('SCHEDULED'), 'Programmata');
    expect(CampaignStatuses.labelOf('CLOSED'), 'Chiusa');
    expect(italianDate(DateTime(2027, 1, 10)), '10/01/2027');
  });
}

/// [UserGUI] without a backend: [logout] counts the calls and clears the
/// session.
class _LogoutCounter extends UserGUI {
  _LogoutCounter(Session session)
    : super(ApiClient(baseUrl: 'http://localhost'), session);

  int logouts = 0;

  @override
  Future<void> logout() async {
    logouts++;
    session
      ..token = null
      ..role = null;
  }
}
