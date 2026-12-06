import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/region/municipality_management_view.dart';
import 'package:brightside_webapp/region/registration_outcome_view.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_region_gui.dart';
import 'municipality_management_test.dart' show pumpMunicipalities;

/// Id of Cicciano in [seedMunicipalities].
const int ciccianoId = 1;

Future<void> tapKey(WidgetTester tester, Key key) async {
  await tester.ensureVisible(find.byKey(key));
  await tester.tap(find.byKey(key));
  await tester.pumpAndSettle();
}

/// Taps "Nuove credenziali" of Cicciano.
Future<void> openDialog(WidgetTester tester) =>
    tapKey(tester, MunicipalityManagementView.newCredentialsKey(ciccianoId));

void main() {
  testWidgets('RF_GR_2 each municipality has "Modifica" and "Nuove '
      'credenziali"', (tester) async {
    await pumpMunicipalities(tester, municipalities: seedMunicipalities);

    for (final municipality in seedMunicipalities) {
      expect(
        find.byKey(
          MunicipalityManagementView.newCredentialsKey(municipality.id),
        ),
        findsOneWidget,
        reason: municipality.name,
      );
    }
    expect(
      find.text(MunicipalityManagementView.newCredentialsLabel),
      findsNWidgets(4),
    );
    expect(find.text(MunicipalityManagementView.editLabel), findsNWidgets(4));
  });

  testWidgets('RF_GR_2 "Nuove credenziali" asks for a confirmation and '
      '"Annulla" generates nothing', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );

    await openDialog(tester);

    expect(find.byType(AlertDialog), findsOneWidget);
    expect(
      find.text('Generare nuove credenziali per «Cicciano»?'),
      findsOneWidget,
    );
    expect(
      find.text('La password attuale non funzionerà più.'),
      findsOneWidget,
    );
    expect(find.text(MunicipalityManagementView.generateLabel), findsOneWidget);

    await tapKey(tester, MunicipalityManagementView.generateCancelKey);

    expect(find.byType(AlertDialog), findsNothing);
    expect(gui.regenerated, isEmpty);
    expect(find.byType(RegistrationOutcomeView), findsNothing);
  });

  testWidgets('RF_GR_2 "Genera" shows the username and the new password '
      'once, then "Torna all\'elenco" reads the list again', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    await openDialog(tester);

    await tapKey(tester, MunicipalityManagementView.generateKey);

    expect(gui.regenerated, [ciccianoId]);
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
    expect(find.text('Nuove credenziali del Comune'), findsOneWidget);
    expect(find.text(MunicipalityManagementView.outcomeTitle), findsNothing);
    expect(find.text('Nuove credenziali generate'), findsOneWidget);
    expect(find.text(MunicipalityManagementView.outcomeNote), findsOneWidget);
    final SelectableText username = tester.widget(
      find.byKey(RegistrationOutcomeView.usernameKey),
    );
    final SelectableText password = tester.widget(
      find.byKey(RegistrationOutcomeView.passwordKey),
    );
    expect(username.data, 'comune.cicciano@example.com');
    expect(password.data, 'Qr7#vN3x!Kb5');

    await tapKey(tester, RegistrationOutcomeView.backKey);

    expect(gui.listMunicipalitiesCalls, 2);
    expect(find.byType(RegistrationOutcomeView), findsNothing);
    expect(find.text('Qr7#vN3x!Kb5'), findsNothing);
    expect(find.text(MunicipalityManagementView.title), findsOneWidget);

    await tapKey(tester, MunicipalityManagementView.newMunicipalityKey);
    await tester.enterText(
      find.byKey(MunicipalityManagementView.nameKey),
      'Pomigliano',
    );
    await tapKey(tester, MunicipalityManagementView.confirmKey);

    expect(find.text(MunicipalityManagementView.outcomeTitle), findsOneWidget);
    expect(find.text('Nuove credenziali del Comune'), findsNothing);
  });

  testWidgets('RNF_US_1 while the credentials are generated the row shows '
      'progress and its buttons are disabled', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    gui.pendingRegenerate = Completer<void>();
    await openDialog(tester);

    await tester.tap(find.byKey(MunicipalityManagementView.generateKey));
    await tester.pump();
    await tester.pump();

    final Finder newCredentials = find.byKey(
      MunicipalityManagementView.newCredentialsKey(ciccianoId),
    );
    expect(
      find.descendant(
        of: newCredentials,
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );
    final OutlinedButton edit = tester.widget(
      find.byKey(MunicipalityManagementView.editKey(ciccianoId)),
    );
    final OutlinedButton regenerate = tester.widget(newCredentials);
    final OutlinedButton otherRow = tester.widget(
      find.byKey(MunicipalityManagementView.newCredentialsKey(2)),
    );
    expect(edit.onPressed, isNull);
    expect(regenerate.onPressed, isNull);
    expect(otherRow.onPressed, isNull);

    gui.pendingRegenerate!.complete();
    await tester.pumpAndSettle();

    expect(gui.regenerated, [ciccianoId]);
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RF_GR_2 an error is shown in a SnackBar; a municipality of '
      'another region reads the list again', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    gui.regenerateError = const ApiException(
      'DATABASE_CONNECTION_ERROR',
      'Impossibile connettersi al database, riprovare più tardi',
    );
    await openDialog(tester);
    await tapKey(tester, MunicipalityManagementView.generateKey);

    expect(find.byType(SnackBar), findsOneWidget);
    expect(
      find.text('Impossibile connettersi al database, riprovare più tardi'),
      findsOneWidget,
    );
    expect(find.byType(RegistrationOutcomeView), findsNothing);
    final OutlinedButton regenerate = tester.widget(
      find.byKey(MunicipalityManagementView.newCredentialsKey(ciccianoId)),
    );
    expect(regenerate.onPressed, isNotNull);
    expect(gui.listMunicipalitiesCalls, 1);

    gui.regenerateError = const ApiException(
      'FORBIDDEN',
      'Comune non disponibile per la tua Regione',
    );
    await openDialog(tester);
    await tapKey(tester, MunicipalityManagementView.generateKey);

    expect(
      find.text('Comune non disponibile per la tua Regione'),
      findsOneWidget,
    );
    expect(gui.listMunicipalitiesCalls, 2);
  });

  testWidgets('RF_GU_1 a 401 from "Nuove credenziali" opens the login page', (
    tester,
  ) async {
    late LogoutCounter userGui;
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
      userGui: (session) => userGui = LogoutCounter(session),
    );
    gui.regenerateError = const ApiException(
      ApiClient.unauthorizedCode,
      "Sessione scaduta, effettuare di nuovo l'accesso",
    );
    await openDialog(tester);

    await tapKey(tester, MunicipalityManagementView.generateKey);

    expect(userGui.logouts, 1);
    expect(find.byType(LoginView), findsOneWidget);
  });

  testWidgets('RNF_PA_2 on a phone (360 x 740) each card has "Nuove '
      'credenziali", and the dialog and the credentials fit the page', (
    tester,
  ) async {
    await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
      size: const Size(360, 740),
    );
    expect(tester.takeException(), isNull);
    expect(find.byType(Table), findsNothing);
    expect(
      find.byKey(MunicipalityManagementView.newCredentialsKey(ciccianoId)),
      findsOneWidget,
    );

    await openDialog(tester);
    expect(tester.takeException(), isNull);
    await tapKey(tester, MunicipalityManagementView.generateKey);

    expect(tester.takeException(), isNull);
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
    expect(find.text('Nuove credenziali del Comune'), findsOneWidget);
  });
}
