/// Issue #45: "Campagne" and "Dettaglio lotti" of the installer (UC_GI_1).
///
/// One test per frame of `docs/spec/test/cp_UC_GI_1.md` (test plan C10_TP
/// 9.2), on the web app logged in as Fotovoltaica Vesuviana with a mocked
/// [InstallerGUI]; then the limits of the pages.
library;

import 'dart:async';
import 'dart:io';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/installer/installer_campaigns_view.dart';
import 'package:brightside_webapp/installer/installer_gui.dart';
import 'package:brightside_webapp/installer/lot_details_view.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:brightside_webapp/shell/app_shell.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../region/fake_region_gui.dart' show LogoutCounter;
import 'fake_installer_gui.dart';

/// Pumps the web app logged in as the installer, in a window of [size].
Future<FakeInstallerGui> pumpCampaigns(
  WidgetTester tester, {
  FakeInstallerGui? gui,
  Size size = const Size(1440, 900),
  UserGUI Function(Session session)? userGui,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final FakeInstallerGui installerGui = gui ?? FakeInstallerGui();
  await tester.pumpWidget(const SizedBox());
  final Session session = Session(token: 't', role: 'INSTALLER');
  await tester.pumpWidget(
    WebApp(
      session: session,
      userGui: userGui?.call(session),
      installerGui: installerGui,
    ),
  );
  await tester.pumpAndSettle();
  return installerGui;
}

/// Types [filter] and taps "Filtra" (UC_GI_1, step 1).
Future<void> applyFilter(WidgetTester tester, String filter) async {
  await tester.enterText(find.byKey(InstallerCampaignsView.filterKey), filter);
  await tester.tap(find.byKey(InstallerCampaignsView.applyKey));
  await tester.pumpAndSettle();
}

/// Opens the lots of [campaign] with "Visualizza lotti" (UC_GI_1, step 3).
Future<void> openLots(WidgetTester tester, String campaign) async {
  final Finder card = find.ancestor(
    of: find.text(campaign),
    matching: find.byWidgetPredicate(
      (Widget w) => w is Container && w.key is ValueKey<int>,
    ),
  );
  final Finder button = find.descendant(
    of: card,
    matching: find.text(InstallerCampaignsView.openLotsLabel),
  );
  await tester.ensureVisible(button);
  await tester.tap(button);
  await tester.pumpAndSettle();
}

/// Lets the map tiles, which are downloaded outside the fake clock, fail
/// until [done]: every request of a test gets HTTP 400 (flutter_test).
Future<void> settleTiles(WidgetTester tester, bool Function() done) async {
  for (int i = 0; i < 50 && !done(); i++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 100)),
    );
    await tester.pump(const Duration(milliseconds: 100));
  }
}

/// Runs [body] with debugPrint silenced: flutter_map prints one line per
/// failed tile.
Future<void> quietly(Future<void> Function() body) async {
  final original = debugPrint;
  debugPrint = (String? message, {int? wrapWidth}) {};
  try {
    await body();
  } finally {
    debugPrint = original;
  }
}

/// The campaign cards on the page.
Finder campaignCards() => find.descendant(
  of: find.byType(InstallerCampaignsView),
  matching: find.byWidgetPredicate(
    (Widget w) => w is Container && w.key is ValueKey<int>,
  ),
);

/// The lot cards on the page.
Finder lotCards() => find.descendant(
  of: find.byType(LotDetailsView),
  matching: find.byWidgetPredicate(
    (Widget w) => w is Container && w.key is ValueKey<int>,
  ),
);

/// The red border of the filter, when the filter is invalid.
Color filterBorder(WidgetTester tester) {
  final TextField field = tester.widget(
    find.byKey(InstallerCampaignsView.filterKey),
  );
  return (field.decoration!.enabledBorder! as OutlineInputBorder)
      .borderSide
      .color;
}

void main() {
  late Directory cache;

  // flutter_map keeps the downloaded tiles in a cache, in the cache folder of
  // the app that path_provider gives; tests have no platform folder, so the
  // channel answers with a temporary one.
  setUpAll(() {
    cache = Directory.systemTemp.createTempSync('brightside_lot_map_test');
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

  // Tiles are images keyed by URL: a tile still pending from an earlier test
  // would be reused instead of being requested again.
  setUp(() {
    imageCache.clear();
    imageCache.clearLiveImages();
  });

  // --- Test frames of cp_UC_GI_1 -------------------------------------------

  testWidgets('TC_GI_1_1 a filter matching no territory shows the warning', (
    tester,
  ) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);

    await applyFilter(tester, 'Napolii');

    expect(gui.filters.last, 'Napolii');
    expect(find.byKey(InstallerCampaignsView.warningKey), findsOneWidget);
    expect(find.text(InstallerCampaignsView.warningTitle), findsOneWidget);
    expect(find.text(invalidFilterMessage), findsOneWidget);
    expect(campaignCards(), findsNothing);
    expect(filterBorder(tester), brightSideError);
    // Back to step 1: the filter can be changed or removed.
    expect(find.text('Napolii'), findsOneWidget);
    await applyFilter(tester, 'Ottaviano');
    expect(find.byKey(InstallerCampaignsView.warningKey), findsNothing);
    expect(campaignCards(), findsOneWidget);
    expect(filterBorder(tester), brightSideAmber);
  });

  testWidgets('TC_GI_1_2 a filter outside the operating area shows the '
      'warning', (tester) async {
    await pumpCampaigns(tester);

    await applyFilter(tester, 'Salerno');

    expect(find.byKey(InstallerCampaignsView.warningKey), findsOneWidget);
    expect(find.text(outsideAreaMessage), findsOneWidget);
    expect(campaignCards(), findsNothing);
    await tester.tap(find.byKey(InstallerCampaignsView.removeKey));
    await tester.pumpAndSettle();
    expect(find.byKey(InstallerCampaignsView.warningKey), findsNothing);
    expect(campaignCards(), findsNWidgets(2));
  });

  testWidgets('TC_GI_1_3 no open campaign for the filter shows the message', (
    tester,
  ) async {
    await pumpCampaigns(tester);

    await applyFilter(tester, 'Nola');

    expect(campaignCards(), findsNothing);
    expect(
      find.text(InstallerCampaignsView.noCampaignsMessage('Nola')),
      findsOneWidget,
    );
    expect(
      InstallerCampaignsView.noCampaignsMessage('Nola'),
      'Non risultano campagne aperte per il filtro geografico «Nola». '
      'Modificare o rimuovere il filtro.',
    );
    expect(find.byKey(InstallerCampaignsView.filterKey), findsOneWidget);
  });

  testWidgets('TC_GI_1_4 database unreachable shows its message', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui();
    await pumpCampaigns(tester, gui: gui);
    gui.campaignsError = const ApiException(
      'DATABASE_CONNECTION_ERROR',
      databaseMessage,
    );

    await applyFilter(tester, 'Ottaviano');

    expect(find.text(databaseMessage), findsOneWidget);
    expect(find.byType(ErrorMessage), findsOneWidget);
    expect(campaignCards(), findsNothing);
    expect(find.byKey(InstallerCampaignsView.warningKey), findsNothing);
  });

  testWidgets('TC_GI_1_5 a valid filter lists only the open campaigns of the '
      'municipality', (tester) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);

    await applyFilter(tester, 'Ottaviano');

    expect(gui.filters.last, 'Ottaviano');
    expect(campaignCards(), findsOneWidget);
    expect(find.text('Ottaviano Solare 2027'), findsOneWidget);
    expect(find.text('Ottaviano (NA)'), findsOneWidget);
    // The seed closes the campaign on 31/03/2027 (cp_UC_GI_1, notes).
    expect(find.text('31/03/2027'), findsOneWidget);
    expect(find.text('3'), findsOneWidget);
    expect(find.text('Aperta'), findsOneWidget);
    expect(find.text('Cicciano Solare'), findsNothing);
    expect(find.text('Battipaglia Sole'), findsNothing);
    expect(find.text('Nola Energia 2027'), findsNothing);
  });

  testWidgets('TC_GI_1_6 no filter lists the open campaigns of the area', (
    tester,
  ) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);

    expect(gui.filters, <String>['']);
    expect(find.text(InstallerCampaignsView.title), findsOneWidget);
    expect(campaignCards(), findsNWidgets(2));
    expect(find.text('Cicciano Solare'), findsOneWidget);
    expect(find.text('Ottaviano Solare 2027'), findsOneWidget);
    expect(find.text('0'), findsOneWidget);
    expect(find.text('3'), findsOneWidget);
    expect(
      find.text('${InstallerCampaignsView.lotCountLabel}:'),
      findsNWidgets(2),
    );
  });

  testWidgets('TC_GI_1_7 a campaign without lots shows the message', (
    tester,
  ) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);

    await openLots(tester, 'Cicciano Solare');

    expect(gui.lotRequests, <int>[cicciano.id]);
    expect(find.byType(LotDetailsView), findsOneWidget);
    expect(
      find.text(LotDetailsView.noLotsMessage('Cicciano Solare')),
      findsOneWidget,
    );
    expect(lotCards(), findsNothing);
    expect(find.byType(MapWidget), findsNothing);
    // Back to step 3: another campaign can be chosen.
    await tester.tap(find.byKey(LotDetailsView.backKey));
    await tester.pumpAndSettle();
    expect(find.byType(InstallerCampaignsView), findsOneWidget);
    expect(campaignCards(), findsNWidgets(2));
  });

  testWidgets('TC_GI_1_8 map service unreachable shows its message and keeps '
      'the lots', (tester) async {
    await quietly(() async {
      await pumpCampaigns(tester);
      await applyFilter(tester, 'Ottaviano');
      await openLots(tester, 'Ottaviano Solare 2027');

      final Finder message = find.text(MapWidget.unavailableMessage);
      await settleTiles(tester, () => message.evaluate().isNotEmpty);

      expect(
        find.descendant(
          of: find.byKey(LotDetailsView.mapAreaKey),
          matching: message,
        ),
        findsOneWidget,
      );
      expect(
        MapWidget.unavailableMessage,
        'Impossibile connettersi al Servizio Mappe, riprovare più tardi',
      );
      expect(lotCards(), findsNWidgets(3));
      expect(find.text('#2 Lotto 2'), findsOneWidget);
      // Leave no tile download running after the test.
      await tester.pumpWidget(const SizedBox());
      await settleTiles(tester, () => false);
    });
  });

  testWidgets('TC_GI_1_9 the lots show members, power, packages and their '
      'position on the map', (tester) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);
    await applyFilter(tester, 'Ottaviano');

    await openLots(tester, 'Ottaviano Solare 2027');

    expect(gui.lotRequests, <int>[ottaviano.id]);
    expect(
      find.text(LotDetailsView.title('Ottaviano Solare 2027')),
      findsOneWidget,
    );
    expect(find.text('DETTAGLIO LOTTI: OTTAVIANO SOLARE 2027'), findsOneWidget);
    expect(
      find.text('Comune di Ottaviano · Scadenza 31/03/2027'),
      findsOneWidget,
    );
    expect(lotCards(), findsNWidgets(3));
    final Finder lot2 = find.byKey(const ValueKey<int>(2));
    Finder inLot2(String text) =>
        find.descendant(of: lot2, matching: find.text(text));
    expect(inLot2('#2 Lotto 2'), findsOneWidget);
    expect(inLot2('12'), findsOneWidget);
    expect(inLot2('54 kWp'), findsOneWidget);
    expect(
      inLot2('Solo impianto (5), Impianto + batteria (7)'),
      findsOneWidget,
    );
    expect(inLot2('20/03/2027'), findsOneWidget);
    expect(inLot2('Aperto'), findsOneWidget);
    expect(inLot2(LotDetailsView.offerLabel), findsOneWidget);
    final Finder lot3 = find.byKey(const ValueKey<int>(3));
    expect(
      find.descendant(of: lot3, matching: find.text('Chiuso')),
      findsOneWidget,
    );
    expect(
      find.descendant(of: lot3, matching: find.text(LotDetailsView.offerLabel)),
      findsNothing,
    );
    final MapWidget map = tester.widget(
      find.descendant(
        of: find.byKey(LotDetailsView.mapAreaKey),
        matching: find.byType(MapWidget),
      ),
    );
    expect(
      map.points.map(
        (MapPoint p) => (p.latitude, p.longitude, p.label, p.muted),
      ),
      <(double, double, String, bool)>[
        (40.8497, 14.4785, '#1 Lotto 1 (36 kWp)', false),
        (40.8556, 14.4870, '#2 Lotto 2 (54 kWp)', false),
        // The closed lot is grey on the map, and its label says so.
        (40.8440, 14.4690, '#3 Lotto 3 (27 kWp) · Chiuso', true),
      ],
    );
    expect(find.byKey(LotDetailsView.mapLegendKey), findsOneWidget);
    expect(find.text(LotDetailsView.openLegend), findsOneWidget);
    expect(find.text(LotDetailsView.closedLegend), findsOneWidget);
  });

  testWidgets('RF_GI_1 in the dark theme too the closed lot is grey on the '
      'map', (tester) async {
    tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
    addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);
    await pumpCampaigns(tester);
    expect(
      Theme.of(tester.element(find.byType(InstallerCampaignsView))).brightness,
      Brightness.dark,
    );

    await openLots(tester, 'Ottaviano Solare 2027');

    Color markerOf(String label) {
      final Finder marker = find.byWidgetPredicate(
        (Widget w) => w is RawTooltip && w.semanticsTooltip == label,
      );
      final DecoratedBox box = tester.widget(
        find.descendant(of: marker, matching: find.byType(DecoratedBox)).last,
      );
      return (box.decoration as BoxDecoration).color!;
    }

    expect(markerOf('#3 Lotto 3 (27 kWp) · Chiuso'), MapWidget.mutedColor);
    expect(markerOf('#2 Lotto 2 (54 kWp)'), isNot(MapWidget.mutedColor));
  });

  // --- Issue #45: menu, navigation and limits ------------------------------

  testWidgets('RF_GI_1 the menu is MENU INSTALLATORE and keeps Campagne '
      'highlighted on the lots', (tester) async {
    await pumpCampaigns(tester);

    expect(find.text('MENU INSTALLATORE'), findsOneWidget);
    final Finder campaigns = find.byKey(
      ValueKey<String>('menu-${Routes.installerCampaigns.path}'),
    );
    expect(tester.widget<ListTile>(campaigns).selected, isTrue);

    await openLots(tester, 'Ottaviano Solare 2027');

    expect(tester.widget<ListTile>(campaigns).selected, isTrue);
    expect(
      find.descendant(
        of: find.byType(AppBar),
        matching: find.text(Routes.lotDetails.title),
      ),
      findsOneWidget,
    );
    expect(Routes.menuItemOf(Routes.lotDetails), Routes.installerCampaigns);
  });

  testWidgets('RF_GI_1 the page shows the operating area of the installer', (
    tester,
  ) async {
    await pumpCampaigns(tester);

    expect(find.byKey(InstallerCampaignsView.areaKey), findsOneWidget);
    expect(find.text('Area operativa: Provincia di Napoli'), findsOneWidget);

    final FakeInstallerGui region = FakeInstallerGui()
      ..operatingArea = 'Campania';
    await pumpCampaigns(tester, gui: region);
    expect(
      find.text('Area operativa: Campania - Tutte le province'),
      findsOneWidget,
    );
  });

  testWidgets('RF_GI_1 a municipality without campaigns, such as Saviano, '
      'shows no warning', (tester) async {
    await pumpCampaigns(tester);

    await applyFilter(tester, 'Saviano');

    expect(find.byKey(InstallerCampaignsView.warningKey), findsNothing);
    expect(
      find.text(InstallerCampaignsView.noCampaignsMessage('Saviano')),
      findsOneWidget,
    );
  });

  testWidgets('RF_GI_1 "Torna alle campagne" keeps the filter applied', (
    tester,
  ) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);
    await applyFilter(tester, 'Ottaviano');
    await openLots(tester, 'Ottaviano Solare 2027');

    await tester.tap(find.byKey(LotDetailsView.backKey));
    await tester.pumpAndSettle();

    expect(find.byType(InstallerCampaignsView), findsOneWidget);
    expect(gui.filters, <String>['', 'Ottaviano', 'Ottaviano']);
    expect(
      tester
          .widget<TextField>(find.byKey(InstallerCampaignsView.filterKey))
          .controller!
          .text,
      'Ottaviano',
    );
    expect(campaignCards(), findsOneWidget);
    expect(find.text('Cicciano Solare'), findsNothing);
  });

  testWidgets('RF_GI_1 without a filter "Torna alle campagne" lists the '
      'whole area again', (tester) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);
    await openLots(tester, 'Cicciano Solare');

    await tester.tap(find.byKey(LotDetailsView.backKey));
    await tester.pumpAndSettle();

    expect(gui.filters, <String>['', '']);
    expect(campaignCards(), findsNWidgets(2));
  });

  testWidgets('RF_GI_1 the filter is searched and quoted with single spaces', (
    tester,
  ) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);

    await applyFilter(tester, '  San  Giuseppe   Vesuviano ');

    expect(gui.filters.last, 'San Giuseppe Vesuviano');
    expect(
      find.text(
        InstallerCampaignsView.noCampaignsMessage('San Giuseppe Vesuviano'),
      ),
      findsOneWidget,
    );
    expect(
      tester
          .widget<TextField>(find.byKey(InstallerCampaignsView.filterKey))
          .controller!
          .text,
      'San Giuseppe Vesuviano',
    );
    expect(InstallerCampaignsView.normalizeFilter(' a \t b\n c '), 'a b c');
  });

  testWidgets('RF_GI_1 a campaign that is no longer open shows the message '
      'of the backend', (tester) async {
    final FakeInstallerGui gui = FakeInstallerGui()
      ..lotsError = const ApiException(
        'FORBIDDEN',
        "Campagna non disponibile: non è aperta, tornare all'elenco",
      );
    await pumpCampaigns(tester, gui: gui);

    await openLots(tester, 'Ottaviano Solare 2027');

    expect(
      find.text("Campagna non disponibile: non è aperta, tornare all'elenco"),
      findsOneWidget,
    );
    expect(lotCards(), findsNothing);
    expect(find.byKey(LotDetailsView.backKey), findsOneWidget);
  });

  testWidgets('RF_GI_1 "Rimuovi filtro" empties the filter and lists the '
      'whole area', (tester) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);
    await applyFilter(tester, 'Ottaviano');

    await tester.tap(find.byKey(InstallerCampaignsView.removeKey));
    await tester.pumpAndSettle();

    expect(gui.filters, <String>['', 'Ottaviano', '']);
    expect(find.text('Ottaviano'), findsNothing);
    expect(campaignCards(), findsNWidgets(2));
  });

  testWidgets('RF_GI_1 Enter in the filter searches too', (tester) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);

    await tester.enterText(
      find.byKey(InstallerCampaignsView.filterKey),
      ' Ottaviano ',
    );
    await tester.testTextInput.receiveAction(TextInputAction.search);
    await tester.pumpAndSettle();

    expect(gui.filters.last, 'Ottaviano');
    expect(campaignCards(), findsOneWidget);
  });

  testWidgets('RNF_US_1 the filter waits while the search runs', (
    tester,
  ) async {
    final FakeInstallerGui gui = await pumpCampaigns(tester);
    gui.pending = Completer<void>();

    await tester.enterText(
      find.byKey(InstallerCampaignsView.filterKey),
      'Ottaviano',
    );
    await tester.tap(find.byKey(InstallerCampaignsView.applyKey));
    await tester.pump();

    expect(find.byType(LoadingIndicator), findsOneWidget);
    expect(
      tester
          .widget<FilledButton>(find.byKey(InstallerCampaignsView.applyKey))
          .onPressed,
      isNull,
    );
    gui.pending!.complete();
    await tester.pumpAndSettle();
    expect(campaignCards(), findsOneWidget);
  });

  testWidgets('RF_GI_1 no open campaign in the whole area', (tester) async {
    await pumpCampaigns(tester, gui: _EmptyAreaGui());

    expect(campaignCards(), findsNothing);
    expect(
      find.text('Non risultano campagne aperte nella tua area operativa.'),
      findsOneWidget,
    );
  });

  testWidgets('RF_GI_1 "Presenta offerta" is coming with UC_GI_2', (
    tester,
  ) async {
    await pumpCampaigns(tester);
    await openLots(tester, 'Ottaviano Solare 2027');

    final Finder offer = find.descendant(
      of: find.byKey(const ValueKey<int>(1)),
      matching: find.text(LotDetailsView.offerLabel),
    );
    await tester.ensureVisible(offer);
    await tester.tap(offer);
    await tester.pump();

    expect(find.text('In arrivo'), findsOneWidget);
  });

  testWidgets('RF_GI_1 an error on the lots shows its message and "Riprova"', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui()
      ..lotsError = const ApiException(
        'FORBIDDEN',
        'Campagna non disponibile nella tua area operativa',
      );
    await pumpCampaigns(tester, gui: gui);

    await openLots(tester, 'Ottaviano Solare 2027');

    expect(
      find.text('Campagna non disponibile nella tua area operativa'),
      findsOneWidget,
    );
    gui.lotsError = null;
    await tester.tap(find.text('Riprova'));
    await tester.pumpAndSettle();
    expect(lotCards(), findsNWidgets(3));
    expect(gui.lotRequests, <int>[ottaviano.id, ottaviano.id]);
  });

  testWidgets('RF_GI_1 an expired session opens the login page', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui()
      ..campaignsError = const ApiException(
        ApiClient.unauthorizedCode,
        'Sessione scaduta, effettuare di nuovo l\'accesso',
      );

    late LogoutCounter userGui;
    await pumpCampaigns(
      tester,
      gui: gui,
      userGui: (Session session) => userGui = LogoutCounter(session),
    );

    expect(find.byType(LoginView), findsOneWidget);
    expect(userGui.logouts, 1);
    expect(find.byType(InstallerCampaignsView), findsNothing);
  });

  testWidgets('RF_GI_1 the lots page opened without a campaign asks for one', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui();
    await pumpCampaigns(tester, gui: gui);

    final NavigatorState navigator = tester.state(find.byType(Navigator));
    unawaited(navigator.pushReplacementNamed(Routes.lotDetails.path));
    await tester.pumpAndSettle();

    expect(find.text(LotDetailsView.noCampaignMessage), findsOneWidget);
    expect(gui.lotRequests, isEmpty);
  });

  testWidgets('RNF_PA_2 on a phone (360 x 740) the map goes under the lots', (
    tester,
  ) async {
    await pumpCampaigns(tester, size: const Size(360, 740));
    expect(tester.takeException(), isNull);
    expect(find.byType(AppShell), findsOneWidget);

    await openLots(tester, 'Ottaviano Solare 2027');

    expect(tester.takeException(), isNull);
    final double lastLot = tester
        .getBottomLeft(find.byKey(const ValueKey<int>(3)))
        .dy;
    final double map = tester
        .getTopLeft(find.byKey(LotDetailsView.mapAreaKey))
        .dy;
    expect(map, greaterThan(lastLot));
  });

  testWidgets('RF_GI_1 on a wide page the map is next to the lots', (
    tester,
  ) async {
    await pumpCampaigns(tester);

    await openLots(tester, 'Ottaviano Solare 2027');

    final double lots = tester
        .getTopRight(find.byKey(const ValueKey<int>(1)))
        .dx;
    final double map = tester
        .getTopLeft(find.byKey(LotDetailsView.mapAreaKey))
        .dx;
    expect(map, greaterThan(lots));
  });

  test('RF_GI_1 power and packages are written in Italian', () {
    expect(LotDetailsView.power(54), '54 kWp');
    expect(LotDetailsView.power(27.5), '27,5 kWp');
    expect(LotDetailsView.packages(const <LotPackage>[]), '');
  });
}

/// An operating area without open campaigns.
class _EmptyAreaGui extends FakeInstallerGui {
  @override
  Future<List<InstallerCampaign>> listCampaigns(String geoFilter) async =>
      <InstallerCampaign>[];
}
