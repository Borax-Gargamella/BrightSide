/// Issue #75: editing a campaign from the dashboard (RF_GCO_2).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/municipality/campaign_creation_form_view.dart';
import 'package:brightside_webapp/municipality/municipality_dashboard_view.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_municipality_gui.dart';

const Color gold = Color(0xFFF4AF25);
const Color red = Color(0xFF941C1C);

/// Today, without the time.
DateTime _today() {
  final DateTime now = DateTime.now();
  return DateTime(now.year, now.month, now.day);
}

/// A scheduled campaign that admits only "Solo impianto".
final CampaignSummary scheduled = CampaignSummary(
  id: 7,
  name: 'Nola Energia 2027',
  openingDate: DateTime(2099, 3, 1),
  closingDate: DateTime(2099, 3, 31),
  minEnrollments: 40,
  status: 'SCHEDULED',
  packages: const <String>['Solo impianto'],
);

/// An open campaign with both packages, closing on the first day of this
/// month, so that the date picker opens on this month.
final CampaignSummary open = CampaignSummary(
  id: 3,
  name: 'Cicciano Solare',
  openingDate: DateTime(2020, 11, 1),
  closingDate: DateTime(_today().year, _today().month),
  minEnrollments: 50,
  status: 'OPEN',
  packages: const <String>['Solo impianto', 'Impianto + batteria'],
);

CampaignSummary _with(int id, String status) => CampaignSummary(
  id: id,
  name: 'Campagna $id',
  openingDate: DateTime(2026, 11, 1),
  closingDate: DateTime(2027, 1, 31),
  minEnrollments: 10,
  status: status,
  packages: const <String>['Solo impianto'],
);

/// Pumps the web app of a municipality on its dashboard, with [campaigns].
Future<FakeMunicipalityGui> pumpDashboard(
  WidgetTester tester,
  List<CampaignSummary> campaigns, {
  Size size = const Size(1920, 1080),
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

/// Taps "Modifica" of the campaign [id] on the dashboard.
Future<void> openEdit(WidgetTester tester, int id) async {
  final Finder button = find.byKey(
    MunicipalityDashboardView.editCampaignKey(id),
  );
  await tester.ensureVisible(button);
  await tester.tap(button);
  await tester.pumpAndSettle();
}

Future<void> save(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(CampaignCreationFormView.confirmKey));
  await tester.tap(find.byKey(CampaignCreationFormView.confirmKey));
  await tester.pumpAndSettle();
}

TextField field(WidgetTester tester, Key key) => tester.widget(find.byKey(key));

Checkbox checkbox(WidgetTester tester, int id) =>
    tester.widget(find.byKey(CampaignCreationFormView.packageKey(id)));

Color borderOf(WidgetTester tester, Key key) =>
    field(tester, key).decoration!.enabledBorder!.borderSide.color;

Finder inAppBar(Finder finder) =>
    find.descendant(of: find.byType(AppBar), matching: finder);

void main() {
  testWidgets('RF_GCO_2 "Modifica" opens the form filled in with the '
      'campaign', (tester) async {
    await pumpDashboard(tester, <CampaignSummary>[scheduled]);

    expect(find.text(MunicipalityDashboardView.actionsHeader), findsOneWidget);
    await openEdit(tester, scheduled.id);

    expect(find.byType(CampaignCreationFormView), findsOneWidget);
    expect(
      inAppBar(find.text(CampaignCreationFormView.editTitle)),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byType(CampaignCreationFormView),
        matching: find.text(CampaignCreationFormView.editTitle),
      ),
      findsOneWidget,
    );
    expect(find.text(CampaignCreationFormView.title), findsNothing);
    expect(find.byType(NewCampaignButton), findsNothing);
    expect(
      field(tester, CampaignCreationFormView.nameKey).controller!.text,
      'Nola Energia 2027',
    );
    expect(
      field(tester, CampaignCreationFormView.openingDateKey).controller!.text,
      '01/03/2099',
    );
    expect(
      field(tester, CampaignCreationFormView.closingDateKey).controller!.text,
      '31/03/2099',
    );
    expect(
      field(
        tester,
        CampaignCreationFormView.minEnrollmentsKey,
      ).controller!.text,
      '40',
    );
    expect(checkbox(tester, 1).value, isTrue);
    expect(checkbox(tester, 2).value, isFalse);
    expect(find.text(CampaignCreationFormView.saveLabel), findsOneWidget);
    expect(find.text(CampaignCreationFormView.confirmLabel), findsNothing);
    expect(find.text(CampaignCreationFormView.openNotice), findsNothing);
    // The form keeps "Gestione Campagne" highlighted in the menu.
    final ListTile item = tester.widget(
      find.byKey(ValueKey<String>('menu-${Routes.municipalityDashboard.path}')),
    );
    expect(item.selected, isTrue);
  });

  testWidgets('RF_GCO_2 a scheduled campaign: every field can change and '
      '"Salva modifiche" goes back with the message', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[scheduled],
    );
    await openEdit(tester, scheduled.id);

    for (final Key key in <Key>[
      CampaignCreationFormView.nameKey,
      CampaignCreationFormView.openingDateKey,
      CampaignCreationFormView.closingDateKey,
      CampaignCreationFormView.minEnrollmentsKey,
    ]) {
      expect(field(tester, key).enabled, isTrue, reason: '$key');
    }
    await tester.enterText(
      find.byKey(CampaignCreationFormView.nameKey),
      'Nola Sole 2027',
    );
    await tester.enterText(
      find.byKey(CampaignCreationFormView.minEnrollmentsKey),
      '70',
    );
    await tester.tap(find.byKey(CampaignCreationFormView.packageKey(1)));
    await tester.tap(find.byKey(CampaignCreationFormView.packageKey(2)));
    await tester.pumpAndSettle();
    await save(tester);

    final (int id, CampaignData data) = gui.updatedCampaigns.single;
    expect(id, scheduled.id);
    expect(data.toJson(), <String, Object?>{
      'name': 'Nola Sole 2027',
      'openingDate': '2099-03-01',
      'closingDate': '2099-03-31',
      'minEnrollments': 70,
      'packageIds': <int>[2],
    });
    expect(gui.created, isEmpty);
    expect(find.byType(MunicipalityDashboardView), findsOneWidget);
    expect(find.text('Campagna modificata con successo'), findsOneWidget);
  });

  testWidgets('RF_GCO_2 an open campaign: only the closing date can change', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[open],
    );
    await openEdit(tester, open.id);

    expect(find.text(CampaignCreationFormView.openNotice), findsOneWidget);
    for (final Key key in <Key>[
      CampaignCreationFormView.nameKey,
      CampaignCreationFormView.openingDateKey,
      CampaignCreationFormView.minEnrollmentsKey,
    ]) {
      expect(field(tester, key).enabled, isFalse, reason: '$key');
    }
    expect(
      field(tester, CampaignCreationFormView.closingDateKey).enabled,
      isTrue,
    );
    expect(checkbox(tester, 1).value, isTrue);
    expect(checkbox(tester, 2).value, isTrue);
    expect(checkbox(tester, 1).onChanged, isNull);
    expect(checkbox(tester, 2).onChanged, isNull);

    final DateTime today = _today();
    await tester.tap(find.byKey(CampaignCreationFormView.closingDateKey));
    await tester.pumpAndSettle();
    await tester.tap(find.text('${today.day}'));
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    await save(tester);

    final (int id, CampaignData data) = gui.updatedCampaigns.single;
    expect(id, open.id);
    expect(data.toJson(), <String, Object?>{
      'name': 'Cicciano Solare',
      'openingDate': '2020-11-01',
      'closingDate': isoDate(today),
      'minEnrollments': 50,
      'packageIds': <int>[1, 2],
    });
    expect(find.text('Campagna modificata con successo'), findsOneWidget);
  });

  testWidgets('RF_GCO_2 no "Modifica" for cancelled or closed campaigns', (
    tester,
  ) async {
    final List<CampaignSummary> campaigns = <CampaignSummary>[
      _with(1, 'SCHEDULED'),
      _with(2, 'OPEN'),
      _with(3, 'CANCELLED'),
      _with(4, 'CLOSED'),
    ];
    for (final Size size in <Size>[
      const Size(1920, 1080),
      const Size(500, 1600),
    ]) {
      await pumpDashboard(tester, campaigns, size: size);

      for (final (int id, bool shown) in <(int, bool)>[
        (1, true),
        (2, true),
        (3, false),
        (4, false),
      ]) {
        expect(
          find.byKey(MunicipalityDashboardView.editCampaignKey(id)),
          shown ? findsOneWidget : findsNothing,
          reason: '$size campaign $id',
        );
      }
      expect(
        find.text(MunicipalityDashboardView.editLabel),
        findsNWidgets(2),
        reason: '$size',
      );
    }
  });

  testWidgets('RF_GCO_2 a date error is shown under ATTENZIONE!', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[open],
    );
    gui.updateError = const ApiException(
      'INCONSISTENT_DATES',
      'Date di validità non coerenti. La Data di Chiusura non può precedere '
          'la data odierna.',
      <String>['closingDate'],
    );
    await openEdit(tester, open.id);

    await save(tester);

    expect(find.byKey(CampaignCreationFormView.warningKey), findsOneWidget);
    expect(find.text(CampaignCreationFormView.warningTitle), findsOneWidget);
    expect(find.text(gui.updateError!.message), findsOneWidget);
    expect(borderOf(tester, CampaignCreationFormView.closingDateKey), red);
    expect(borderOf(tester, CampaignCreationFormView.openingDateKey), gold);
    expect(find.byType(CampaignCreationFormView), findsOneWidget);
  });

  testWidgets('RF_GCO_2 a 409 is shown at the top of the form', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[scheduled],
    );
    gui.updateError = const ApiException(
      'CONFLICT',
      'La campagna non può più essere modificata',
    );
    await openEdit(tester, scheduled.id);

    await save(tester);

    expect(find.byKey(CampaignCreationFormView.systemErrorKey), findsOneWidget);
    expect(
      find.text('La campagna non può più essere modificata'),
      findsOneWidget,
    );
    expect(find.byKey(CampaignCreationFormView.warningKey), findsNothing);
    expect(find.byType(CampaignCreationFormView), findsOneWidget);
    expect(gui.updatedCampaigns, hasLength(1));
  });
}
