/// Issue #75: cancelling a campaign from the dashboard (RF_GCO_3).
library;

import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/municipality/municipality_dashboard_view.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_municipality_gui.dart';

const Size wide = Size(1920, 1080);
const Size phone = Size(360, 740);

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
  Size size = wide,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final FakeMunicipalityGui gui = FakeMunicipalityGui(
    campaigns: List<CampaignSummary>.of(campaigns),
  );
  await tester.pumpWidget(
    WebApp(
      session: Session(token: 't', role: 'MUNICIPALITY'),
      municipalityGui: gui,
    ),
  );
  await tester.pumpAndSettle();
  return gui;
}

Finder cancelButton(int id) =>
    find.byKey(MunicipalityDashboardView.cancelCampaignKey(id));

Finder inDialog(String text) =>
    find.descendant(of: find.byType(AlertDialog), matching: find.text(text));

/// Taps "Annulla campagna" of the campaign [id]: the confirmation opens.
Future<void> askCancel(WidgetTester tester, int id) async {
  await tester.ensureVisible(cancelButton(id));
  await tester.tap(cancelButton(id));
  await tester.pumpAndSettle();
}

/// Confirms the cancellation in the open dialog.
Future<void> confirm(WidgetTester tester) async {
  await tester.tap(inDialog(MunicipalityDashboardView.cancelCampaignLabel));
  await tester.pumpAndSettle();
}

OutlinedButton outlined(WidgetTester tester, Key key) => tester.widget(
  find.descendant(of: find.byKey(key), matching: find.byType(OutlinedButton)),
);

void main() {
  testWidgets('RF_GCO_3 "Annulla campagna" asks for a confirmation', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[_with(1, 'OPEN')],
    );

    await askCancel(tester, 1);

    expect(find.byType(AlertDialog), findsOneWidget);
    expect(
      inDialog(MunicipalityDashboardView.cancelQuestion('Campagna 1')),
      findsOneWidget,
    );
    expect(
      MunicipalityDashboardView.cancelQuestion('Campagna 1'),
      "Annullare la campagna «Campagna 1»? Gli aderenti saranno avvisati via "
      "e-mail e l'operazione non si può annullare.",
    );
    expect(inDialog(MunicipalityDashboardView.cancelBackLabel), findsOneWidget);
    expect(
      inDialog(MunicipalityDashboardView.cancelCampaignLabel),
      findsOneWidget,
    );
    expect(gui.cancelled, isEmpty);
  });

  testWidgets('RF_GCO_3 "Indietro" closes the confirmation without calling '
      'the API', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[_with(1, 'SCHEDULED')],
    );
    final int listCalls = gui.listCalls;
    await askCancel(tester, 1);

    await tester.tap(inDialog(MunicipalityDashboardView.cancelBackLabel));
    await tester.pumpAndSettle();

    expect(find.byType(AlertDialog), findsNothing);
    expect(gui.cancelled, isEmpty);
    expect(gui.listCalls, listCalls);
    expect(find.text('Programmata'), findsOneWidget);
    expect(cancelButton(1), findsOneWidget);
  });

  testWidgets('RF_GCO_3 a confirmed cancellation shows the message and reads '
      'the campaigns again', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[_with(1, 'OPEN'), _with(2, 'SCHEDULED')],
    );
    final int listCalls = gui.listCalls;
    await askCancel(tester, 1);

    await confirm(tester);

    expect(gui.cancelled, <int>[1]);
    expect(find.byType(AlertDialog), findsNothing);
    expect(find.text('Campagna annullata con successo'), findsOneWidget);
    expect(gui.listCalls, listCalls + 1);
    expect(find.text('Annullata'), findsOneWidget);
    expect(cancelButton(1), findsNothing);
    expect(
      find.byKey(MunicipalityDashboardView.editCampaignKey(1)),
      findsNothing,
    );
    expect(cancelButton(2), findsOneWidget);
  });

  testWidgets('RF_GCO_3 e-mails not sent: the campaign is cancelled and a '
      'warning is shown', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[_with(1, 'OPEN')],
    );
    gui.cancelNotification = CampaignCancelled.notSent;
    await askCancel(tester, 1);

    await confirm(tester);

    expect(gui.cancelled, <int>[1]);
    expect(
      find.text(
        'Campagna annullata, ma non è stato possibile inviare le e-mail agli '
        'aderenti',
      ),
      findsOneWidget,
    );
    final SnackBar bar = tester.widget(find.byType(SnackBar));
    expect(
      bar.backgroundColor,
      Theme.of(tester.element(find.byType(SnackBar))).colorScheme.error,
    );
    expect(find.text('Campagna annullata con successo'), findsNothing);
    expect(find.text('Annullata'), findsOneWidget);
  });

  testWidgets('RF_GCO_3 a 409 is shown and the campaigns are read again', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[_with(1, 'OPEN')],
    );
    gui.cancelError = const ApiException(
      'CONFLICT',
      'La campagna non può essere annullata',
    );
    final int listCalls = gui.listCalls;
    await askCancel(tester, 1);

    await confirm(tester);

    expect(gui.cancelled, <int>[1]);
    expect(find.text('La campagna non può essere annullata'), findsOneWidget);
    expect(gui.listCalls, listCalls + 1);
    final OutlinedButton button = outlined(
      tester,
      MunicipalityDashboardView.cancelCampaignKey(1),
    );
    expect(button.onPressed, isNotNull);
  });

  testWidgets('RF_GCO_3 while the campaign is cancelled every button is '
      'disabled and a progress indicator is shown', (tester) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[_with(1, 'OPEN'), _with(2, 'SCHEDULED')],
    );
    final Completer<void> gate = Completer<void>();
    gui.cancelGate = gate;
    await askCancel(tester, 1);
    await tester.tap(inDialog(MunicipalityDashboardView.cancelCampaignLabel));
    await tester.pump();
    await tester.pump();

    expect(cancelButton(1), findsNothing);
    expect(find.byType(CircularProgressIndicator), findsOneWidget);
    for (final Key key in <Key>[
      MunicipalityDashboardView.cancelCampaignKey(2),
      MunicipalityDashboardView.editCampaignKey(1),
      MunicipalityDashboardView.editCampaignKey(2),
      MunicipalityDashboardView.manageLotsKey(1),
      MunicipalityDashboardView.manageLotsKey(2),
    ]) {
      expect(outlined(tester, key).onPressed, isNull, reason: '$key');
    }

    gate.complete();
    await tester.pumpAndSettle();

    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(
      outlined(
        tester,
        MunicipalityDashboardView.cancelCampaignKey(2),
      ).onPressed,
      isNotNull,
    );
    expect(gui.cancelled, <int>[1]);
  });

  testWidgets('RF_GCO_3 no "Annulla campagna" for cancelled or closed '
      'campaigns', (tester) async {
    final List<CampaignSummary> campaigns = <CampaignSummary>[
      _with(1, 'SCHEDULED'),
      _with(2, 'OPEN'),
      _with(3, 'CANCELLED'),
      _with(4, 'CLOSED'),
    ];
    for (final Size size in <Size>[wide, phone]) {
      await pumpDashboard(tester, campaigns, size: size);

      for (final (int id, bool shown) in <(int, bool)>[
        (1, true),
        (2, true),
        (3, false),
        (4, false),
      ]) {
        expect(
          cancelButton(id),
          shown ? findsOneWidget : findsNothing,
          reason: '$size campaign $id',
        );
      }
      expect(tester.takeException(), isNull, reason: '$size');
    }
  });

  testWidgets('RF_GCO_3 a narrow dashboard cancels from the cards', (
    tester,
  ) async {
    final FakeMunicipalityGui gui = await pumpDashboard(
      tester,
      <CampaignSummary>[_with(1, 'OPEN')],
      size: phone,
    );
    expect(find.byType(Table), findsNothing);

    await askCancel(tester, 1);
    await confirm(tester);

    expect(gui.cancelled, <int>[1]);
    expect(find.text('Campagna annullata con successo'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  group('the dashboard alone', () {
    Future<void> pumpView(WidgetTester tester, Widget view) async {
      tester.view.physicalSize = wide;
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        MaterialApp(
          theme: buildBrightSideTheme(),
          home: Scaffold(body: view),
        ),
      );
      await tester.pumpAndSettle();
    }

    testWidgets('RF_GCO_3 "Annulla campagna" is there without "Modifica"', (
      tester,
    ) async {
      await pumpView(
        tester,
        MunicipalityDashboardView(
          gui: FakeMunicipalityGui(
            campaigns: <CampaignSummary>[_with(1, 'OPEN')],
          ),
          onNewCampaign: () {},
          onSessionExpired: (_) {},
        ),
      );

      expect(
        find.text(MunicipalityDashboardView.actionsHeader),
        findsOneWidget,
      );
      expect(cancelButton(1), findsOneWidget);
      expect(
        find.byKey(MunicipalityDashboardView.editCampaignKey(1)),
        findsNothing,
      );
    });

    testWidgets('RF_GCO_3 a 401 sends the user back to the login page', (
      tester,
    ) async {
      final List<String> expired = <String>[];
      final FakeMunicipalityGui gui =
          FakeMunicipalityGui(campaigns: <CampaignSummary>[_with(1, 'OPEN')])
            ..cancelError = const ApiException(
              ApiClient.unauthorizedCode,
              'Autenticazione richiesta',
            );
      await pumpView(
        tester,
        MunicipalityDashboardView(
          gui: gui,
          onNewCampaign: () {},
          onSessionExpired: expired.add,
        ),
      );
      final int listCalls = gui.listCalls;
      await askCancel(tester, 1);

      await confirm(tester);

      expect(expired, <String>['Autenticazione richiesta']);
      expect(gui.listCalls, listCalls);
    });
  });
}
