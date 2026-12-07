import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/region/municipality_management_view.dart';
import 'package:brightside_webapp/region/region_gui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_region_gui.dart';
import 'municipality_management_test.dart'
    show
        borderOf,
        chooseProvince,
        gold,
        provinceBorder,
        pumpMunicipalities,
        red,
        valueOf;

/// Cicciano in [seedMunicipalities].
const MunicipalitySummary cicciano = MunicipalitySummary(
  id: 1,
  name: 'Cicciano',
  province: 'NA',
  email: 'comune.cicciano@example.com',
);

/// Taps "Modifica" of the municipality [id].
Future<void> openEdit(WidgetTester tester, [int id = 1]) async {
  await tester.ensureVisible(
    find.byKey(MunicipalityManagementView.editKey(id)),
  );
  await tester.tap(find.byKey(MunicipalityManagementView.editKey(id)));
  await tester.pumpAndSettle();
}

/// Taps "Salva modifiche".
Future<void> save(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(MunicipalityManagementView.confirmKey));
  await tester.tap(find.byKey(MunicipalityManagementView.confirmKey));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('RF_GR_1 each municipality has "Modifica" in the column '
      '"Azioni"', (tester) async {
    await pumpMunicipalities(tester, municipalities: seedMunicipalities);

    expect(find.text('Azioni'), findsOneWidget);
    expect(find.byType(Table), findsOneWidget);
    for (final MunicipalitySummary municipality in seedMunicipalities) {
      expect(
        find.byKey(MunicipalityManagementView.editKey(municipality.id)),
        findsOneWidget,
        reason: municipality.name,
      );
    }
    expect(find.text(MunicipalityManagementView.editLabel), findsNWidgets(4));
  });

  testWidgets('RF_GR_1 "Modifica" opens the form filled in with the '
      'municipality', (tester) async {
    await pumpMunicipalities(tester, municipalities: seedMunicipalities);

    await openEdit(tester);

    expect(find.text(MunicipalityManagementView.editFormTitle), findsOneWidget);
    expect(find.text(MunicipalityManagementView.formTitle), findsNothing);
    expect(find.text(MunicipalityManagementView.saveLabel), findsOneWidget);
    expect(find.text(MunicipalityManagementView.confirmLabel), findsNothing);
    expect(valueOf(tester, MunicipalityManagementView.nameKey), 'Cicciano');
    expect(
      valueOf(tester, MunicipalityManagementView.emailKey),
      'comune.cicciano@example.com',
    );
    expect(find.text('Napoli (NA)'), findsOneWidget);
    expect(borderOf(tester, MunicipalityManagementView.nameKey), gold);
    expect(provinceBorder(tester), gold);
  });

  testWidgets('RF_GR_1 "Salva modifiche" sends the changes, shows the '
      'message and reads the list again', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    await openEdit(tester);
    await tester.enterText(
      find.byKey(MunicipalityManagementView.nameKey),
      'Cicciano Nuova',
    );
    await tester.enterText(
      find.byKey(MunicipalityManagementView.emailKey),
      'protocollo.cicciano@pec.it',
    );
    await chooseProvince(tester, 'Salerno (SA)');
    gui.municipalities = [
      for (final MunicipalitySummary municipality in seedMunicipalities)
        municipality.id == 1
            ? const MunicipalitySummary(
                id: 1,
                name: 'Cicciano Nuova',
                province: 'SA',
                email: 'protocollo.cicciano@pec.it',
              )
            : municipality,
    ];

    await save(tester);

    final (int id, MunicipalityData sent) = gui.updated.single;
    expect(id, 1);
    expect(sent.name, 'Cicciano Nuova');
    expect(sent.province, 'SA');
    expect(sent.email, 'protocollo.cicciano@pec.it');
    expect(gui.created, isEmpty);
    expect(find.byType(SnackBar), findsOneWidget);
    expect(find.text('Comune aggiornato con successo'), findsOneWidget);
    expect(gui.listMunicipalitiesCalls, 2);
    expect(find.text(MunicipalityManagementView.title), findsOneWidget);
    expect(find.text('Cicciano Nuova'), findsOneWidget);
    expect(find.text('protocollo.cicciano@pec.it'), findsOneWidget);
  });

  testWidgets('RF_GR_1 a PEC already used is highlighted and the values are '
      'kept', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    gui.updateError = const ApiException(
      'CONFLICT',
      'PEC già registrata nel sistema',
      ['email'],
    );
    await openEdit(tester);
    await tester.enterText(
      find.byKey(MunicipalityManagementView.emailKey),
      'giulia@example.com',
    );

    await save(tester);

    expect(find.text(MunicipalityManagementView.warningTitle), findsOneWidget);
    expect(find.text('PEC già registrata nel sistema'), findsOneWidget);
    expect(borderOf(tester, MunicipalityManagementView.emailKey), red);
    expect(borderOf(tester, MunicipalityManagementView.nameKey), gold);
    expect(
      valueOf(tester, MunicipalityManagementView.emailKey),
      'giulia@example.com',
    );
    expect(find.text(MunicipalityManagementView.editFormTitle), findsOneWidget);
    expect(gui.listMunicipalitiesCalls, 1);
  });

  testWidgets('RF_GR_1 a duplicate municipality highlights Nome and '
      'Provincia', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    gui.updateError = const ApiException(
      'CONFLICT',
      'Comune già registrato nel sistema',
      ['name', 'province'],
    );
    await openEdit(tester);
    await tester.enterText(
      find.byKey(MunicipalityManagementView.nameKey),
      'Ottaviano',
    );

    await save(tester);

    expect(find.text('Comune già registrato nel sistema'), findsOneWidget);
    expect(borderOf(tester, MunicipalityManagementView.nameKey), red);
    expect(provinceBorder(tester), red);
    expect(borderOf(tester, MunicipalityManagementView.emailKey), gold);
  });

  testWidgets('RF_GR_1 a municipality of another region is reported in the '
      'form', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    gui.updateError = const ApiException(
      'FORBIDDEN',
      'Comune non disponibile per la tua Regione',
    );
    await openEdit(tester);

    await save(tester);

    expect(
      find.text('Comune non disponibile per la tua Regione'),
      findsOneWidget,
    );
    expect(borderOf(tester, MunicipalityManagementView.nameKey), gold);
    expect(borderOf(tester, MunicipalityManagementView.emailKey), gold);
  });

  testWidgets('RF_GR_1 "Annulla" leaves the changes unsaved and '
      '"Registra Comune" then opens an empty form', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    await openEdit(tester);
    await tester.enterText(
      find.byKey(MunicipalityManagementView.nameKey),
      'Cicciano Nuova',
    );

    await tester.tap(find.byKey(MunicipalityManagementView.cancelKey));
    await tester.pumpAndSettle();

    expect(gui.updated, isEmpty);
    expect(find.text('Cicciano'), findsOneWidget);

    await tester.tap(find.byKey(MunicipalityManagementView.newMunicipalityKey));
    await tester.pumpAndSettle();

    expect(find.text(MunicipalityManagementView.formTitle), findsOneWidget);
    expect(find.text(MunicipalityManagementView.confirmLabel), findsOneWidget);
    expect(valueOf(tester, MunicipalityManagementView.nameKey), isEmpty);
    expect(valueOf(tester, MunicipalityManagementView.emailKey), isEmpty);
    expect(find.text(MunicipalityManagementView.provinceHint), findsOneWidget);
  });

  testWidgets('RNF_US_1 while the changes are saved the button shows '
      'progress and a second tap sends nothing', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    gui.pendingUpdate = Completer<void>();
    await openEdit(tester);

    await tester.tap(find.byKey(MunicipalityManagementView.confirmKey));
    await tester.pump();
    await tester.tap(
      find.byKey(MunicipalityManagementView.confirmKey),
      warnIfMissed: false,
    );
    await tester.pump();

    expect(
      find.descendant(
        of: find.byKey(MunicipalityManagementView.confirmKey),
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );
    final FilledButton confirm = tester.widget(
      find.byKey(MunicipalityManagementView.confirmKey),
    );
    final TextField name = tester.widget(
      find.byKey(MunicipalityManagementView.nameKey),
    );
    expect(confirm.onPressed, isNull);
    expect(name.enabled, isFalse);

    gui.pendingUpdate!.complete();
    await tester.pumpAndSettle();

    expect(gui.updated, hasLength(1));
    expect(find.text('Comune aggiornato con successo'), findsOneWidget);
  });

  testWidgets('RF_GU_1 a 401 from "Salva modifiche" opens the login page', (
    tester,
  ) async {
    late LogoutCounter userGui;
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
      userGui: (session) => userGui = LogoutCounter(session),
    );
    gui.updateError = const ApiException(
      ApiClient.unauthorizedCode,
      "Sessione scaduta, effettuare di nuovo l'accesso",
    );
    await openEdit(tester);

    await save(tester);

    expect(userGui.logouts, 1);
    expect(find.byType(LoginView), findsOneWidget);
  });

  testWidgets('RNF_PA_2 on a phone (360 x 740) each municipality is a card '
      'with "Modifica", and the edit form fits the page', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
      size: const Size(360, 740),
    );

    expect(tester.takeException(), isNull);
    expect(find.byType(Table), findsNothing);
    expect(find.text('Cicciano'), findsOneWidget);
    expect(
      find.byKey(MunicipalityManagementView.editKey(cicciano.id)),
      findsOneWidget,
    );

    await openEdit(tester, cicciano.id);
    expect(tester.takeException(), isNull);
    expect(find.text(MunicipalityManagementView.editFormTitle), findsOneWidget);

    await save(tester);

    expect(tester.takeException(), isNull);
    expect(gui.updated.single.$1, cicciano.id);
  });
}
