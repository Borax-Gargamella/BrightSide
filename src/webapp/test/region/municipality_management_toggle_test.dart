import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/region/municipality_management_view.dart';
import 'package:brightside_webapp/region/region_gui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_region_gui.dart';
import 'municipality_management_test.dart' show pumpMunicipalities;

/// Id of Ottaviano in [seedMunicipalities].
const int ottavianoId = 2;

/// Id of Cicciano in [seedMunicipalities].
const int ciccianoId = 1;

/// [seedMunicipalities] with Ottaviano disabled.
const List<MunicipalitySummary> withOttavianoDisabled = [
  MunicipalitySummary(
    id: 4,
    name: 'Battipaglia',
    province: 'SA',
    email: 'comune.battipaglia@example.com',
  ),
  MunicipalitySummary(
    id: 1,
    name: 'Cicciano',
    province: 'NA',
    email: 'comune.cicciano@example.com',
  ),
  MunicipalitySummary(
    id: 3,
    name: 'Nola',
    province: 'NA',
    email: 'comune.nola@example.com',
  ),
  MunicipalitySummary(
    id: 2,
    name: 'Ottaviano',
    province: 'NA',
    email: 'comune.ottaviano@example.com',
    active: false,
  ),
];

Future<void> tapKey(WidgetTester tester, Key key) async {
  await tester.ensureVisible(find.byKey(key));
  await tester.tap(find.byKey(key));
  await tester.pumpAndSettle();
}

String toggleLabel(WidgetTester tester, int id) {
  final Text label = tester.widget(
    find.descendant(
      of: find.byKey(MunicipalityManagementView.toggleKey(id)),
      matching: find.byType(Text),
    ),
  );
  return label.data!;
}

void main() {
  testWidgets('RF_GR_3 a disabled municipality has the "Disabilitato" badge '
      'and "Riabilita"; the others have "Disabilita"', (tester) async {
    await pumpMunicipalities(tester, municipalities: withOttavianoDisabled);

    expect(find.text(MunicipalityManagementView.disabledBadge), findsOneWidget);
    expect(
      find.byKey(MunicipalityManagementView.disabledBadgeKey(ottavianoId)),
      findsOneWidget,
    );
    expect(toggleLabel(tester, ottavianoId), 'Riabilita');
    for (final int id in [1, 3, 4]) {
      expect(toggleLabel(tester, id), 'Disabilita', reason: '$id');
      expect(
        find.byKey(MunicipalityManagementView.disabledBadgeKey(id)),
        findsNothing,
      );
    }
  });

  testWidgets('RF_GR_3 "Disabilita" asks for a confirmation and "Annulla" '
      'changes nothing', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );

    await tapKey(tester, MunicipalityManagementView.toggleKey(ciccianoId));

    expect(find.byType(AlertDialog), findsOneWidget);
    expect(find.text('Disabilitare il Comune «Cicciano»?'), findsOneWidget);
    expect(
      find.text("Non potrà più effettuare l'accesso; le sue campagne restano."),
      findsOneWidget,
    );

    await tapKey(tester, MunicipalityManagementView.toggleCancelKey);

    expect(find.byType(AlertDialog), findsNothing);
    expect(gui.toggled, isEmpty);
    expect(gui.listMunicipalitiesCalls, 1);
    expect(find.text(MunicipalityManagementView.disabledBadge), findsNothing);
  });

  testWidgets('RF_GR_3 the toggle disables, shows the message and the badge, '
      'then "Riabilita" enables again', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );

    await tapKey(tester, MunicipalityManagementView.toggleKey(ciccianoId));
    await tapKey(tester, MunicipalityManagementView.toggleConfirmKey);

    expect(gui.toggled, [(ciccianoId, false)]);
    expect(gui.listMunicipalitiesCalls, 2);
    expect(find.text('Comune disabilitato'), findsOneWidget);
    expect(
      find.byKey(MunicipalityManagementView.disabledBadgeKey(ciccianoId)),
      findsOneWidget,
    );
    expect(toggleLabel(tester, ciccianoId), 'Riabilita');

    ScaffoldMessenger.of(
      tester.element(find.byType(MunicipalityManagementView)),
    ).removeCurrentSnackBar();
    await tester.pumpAndSettle();
    await tapKey(tester, MunicipalityManagementView.toggleKey(ciccianoId));

    expect(find.text('Riabilitare il Comune «Cicciano»?'), findsOneWidget);
    await tapKey(tester, MunicipalityManagementView.toggleConfirmKey);

    expect(gui.toggled, [(ciccianoId, false), (ciccianoId, true)]);
    expect(gui.listMunicipalitiesCalls, 3);
    expect(find.text('Comune riabilitato'), findsOneWidget);
    expect(find.text(MunicipalityManagementView.disabledBadge), findsNothing);
    expect(toggleLabel(tester, ciccianoId), 'Disabilita');
  });

  testWidgets('RNF_US_1 while the toggle runs the row shows progress and the '
      'buttons are disabled; an error is shown in a SnackBar', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    gui
      ..pendingToggle = Completer<void>()
      ..toggleError = const ApiException(
        'FORBIDDEN',
        'Comune non disponibile per la tua Regione',
      );
    await tapKey(tester, MunicipalityManagementView.toggleKey(ciccianoId));

    await tester.tap(find.byKey(MunicipalityManagementView.toggleConfirmKey));
    await tester.pump();
    await tester.pump();

    final Finder toggle = find.byKey(
      MunicipalityManagementView.toggleKey(ciccianoId),
    );
    expect(
      find.descendant(
        of: toggle,
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );
    final OutlinedButton own = tester.widget(toggle);
    final OutlinedButton otherRow = tester.widget(
      find.byKey(MunicipalityManagementView.toggleKey(ottavianoId)),
    );
    final OutlinedButton edit = tester.widget(
      find.byKey(MunicipalityManagementView.editKey(ciccianoId)),
    );
    expect(own.onPressed, isNull);
    expect(otherRow.onPressed, isNull);
    expect(edit.onPressed, isNull);

    gui.pendingToggle!.complete();
    await tester.pumpAndSettle();

    expect(find.byType(SnackBar), findsOneWidget);
    expect(
      find.text('Comune non disponibile per la tua Regione'),
      findsOneWidget,
    );
    expect(gui.listMunicipalitiesCalls, 2);
    final OutlinedButton after = tester.widget(toggle);
    expect(after.onPressed, isNotNull);
    expect(find.text(MunicipalityManagementView.disabledBadge), findsNothing);
  });

  testWidgets('RF_GU_1 a 401 from "Disabilita" opens the login page', (
    tester,
  ) async {
    late LogoutCounter userGui;
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
      userGui: (session) => userGui = LogoutCounter(session),
    );
    gui.toggleError = const ApiException(
      ApiClient.unauthorizedCode,
      "Sessione scaduta, effettuare di nuovo l'accesso",
    );
    await tapKey(tester, MunicipalityManagementView.toggleKey(ciccianoId));

    await tapKey(tester, MunicipalityManagementView.toggleConfirmKey);

    expect(userGui.logouts, 1);
    expect(find.byType(LoginView), findsOneWidget);
  });

  testWidgets('RNF_PA_2 on a phone (360 x 740) each card has the toggle and '
      'the badge, and the dialog fits the page', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: withOttavianoDisabled,
      size: const Size(360, 740),
    );
    expect(tester.takeException(), isNull);
    expect(find.byType(Table), findsNothing);
    expect(
      find.byKey(MunicipalityManagementView.disabledBadgeKey(ottavianoId)),
      findsOneWidget,
    );

    await tapKey(tester, MunicipalityManagementView.toggleKey(ottavianoId));
    expect(tester.takeException(), isNull);
    await tapKey(tester, MunicipalityManagementView.toggleConfirmKey);

    expect(tester.takeException(), isNull);
    expect(gui.toggled, [(ottavianoId, true)]);
    expect(find.text(MunicipalityManagementView.disabledBadge), findsNothing);
  });
}
