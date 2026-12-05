/// Issue #46: "Gestione Lotti" of the municipality (RF_GCO_6), with a
/// hand-written [FakeMunicipalityGui].
library;

import 'dart:async';
import 'dart:io';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/municipality/lot_management_view.dart';
import 'package:brightside_webapp/municipality/municipality_dashboard_view.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_municipality_gui.dart';

/// "Cicciano Solare", as the dashboard lists it.
final CampaignSummary campaign = CampaignSummary(
  id: 3,
  name: 'Cicciano Solare',
  openingDate: DateTime(2026, 11, 1),
  closingDate: DateTime(2027, 1, 31),
  minEnrollments: 5,
  status: 'OPEN',
  packages: const <String>['Solo impianto', 'Impianto + batteria'],
);

/// Today in the tests: the deadline must be from 05/12/2026.
DateTime today() => DateTime(2026, 12, 4);

ManagedLot lot({
  required int id,
  required String name,
  required List<int> members,
  String status = 'OPEN',
  bool hasOffers = false,
  double latitude = 40.960,
}) => ManagedLot(
  id: id,
  name: name,
  memberCount: members.length,
  totalPowerKwp: 7.5,
  latitude: latitude,
  longitude: 14.540,
  status: status,
  offersClosingDate: DateTime(2027, 2, 15),
  packages: const <PackageOption>[
    PackageOption(1, 'Solo impianto'),
    PackageOption(2, 'Impianto + batteria'),
  ],
  hasOffers: hasOffers,
  enrollmentIds: members,
);

LotEnrollment enrollment(
  int id, {
  int? lotId,
  int packageId = 1,
  String address = 'Via Roma 1, Cicciano',
  double? systemSize = 3,
  double? latitude = 40.958,
  double? longitude = 14.538,
}) => LotEnrollment(
  id: id,
  enrollmentDate: DateTime(2026, 11, 12),
  packageId: packageId,
  package: packageId == 1 ? 'Solo impianto' : 'Impianto + batteria',
  address: address,
  lotId: lotId,
  latitude: latitude,
  longitude: longitude,
  systemSize: systemSize,
);

/// Three lots (editable, with an offer, closed), their members and four
/// free enrollments, one without a position.
CampaignLotsData lotsData({
  String status = 'OPEN',
  bool lot1HasOffers = false,
}) => CampaignLotsData(
  campaign: LotCampaign(
    id: 3,
    name: 'Cicciano Solare',
    status: status,
    closingDate: DateTime(2027, 1, 31),
  ),
  lots: <ManagedLot>[
    lot(
      id: 1,
      name: 'Lotto Nord',
      members: const <int>[11, 12],
      hasOffers: lot1HasOffers,
      latitude: 40.962,
    ),
    lot(
      id: 2,
      name: 'Lotto Sud',
      members: const <int>[13],
      hasOffers: true,
      latitude: 40.956,
    ),
    lot(
      id: 3,
      name: 'Lotto Est',
      members: const <int>[14],
      status: 'CLOSED',
      latitude: 40.959,
    ),
  ],
  enrollments: <LotEnrollment>[
    enrollment(11, lotId: 1, address: 'Via Nord 1', latitude: 40.963),
    enrollment(
      12,
      lotId: 1,
      packageId: 2,
      address: 'Via Nord 2',
      systemSize: 4.5,
      latitude: 40.964,
      longitude: 14.542,
    ),
    enrollment(13, lotId: 2, address: 'Via Sud 1', latitude: 40.955),
    enrollment(14, lotId: 3, address: 'Via Est 1', longitude: 14.546),
    enrollment(21, address: 'Via Roma 1', longitude: 14.534),
    enrollment(
      22,
      address: 'Via Garibaldi 2',
      systemSize: 4.5,
      latitude: 40.961,
      longitude: 14.532,
    ),
    enrollment(
      23,
      packageId: 2,
      address: 'Corso Italia 3',
      systemSize: 6,
      latitude: 40.957,
      longitude: 14.530,
    ),
    enrollment(
      24,
      address: '',
      systemSize: null,
      latitude: null,
      longitude: null,
    ),
  ],
);

/// Pumps the page of [campaign] on [gui] in a window of [size].
Future<void> pumpLots(
  WidgetTester tester,
  FakeMunicipalityGui gui, {
  CampaignSummary? forCampaign,
  bool noCampaign = false,
  Size size = const Size(1440, 2600),
  ValueChanged<String>? onSessionExpired,
  VoidCallback? onBack,
  bool settle = true,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      theme: buildBrightSideTheme(),
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      supportedLocales: const <Locale>[Locale('it', 'IT')],
      locale: const Locale('it', 'IT'),
      home: Scaffold(
        body: LotManagementView(
          gui: gui,
          campaign: noCampaign ? null : forCampaign ?? campaign,
          onBack: onBack ?? () {},
          onSessionExpired: onSessionExpired ?? (_) {},
          today: today,
        ),
      ),
    ),
  );
  if (settle) {
    await tester.pumpAndSettle();
  }
}

FakeMunicipalityGui fakeGui() => FakeMunicipalityGui()..lotsData = lotsData();

Future<void> tapKey(WidgetTester tester, Key key) async {
  await tester.ensureVisible(find.byKey(key));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(key));
  await tester.pumpAndSettle();
}

bool isChecked(WidgetTester tester, int id) => tester
    .widget<Checkbox>(find.byKey(LotManagementView.enrollmentKey(id)))
    .value!;

/// Opens the date picker of the deadline and picks [day] of the month it
/// shows.
Future<void> pickDay(WidgetTester tester, int day) async {
  await tapKey(tester, LotManagementView.deadlineKey);
  await tester.tap(find.text('$day').last);
  await tester.tap(find.text('OK'));
  await tester.pumpAndSettle();
}

MapWidget theMap(WidgetTester tester) => tester.widget<MapWidget>(
  find.descendant(
    of: find.byKey(LotManagementView.mapAreaKey),
    matching: find.byType(MapWidget),
  ),
);

/// The point of the map whose label starts with [prefix].
MapPoint pointOf(WidgetTester tester, String prefix) =>
    theMap(tester).points
        .singleWhere((MapPoint p) => p.label.startsWith(prefix));

String fieldText(WidgetTester tester, Key key) =>
    tester.widget<TextField>(find.byKey(key)).controller!.text;

Finder inside(Key key, Finder finder) =>
    find.descendant(of: find.byKey(key), matching: finder);

Finder inSnackBar(String text) =>
    find.descendant(of: find.byType(SnackBar), matching: find.text(text));

Future<void> chooseFilter(WidgetTester tester, Key key, String item) async {
  await tapKey(tester, key);
  await tester.tap(find.text(item).last);
  await tester.pumpAndSettle();
}

void main() {
  late Directory cache;

  // flutter_map keeps the tiles in the cache folder that path_provider
  // gives; tests have no platform folder, so the channel answers with a
  // temporary one. Every tile request of a test gets HTTP 400.
  setUpAll(() {
    cache = Directory.systemTemp.createTempSync('brightside_lot_mgmt_test');
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
          const MethodChannel('plugins.flutter.io/path_provider'),
          (MethodCall call) async => cache.path,
        );
  });

  tearDownAll(() {
    try {
      cache.deleteSync(recursive: true);
    } on FileSystemException {
      // Still held by Windows: it is a temporary folder.
    }
  });

  setUp(() {
    imageCache.clear();
    imageCache.clearLiveImages();
  });

  testWidgets('RF_GCO_6 without a campaign asks to choose one and sends no '
      'request', (tester) async {
    final FakeMunicipalityGui gui = fakeGui();
    await pumpLots(tester, gui, noCampaign: true);

    expect(find.text(LotManagementView.noCampaignMessage), findsOneWidget);
    expect(gui.lotsCalls, isEmpty);
  });

  testWidgets('RF_GCO_6 shows the loading, then the lots, the free '
      'enrollments and the map', (tester) async {
    final FakeMunicipalityGui gui = fakeGui()..lotsGate = Completer<void>();
    await pumpLots(tester, gui, settle: false);
    await tester.pump();

    expect(find.byType(LoadingIndicator), findsOneWidget);
    gui.lotsGate!.complete();
    await tester.pumpAndSettle();

    expect(gui.lotsCalls, <int>[3]);
    expect(find.byType(LoadingIndicator), findsNothing);
    expect(find.text(LotManagementView.title), findsOneWidget);
    expect(
      find.text('Cicciano Solare · Aperta · Chiusura adesioni 31/01/2027'),
      findsOneWidget,
    );
    expect(find.text(LotManagementView.newLotTitle), findsOneWidget);
    expect(find.text(LotManagementView.freeTitle(4)), findsOneWidget);
    expect(find.text(LotManagementView.lotsTitle(3)), findsOneWidget);
    expect(
      find.text('Via Garibaldi 2 · Solo impianto · 4,5 kWp'),
      findsOneWidget,
    );
    expect(
      find.text(
        '${LotManagementView.noAddress} · Solo impianto · 0 kWp · '
        '${LotManagementView.noLocation}',
      ),
      findsOneWidget,
    );
    final Finder card1 = find.byKey(LotManagementView.lotCardKey(1));
    for (final String text in <String>[
      '#1 Lotto Nord',
      'Offerte aperte',
      '2',
      '7,5 kWp',
      'Solo impianto, Impianto + batteria',
      '15/02/2027',
      'No',
    ]) {
      expect(
        find.descendant(of: card1, matching: find.text(text)),
        findsOneWidget,
        reason: text,
      );
    }
    // 7 enrollments with a position and 3 lot centres.
    expect(theMap(tester).points, hasLength(10));
    expect(
      find.text(LotManagementView.withoutLocationMessage(1)),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCO_6 a load error can be retried', (tester) async {
    final FakeMunicipalityGui gui = fakeGui()
      ..lotsError = const ApiException(
        'DATABASE_CONNECTION_ERROR',
        'Impossibile connettersi al database, riprovare più tardi',
      );
    await pumpLots(tester, gui);

    expect(
      find.text('Impossibile connettersi al database, riprovare più tardi'),
      findsOneWidget,
    );
    gui.lotsError = null;
    await tester.tap(find.text(ErrorMessage.retryLabel));
    await tester.pumpAndSettle();

    expect(gui.lotsCalls, <int>[3, 3]);
    expect(find.text(LotManagementView.lotsTitle(3)), findsOneWidget);
  });

  testWidgets('RF_GCO_6 a 401 opens the login once, without Riprova', (
    tester,
  ) async {
    final List<String> expired = <String>[];
    final FakeMunicipalityGui gui = fakeGui()
      ..lotsError = const ApiException('UNAUTHORIZED', 'Sessione scaduta');
    await pumpLots(tester, gui, onSessionExpired: expired.add);

    expect(expired, <String>['Sessione scaduta']);
    expect(find.text(ErrorMessage.retryLabel), findsNothing);
  });

  testWidgets('RF_GCO_6 the summary shows the chosen enrollments, power and '
      'packages', (tester) async {
    await pumpLots(tester, fakeGui());

    expect(
      tester.widget<Text>(find.byKey(LotManagementView.summaryKey)).data,
      'Selezionate: 0 · Potenza totale: 0 kWp · Pacchetti: nessuno',
    );
    for (final int id in <int>[23, 21, 22]) {
      await tapKey(tester, LotManagementView.enrollmentKey(id));
    }

    expect(
      tester.widget<Text>(find.byKey(LotManagementView.summaryKey)).data,
      'Selezionate: 3 · Potenza totale: 13,5 kWp · Pacchetti: '
      'Solo impianto (2), Impianto + batteria (1)',
    );
  });

  testWidgets('RF_GCO_6 tapping a marker checks the enrollment; a member of '
      'another lot is explained', (tester) async {
    await pumpLots(tester, fakeGui());

    final Finder marker = find.byWidgetPredicate(
      (Widget w) =>
          w is RawTooltip &&
          (w.semanticsTooltip ?? '').startsWith('Libera · Via Garibaldi 2'),
    );
    await tester.ensureVisible(marker);
    await tester.tap(marker, warnIfMissed: false);
    await tester.pumpAndSettle();

    expect(isChecked(tester, 22), isTrue);
    expect(pointOf(tester, 'Libera · Via Garibaldi 2').color, brightSideAmber);

    // A member of a lot: it must leave its lot first.
    final List<MapPoint> points = theMap(tester).points;
    final int member = points.indexWhere(
      (MapPoint p) => p.label.startsWith('#2 Lotto Sud · Via Sud 1'),
    );
    theMap(tester).onPointTap!(member);
    await tester.pumpAndSettle();
    expect(
      inSnackBar(LotManagementView.inOtherLotMessage('Lotto Sud')),
      findsOneWidget,
    );

    // The centre of a lot is not an enrollment: nothing changes.
    final int centre = points.indexWhere(
      (MapPoint p) => p.label.startsWith(LotManagementView.centreLegend),
    );
    theMap(tester).onPointTap!(centre);
    await tester.pumpAndSettle();
    expect(isChecked(tester, 22), isTrue);

    // A second tap unchecks it.
    final int free = theMap(tester).points
        .indexWhere((MapPoint p) => p.label.contains('Via Garibaldi 2'));
    theMap(tester).onPointTap!(free);
    await tester.pumpAndSettle();
    expect(isChecked(tester, 22), isFalse);
  });

  testWidgets('RF_GCO_6 creates a lot from the chosen enrollments', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = fakeGui();
    await pumpLots(tester, gui);

    await tester.enterText(
      find.byKey(LotManagementView.nameKey),
      'Lotto Ovest',
    );
    await pickDay(tester, 20);
    await tapKey(tester, LotManagementView.enrollmentKey(23));
    await tapKey(tester, LotManagementView.enrollmentKey(21));
    await tapKey(tester, LotManagementView.submitKey);

    final (int campaignId, LotData data) = gui.createdLots.single;
    expect(campaignId, 3);
    expect(data.toJson(), <String, Object?>{
      'name': 'Lotto Ovest',
      'enrollmentIds': <int>[21, 23],
      'offersClosingDate': '2026-12-20',
    });
    expect(inSnackBar('Lotto creato con successo'), findsOneWidget);
    // The form is empty again and the lots are read again.
    expect(fieldText(tester, LotManagementView.nameKey), isEmpty);
    expect(fieldText(tester, LotManagementView.deadlineKey), isEmpty);
    expect(isChecked(tester, 21), isFalse);
    expect(gui.lotsCalls, <int>[3, 3]);
  });

  testWidgets('RF_GCO_6 the date picker starts tomorrow', (tester) async {
    await pumpLots(tester, fakeGui());

    await tapKey(tester, LotManagementView.deadlineKey);
    final DatePickerDialog picker = tester.widget(
      find.byType(DatePickerDialog),
    );
    expect(picker.firstDate, DateTime(2026, 12, 5));
    expect(picker.initialDate, DateTime(2026, 12, 5));
    expect(picker.lastDate, DateTime(2036, 12, 4));
    expect(picker.initialEntryMode, DatePickerEntryMode.calendarOnly);
    // Today cannot be chosen: OK keeps tomorrow.
    await tester.tap(find.text('4').last);
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();

    expect(fieldText(tester, LotManagementView.deadlineKey), '05/12/2026');
  });

  testWidgets('RF_GCO_6 field errors are shown under their fields and the '
      'values are kept', (tester) async {
    final FakeMunicipalityGui gui = fakeGui()
      ..createLotError = const ApiException(
        'INVALID_DATA',
        'Inserire una data valida per la scadenza delle offerte',
        <String>['offersClosingDate'],
      );
    await pumpLots(tester, gui);

    await tester.enterText(
      find.byKey(LotManagementView.nameKey),
      'Lotto Ovest',
    );
    await tapKey(tester, LotManagementView.enrollmentKey(21));
    await tapKey(tester, LotManagementView.submitKey);

    // Sent with the empty date, so that the backend reports it.
    expect(gui.createdLots.single.$2.offersClosingDate, isNull);
    expect(
      inside(
        LotManagementView.deadlineKey,
        find.text('Inserire una data valida per la scadenza delle offerte'),
      ),
      findsOneWidget,
    );
    expect(find.byKey(LotManagementView.warningKey), findsNothing);
    expect(fieldText(tester, LotManagementView.nameKey), 'Lotto Ovest');
    expect(isChecked(tester, 21), isTrue);

    const String all =
        'Compilare tutti i campi obbligatori: nome del lotto, almeno '
        "un'adesione e una scadenza delle offerte futura.";
    gui.createLotError = const ApiException('INVALID_DATA', all, <String>[
      'name',
      'enrollmentIds',
      'offersClosingDate',
    ]);
    await tapKey(tester, LotManagementView.submitKey);

    expect(inside(LotManagementView.nameKey, find.text(all)), findsOneWidget);
    expect(
      inside(LotManagementView.deadlineKey, find.text(all)),
      findsOneWidget,
    );
    expect(
      inside(LotManagementView.enrollmentsErrorKey, find.text(all)),
      findsOneWidget,
    );
    expect(gui.lotsCalls, <int>[3]);
  });

  testWidgets('RF_GCO_6 a conflict is shown verbatim and the lots are read '
      'again', (tester) async {
    const String cancelled = 'Campagna annullata: non è possibile creare lotti';
    final FakeMunicipalityGui gui = fakeGui()
      ..createLotError = const ApiException('CONFLICT', cancelled);
    await pumpLots(tester, gui);

    await tester.enterText(
      find.byKey(LotManagementView.nameKey),
      'Lotto Ovest',
    );
    await tapKey(tester, LotManagementView.enrollmentKey(21));
    await tapKey(tester, LotManagementView.submitKey);

    expect(
      inside(LotManagementView.warningKey, find.text(cancelled)),
      findsOneWidget,
    );
    expect(
      inside(
        LotManagementView.warningKey,
        find.text(LotManagementView.warningTitle),
      ),
      findsOneWidget,
    );
    expect(inSnackBar(cancelled), findsOneWidget);
    expect(gui.lotsCalls, <int>[3, 3]);

    // An enrollment taken by another lot meanwhile: under the list.
    const String taken = 'Adesione già inserita in un altro lotto';
    gui.createLotError = const ApiException('CONFLICT', taken, <String>[
      'enrollmentIds',
    ]);
    await tapKey(tester, LotManagementView.submitKey);

    expect(
      inside(LotManagementView.enrollmentsErrorKey, find.text(taken)),
      findsOneWidget,
    );
    expect(gui.lotsCalls, <int>[3, 3, 3]);
  });

  testWidgets('RF_GCO_6 a failed save keeps the values', (tester) async {
    const String failed = 'Errore nel salvataggio dei dati, riprovare';
    final FakeMunicipalityGui gui = fakeGui()
      ..createLotError = const ApiException('DATA_PERSISTENCE_ERROR', failed);
    await pumpLots(tester, gui);

    await tester.enterText(
      find.byKey(LotManagementView.nameKey),
      'Lotto Ovest',
    );
    await pickDay(tester, 20);
    await tapKey(tester, LotManagementView.enrollmentKey(22));
    await tapKey(tester, LotManagementView.submitKey);

    expect(
      inside(LotManagementView.warningKey, find.text(failed)),
      findsOneWidget,
    );
    expect(fieldText(tester, LotManagementView.nameKey), 'Lotto Ovest');
    expect(fieldText(tester, LotManagementView.deadlineKey), '20/12/2026');
    expect(isChecked(tester, 22), isTrue);
    expect(gui.lotsCalls, <int>[3]);
  });

  testWidgets('RF_GCO_6 a lot with an offer or closed cannot be changed, and '
      'says why', (tester) async {
    final FakeMunicipalityGui gui = fakeGui();
    await pumpLots(tester, gui);

    for (final (int id, String reason, String status)
        in <(int, String, String)>[
          (2, LotManagementView.offersReason, 'Offerte aperte'),
          (3, LotManagementView.closedReason, 'Offerte chiuse'),
        ]) {
      final Finder card = find.byKey(LotManagementView.lotCardKey(id));
      expect(
        find.descendant(of: card, matching: find.text(reason)),
        findsOneWidget,
      );
      expect(
        find.descendant(of: card, matching: find.text(status)),
        findsOneWidget,
      );
      expect(
        tester
            .widget<OutlinedButton>(find.byKey(LotManagementView.editKey(id)))
            .onPressed,
        isNull,
      );
      expect(
        tester
            .widget<OutlinedButton>(find.byKey(LotManagementView.deleteKey(id)))
            .onPressed,
        isNull,
      );
    }
    expect(
      find.descendant(
        of: find.byKey(LotManagementView.lotCardKey(2)),
        matching: find.text('Sì'),
      ),
      findsOneWidget,
    );
    await tapKey(tester, LotManagementView.editKey(2));
    expect(find.text(LotManagementView.newLotTitle), findsOneWidget);
    expect(gui.updatedLots, isEmpty);
    expect(gui.deletedLots, isEmpty);
  });

  testWidgets('RF_GCO_6 an offer arrived meanwhile: the refusal is shown and '
      'the lot is read again', (tester) async {
    final FakeMunicipalityGui gui = fakeGui()
      ..updateLotError = const ApiException(
        'CONFLICT',
        LotManagementView.offersReason,
      );
    await pumpLots(tester, gui);

    await tapKey(tester, LotManagementView.editKey(1));
    gui.lotsData = lotsData(lot1HasOffers: true);
    await tapKey(tester, LotManagementView.submitKey);

    expect(gui.updatedLots.single.$1, 1);
    expect(inSnackBar(LotManagementView.offersReason), findsOneWidget);
    expect(
      inside(
        LotManagementView.warningKey,
        find.text(LotManagementView.offersReason),
      ),
      findsOneWidget,
    );
    expect(gui.lotsCalls, <int>[3, 3]);
    // The lot can no longer be changed: the form is a new lot again.
    expect(find.text(LotManagementView.newLotTitle), findsOneWidget);
    expect(
      tester
          .widget<OutlinedButton>(find.byKey(LotManagementView.editKey(1)))
          .onPressed,
      isNull,
    );
  });

  testWidgets('RF_GCO_6 changes the members and the deadline of a lot', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = fakeGui();
    await pumpLots(tester, gui);

    await tapKey(tester, LotManagementView.editKey(1));

    expect(
      find.text(LotManagementView.editLotTitle('Lotto Nord')),
      findsOneWidget,
    );
    expect(find.text(LotManagementView.editListTitle(6)), findsOneWidget);
    expect(find.text(LotManagementView.moveHint), findsOneWidget);
    expect(find.text(LotManagementView.saveLabel), findsOneWidget);
    expect(fieldText(tester, LotManagementView.nameKey), 'Lotto Nord');
    expect(
      tester.widget<TextField>(find.byKey(LotManagementView.nameKey)).readOnly,
      isTrue,
    );
    expect(fieldText(tester, LotManagementView.deadlineKey), '15/02/2027');
    expect(isChecked(tester, 11), isTrue);
    expect(isChecked(tester, 12), isTrue);

    await tapKey(tester, LotManagementView.enrollmentKey(12));
    await tapKey(tester, LotManagementView.enrollmentKey(21));
    await pickDay(tester, 20);
    await tapKey(tester, LotManagementView.submitKey);

    final (int lotId, LotData data) = gui.updatedLots.single;
    expect(lotId, 1);
    expect(data.toUpdateJson(), <String, Object?>{
      'enrollmentIds': <int>[11, 21],
      'offersClosingDate': '2027-02-20',
    });
    expect(inSnackBar('Lotto aggiornato con successo'), findsOneWidget);
    expect(find.text(LotManagementView.newLotTitle), findsOneWidget);
    expect(gui.lotsCalls, <int>[3, 3]);

    // "Annulla" leaves a change without saving.
    await tapKey(tester, LotManagementView.editKey(1));
    await tapKey(tester, LotManagementView.cancelKey);
    expect(find.text(LotManagementView.newLotTitle), findsOneWidget);
    expect(gui.updatedLots, hasLength(1));
  });

  testWidgets('RF_GCO_6 a lot is deleted only after the confirmation', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = fakeGui();
    await pumpLots(tester, gui);

    await tapKey(tester, LotManagementView.deleteKey(1));
    expect(
      find.text(LotManagementView.deleteQuestion('Lotto Nord')),
      findsOneWidget,
    );
    expect(find.text(LotManagementView.deleteConsequence(2)), findsOneWidget);
    await tester.tap(
      find.descendant(
        of: find.byType(AlertDialog),
        matching: find.text(LotManagementView.cancelLabel),
      ),
    );
    await tester.pumpAndSettle();
    expect(gui.deletedLots, isEmpty);
    expect(find.byType(AlertDialog), findsNothing);

    await tapKey(tester, LotManagementView.deleteKey(1));
    await tester.tap(
      find.descendant(
        of: find.byType(AlertDialog),
        matching: find.text(LotManagementView.deleteLabel),
      ),
    );
    await tester.pumpAndSettle();

    expect(gui.deletedLots, <int>[1]);
    expect(inSnackBar(LotManagementView.deletedMessage), findsOneWidget);
    expect(gui.lotsCalls, <int>[3, 3]);
  });

  testWidgets('RF_GCO_6 the filters apply to the lists and the map', (
    tester,
  ) async {
    await pumpLots(tester, fakeGui());
    await tapKey(tester, LotManagementView.enrollmentKey(21));

    await chooseFilter(
      tester,
      LotManagementView.packageFilterKey,
      'Impianto + batteria',
    );
    expect(find.text(LotManagementView.freeTitle(1)), findsOneWidget);
    expect(find.byKey(LotManagementView.enrollmentKey(23)), findsOneWidget);
    expect(find.byKey(LotManagementView.enrollmentKey(21)), findsNothing);
    expect(
      theMap(tester).points.map((MapPoint p) => p.label.split(' · ').first),
      <String>[
        '#1 Lotto Nord',
        'Libera',
        'Centro del lotto #1 Lotto Nord',
        'Centro del lotto #2 Lotto Sud',
        'Centro del lotto #3 Lotto Est',
      ],
    );
    // The chosen enrollment hidden by the filter is still counted.
    expect(
      tester.widget<Text>(find.byKey(LotManagementView.summaryKey)).data,
      endsWith('(1 nascoste dai filtri)'),
    );

    await chooseFilter(tester, LotManagementView.packageFilterKey, 'Tutti');
    await chooseFilter(
      tester,
      LotManagementView.lotFilterKey,
      LotManagementView.freeOnly,
    );
    expect(find.text(LotManagementView.lotsTitle(0)), findsOneWidget);
    expect(find.text(LotManagementView.freeTitle(4)), findsOneWidget);
    expect(
      theMap(tester).points.every((MapPoint p) => p.label.startsWith('Libera')),
      isTrue,
    );

    await chooseFilter(tester, LotManagementView.lotFilterKey, '#1 Lotto Nord');
    expect(find.text(LotManagementView.lotsTitle(1)), findsOneWidget);
    expect(find.byKey(LotManagementView.lotCardKey(1)), findsOneWidget);
    expect(find.text(LotManagementView.noFreeMessage), findsOneWidget);
    expect(theMap(tester).points.map((MapPoint p) => p.text), <String>[
      '1',
      '1',
      'C1',
    ]);
  });

  testWidgets('RF_GCO_6 every colour of the map comes with a text, and each '
      'lot has its own colour', (tester) async {
    await pumpLots(tester, fakeGui());
    await tapKey(tester, LotManagementView.enrollmentKey(22));

    final MapPoint member1 = pointOf(tester, '#1 Lotto Nord · Via Nord 1');
    final MapPoint member2 = pointOf(tester, '#2 Lotto Sud · Via Sud 1');
    final MapPoint member3 = pointOf(tester, '#3 Lotto Est · Via Est 1');
    expect(member1.text, '1');
    expect(member2.text, '2');
    expect(member3.text, '3');
    expect(<Color?>{member1.color, member2.color, member3.color}, hasLength(3));
    expect(member1.color, LotManagementView.lotColours[0]);
    final MapPoint centre1 = pointOf(tester, 'Centro del lotto #1 Lotto Nord');
    expect(centre1.text, 'C1');
    expect(centre1.color, member1.color);
    final MapPoint free = pointOf(tester, 'Libera · Via Roma 1');
    expect(free.color, MapWidget.mutedColor);
    final MapPoint selected = pointOf(tester, 'Libera · Via Garibaldi 2');
    expect(selected.color, brightSideAmber);
    expect(selected.text, LotManagementView.selectedMark);
    expect(selected.label, endsWith(LotManagementView.selectedLegend));
    for (final String legend in <String>[
      '#1 Lotto Nord',
      '#2 Lotto Sud',
      '#3 Lotto Est',
      LotManagementView.freeLegend,
      LotManagementView.selectedLegend,
      LotManagementView.centreLegend,
    ]) {
      expect(
        inside(LotManagementView.mapLegendKey, find.text(legend)),
        findsOneWidget,
        reason: legend,
      );
    }
  });

  testWidgets('RF_GCO_6 below 900 px the map goes under the lists', (
    tester,
  ) async {
    await pumpLots(tester, fakeGui(), size: const Size(800, 3200));

    final Rect lastLot = tester.getRect(
      find.byKey(LotManagementView.lotCardKey(3)),
    );
    final Rect map = tester.getRect(find.byKey(LotManagementView.mapAreaKey));
    expect(map.top, greaterThan(lastLot.bottom));
    expect(map.height, 360);
  });

  testWidgets('RF_GCO_6 a cancelled campaign has no form for new lots', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = FakeMunicipalityGui()
      ..lotsData = lotsData(status: 'CANCELLED');
    await pumpLots(tester, gui);

    expect(find.text(LotManagementView.cancelledMessage), findsOneWidget);
    expect(find.byKey(LotManagementView.nameKey), findsNothing);
    expect(find.byKey(LotManagementView.submitKey), findsNothing);
    expect(
      tester
          .widget<Checkbox>(find.byKey(LotManagementView.enrollmentKey(21)))
          .onChanged,
      isNull,
    );
    expect(
      find.text('Cicciano Solare · Annullata · Chiusura adesioni 31/01/2027'),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCO_6 a cancelled campaign map does not select on tap', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = FakeMunicipalityGui()
      ..lotsData = lotsData(status: 'CANCELLED');
    await pumpLots(tester, gui);

    expect(theMap(tester).onPointTap, isNull);
    final Finder marker = find.byWidgetPredicate(
      (Widget w) =>
          w is RawTooltip &&
          (w.semanticsTooltip ?? '').startsWith('Libera · Via Garibaldi 2'),
    );
    await tester.ensureVisible(marker);
    await tester.tap(marker, warnIfMissed: false);
    await tester.pump(const Duration(milliseconds: 200));

    // The tap shows the tooltip and chooses nothing.
    expect(
      find.text('Libera · Via Garibaldi 2 · Solo impianto'),
      findsOneWidget,
    );
    expect(isChecked(tester, 22), isFalse);
    expect(find.byType(SnackBar), findsNothing);
    await tester.pumpAndSettle(const Duration(seconds: 2));
  });

  testWidgets('RF_GCO_6 the lot centres have a neutral outlined dot in the '
      'legend', (tester) async {
    await pumpLots(tester, fakeGui());

    final Finder entry = find.ancestor(
      of: inside(
        LotManagementView.mapLegendKey,
        find.text(LotManagementView.centreLegend),
      ),
      matching: find.byType(Row),
    );
    final Container dot = tester.widget<Container>(
      find.descendant(of: entry.first, matching: find.byType(Container)).first,
    );
    final BoxDecoration decoration = dot.decoration! as BoxDecoration;
    expect(decoration.color, Colors.transparent);
    expect(decoration.color, isNot(MapWidget.mutedColor));
    expect(
      find.descendant(of: entry.first, matching: find.text('C')),
      findsOneWidget,
    );
  });

  testWidgets('RF_GCO_6 deleting a lot shows progress until it completes', (
    tester,
  ) async {
    // A cancelled campaign: the form, with its own spinner, is hidden.
    final FakeMunicipalityGui gui = FakeMunicipalityGui()
      ..lotsData = lotsData(status: 'CANCELLED')
      ..deleteGate = Completer<void>();
    await pumpLots(tester, gui);
    expect(find.byKey(LotManagementView.submitKey), findsNothing);
    final Finder deleteButton = find.byKey(LotManagementView.deleteKey(1));
    Finder spinnerIn(Finder button) => find.descendant(
      of: button,
      matching: find.byType(CircularProgressIndicator),
    );
    expect(spinnerIn(deleteButton), findsNothing);

    await tapKey(tester, LotManagementView.deleteKey(1));
    await tester.tap(
      find.descendant(
        of: find.byType(AlertDialog),
        matching: find.text(LotManagementView.deleteLabel),
      ),
    );
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    expect(gui.deletedLots, <int>[1]);
    expect(spinnerIn(deleteButton), findsOneWidget);
    expect(
      find.descendant(
        of: deleteButton,
        matching: find.text(LotManagementView.deleteLabel),
      ),
      findsNothing,
    );
    expect(tester.widget<OutlinedButton>(deleteButton).onPressed, isNull);
    // Only the lot being deleted shows the spinner.
    expect(spinnerIn(find.byKey(LotManagementView.deleteKey(2))), findsNothing);

    gui.deleteGate!.complete();
    await tester.pumpAndSettle();

    expect(spinnerIn(deleteButton), findsNothing);
    expect(inSnackBar(LotManagementView.deletedMessage), findsOneWidget);
  });

  testWidgets('RF_GCO_6 the legend lists only the lots shown on the map', (
    tester,
  ) async {
    await pumpLots(tester, fakeGui());
    Finder inLegend(String text) =>
        inside(LotManagementView.mapLegendKey, find.text(text));
    const List<String> fixed = <String>[
      LotManagementView.freeLegend,
      LotManagementView.selectedLegend,
      LotManagementView.centreLegend,
    ];

    await chooseFilter(tester, LotManagementView.lotFilterKey, '#2 Lotto Sud');
    expect(inLegend('#2 Lotto Sud'), findsOneWidget);
    expect(inLegend('#1 Lotto Nord'), findsNothing);
    expect(inLegend('#3 Lotto Est'), findsNothing);
    for (final String entry in fixed) {
      expect(inLegend(entry), findsOneWidget, reason: entry);
    }
    // The lot keeps its own number and colour.
    final Finder entry = find.ancestor(
      of: inLegend('#2 Lotto Sud'),
      matching: find.byType(Row),
    );
    expect(
      find.descendant(of: entry.first, matching: find.text('2')),
      findsOneWidget,
    );
    final Container dot = tester.widget<Container>(
      find.descendant(of: entry.first, matching: find.byType(Container)).first,
    );
    expect(
      (dot.decoration! as BoxDecoration).color,
      LotManagementView.lotColours[1],
    );

    await chooseFilter(
      tester,
      LotManagementView.lotFilterKey,
      LotManagementView.freeOnly,
    );
    for (final String lot in <String>[
      '#1 Lotto Nord',
      '#2 Lotto Sud',
      '#3 Lotto Est',
    ]) {
      expect(inLegend(lot), findsNothing, reason: lot);
    }
    for (final String entry in fixed) {
      expect(inLegend(entry), findsOneWidget, reason: entry);
    }
  });

  testWidgets('RF_GCO_6 "Gestisci lotti" on the dashboard opens the page, '
      'and back returns', (tester) async {
    tester.view.physicalSize = const Size(1920, 2600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final FakeMunicipalityGui gui = FakeMunicipalityGui(
      campaigns: <CampaignSummary>[campaign],
    )..lotsData = lotsData();
    await tester.pumpWidget(
      WebApp(
        session: Session(token: 't', role: 'MUNICIPALITY'),
        municipalityGui: gui,
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text(MunicipalityDashboardView.lotsHeader), findsOneWidget);
    await tester.tap(find.text(MunicipalityDashboardView.manageLotsLabel));
    await tester.pumpAndSettle();

    expect(find.byType(LotManagementView), findsOneWidget);
    expect(gui.lotsCalls, <int>[3]);
    final Finder dashboardItem = find.byKey(
      ValueKey<String>('menu-${Routes.municipalityDashboard.path}'),
    );
    expect(tester.widget<ListTile>(dashboardItem).selected, isTrue);

    await tester.tap(find.byKey(LotManagementView.backKey));
    await tester.pumpAndSettle();
    expect(find.text(MunicipalityDashboardView.title), findsOneWidget);
  });

  testWidgets('RF_GCO_6 "Gestisci lotti" is on the cards of a narrow '
      'dashboard too', (tester) async {
    tester.view.physicalSize = const Size(500, 1200);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final FakeMunicipalityGui gui = FakeMunicipalityGui(
      campaigns: <CampaignSummary>[campaign],
    )..lotsData = lotsData();
    await tester.pumpWidget(
      WebApp(
        session: Session(token: 't', role: 'MUNICIPALITY'),
        municipalityGui: gui,
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text(MunicipalityDashboardView.manageLotsLabel));
    await tester.pumpAndSettle();

    expect(find.byType(LotManagementView), findsOneWidget);
  });
}
