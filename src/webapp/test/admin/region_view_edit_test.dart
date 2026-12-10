import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/admin/admin_gui.dart';
import 'package:brightside_webapp/admin/region_view.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/region/registration_outcome_view.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/fake_municipality_gui.dart';
import '../region/fake_region_gui.dart' show LogoutCounter;
import 'fake_admin_gui.dart';

const Color gold = Color(0xFFF4AF25);
const Color red = Color(0xFF941C1C);

const String sessionExpired = "Sessione scaduta, effettuare di nuovo l'accesso";

/// Pumps the web app of the admin, on "Regione", with the seed region.
Future<FakeAdminGui> pumpRegions(
  WidgetTester tester, {
  Size size = const Size(1440, 900),
  UserGUI Function(Session session)? userGui,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final FakeAdminGui gui = FakeAdminGui(regions: [seedRegion]);
  final Session session = Session(token: 't', role: 'ADMIN');
  await tester.pumpWidget(
    WebApp(
      session: session,
      userGui: userGui?.call(session),
      municipalityGui: FakeMunicipalityGui(),
      adminGui: gui,
    ),
  );
  await tester.pumpAndSettle();
  return gui;
}

Future<void> tapKey(WidgetTester tester, Key key) async {
  await tester.ensureVisible(find.byKey(key));
  await tester.tap(find.byKey(key));
  await tester.pumpAndSettle();
}

Future<void> openEdit(WidgetTester tester) =>
    tapKey(tester, RegionView.editKey(seedRegion.id));

Future<void> openDialog(WidgetTester tester) =>
    tapKey(tester, RegionView.newCredentialsKey(seedRegion.id));

/// Border colour of the field with [key].
Color borderOf(WidgetTester tester, Key key) {
  final TextField text = tester.widget(find.byKey(key));
  return text.decoration!.enabledBorder!.borderSide.color;
}

/// Text in the field with [key].
String valueOf(WidgetTester tester, Key key) {
  final TextField text = tester.widget(find.byKey(key));
  return text.controller!.text;
}

void main() {
  testWidgets('RF_GA_2 each region has "Modifica" and "Nuove credenziali" '
      'under "Azioni"', (tester) async {
    await pumpRegions(tester);

    expect(find.text('Azioni'), findsOneWidget);
    expect(find.byKey(RegionView.editKey(seedRegion.id)), findsOneWidget);
    expect(
      find.byKey(RegionView.newCredentialsKey(seedRegion.id)),
      findsOneWidget,
    );
    expect(find.text(RegionView.editLabel), findsOneWidget);
    expect(find.text(RegionView.newCredentialsLabel), findsOneWidget);
  });

  testWidgets('RF_GA_2 "Modifica" opens the form filled in with the region', (
    tester,
  ) async {
    await pumpRegions(tester);

    await openEdit(tester);

    expect(find.text(RegionView.editFormTitle), findsOneWidget);
    expect(find.text(RegionView.formTitle), findsNothing);
    expect(find.text(RegionView.saveLabel), findsOneWidget);
    expect(find.text(RegionView.confirmLabel), findsNothing);
    expect(valueOf(tester, RegionView.nameKey), 'Regione Campania');
    expect(
      valueOf(tester, RegionView.emailKey),
      'regione.campania@example.com',
    );
  });

  testWidgets('RF_GA_2 "Salva modifiche" sends the changes, shows the '
      'message and reads the list again', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    await openEdit(tester);
    await tester.enterText(
      find.byKey(RegionView.nameKey),
      'Regione Campania - Giunta',
    );
    await tester.enterText(
      find.byKey(RegionView.emailKey),
      'giunta.campania@example.com',
    );

    await tapKey(tester, RegionView.confirmKey);

    final (int id, RegionData sent) = gui.updated.single;
    expect(id, seedRegion.id);
    expect(sent.name, 'Regione Campania - Giunta');
    expect(sent.email, 'giunta.campania@example.com');
    expect(gui.created, isEmpty);
    expect(find.byType(SnackBar), findsOneWidget);
    expect(find.text(fakeUpdatedMessage), findsOneWidget);
    expect(gui.listCalls, 2);
    expect(find.text(RegionView.title), findsOneWidget);
  });

  testWidgets('RF_GA_2 an e-mail of another account is highlighted and the '
      'values are kept', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.updateError = const ApiException(
      'CONFLICT',
      'Indirizzo e-mail già registrato',
      ['email'],
    );
    await openEdit(tester);
    await tester.enterText(
      find.byKey(RegionView.emailKey),
      'admin@example.com',
    );

    await tapKey(tester, RegionView.confirmKey);

    expect(find.byKey(RegionView.warningKey), findsOneWidget);
    expect(find.text('Indirizzo e-mail già registrato'), findsOneWidget);
    expect(borderOf(tester, RegionView.emailKey), red);
    expect(borderOf(tester, RegionView.nameKey), gold);
    expect(valueOf(tester, RegionView.emailKey), 'admin@example.com');
    expect(find.text(RegionView.editFormTitle), findsOneWidget);
  });

  testWidgets('RF_GA_2 a region that no longer exists is reported in the '
      'form', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.updateError = const ApiException('NOT_FOUND', 'Regione non trovata');
    await openEdit(tester);

    await tapKey(tester, RegionView.confirmKey);

    expect(find.text('Regione non trovata'), findsOneWidget);
    expect(borderOf(tester, RegionView.nameKey), gold);
    expect(borderOf(tester, RegionView.emailKey), gold);
  });

  testWidgets('RF_GA_2 "Annulla" leaves the changes unsaved and a new form '
      'starts empty', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    await openEdit(tester);
    await tester.enterText(find.byKey(RegionView.nameKey), 'Altro nome');

    await tapKey(tester, RegionView.cancelKey);

    expect(gui.updated, isEmpty);
    expect(find.text('Regione Campania'), findsOneWidget);

    await tapKey(tester, RegionView.newRegionKey);

    expect(find.text(RegionView.formTitle), findsOneWidget);
    expect(find.text(RegionView.confirmLabel), findsOneWidget);
    expect(valueOf(tester, RegionView.nameKey), isEmpty);
    expect(valueOf(tester, RegionView.emailKey), isEmpty);
  });

  testWidgets('RNF_US_1 while the changes are saved the button shows '
      'progress and the form cannot be changed', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.pending = Completer<void>();
    await openEdit(tester);

    await tester.tap(find.byKey(RegionView.confirmKey));
    await tester.pump();

    expect(
      find.descendant(
        of: find.byKey(RegionView.confirmKey),
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );
    final FilledButton save = tester.widget(find.byKey(RegionView.confirmKey));
    final OutlinedButton cancel = tester.widget(
      find.byKey(RegionView.cancelKey),
    );
    final TextField email = tester.widget(find.byKey(RegionView.emailKey));
    expect(save.onPressed, isNull);
    expect(cancel.onPressed, isNull);
    expect(email.enabled, isFalse);

    gui.pending!.complete();
    await tester.pumpAndSettle();

    expect(gui.updated, hasLength(1));
    expect(find.text(fakeUpdatedMessage), findsOneWidget);
  });

  testWidgets('RF_GU_1 a 401 from "Salva modifiche" opens the login page', (
    tester,
  ) async {
    late LogoutCounter userGui;
    final FakeAdminGui gui = await pumpRegions(
      tester,
      userGui: (session) => userGui = LogoutCounter(session),
    );
    gui.updateError = const ApiException(
      ApiClient.unauthorizedCode,
      sessionExpired,
    );
    await openEdit(tester);

    await tapKey(tester, RegionView.confirmKey);

    expect(userGui.logouts, 1);
    expect(find.byType(LoginView), findsOneWidget);
    expect(find.text(sessionExpired), findsOneWidget);
  });

  testWidgets('RF_GA_2 "Nuove credenziali" asks for a confirmation and '
      '"Annulla" generates nothing', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);

    await openDialog(tester);

    expect(find.byType(AlertDialog), findsOneWidget);
    expect(
      find.text('Generare nuove credenziali per «Regione Campania»?'),
      findsOneWidget,
    );
    expect(find.text(RegionView.newCredentialsConsequence), findsOneWidget);
    expect(find.text(RegionView.generateLabel), findsOneWidget);

    await tapKey(tester, RegionView.generateCancelKey);

    expect(find.byType(AlertDialog), findsNothing);
    expect(gui.regenerated, isEmpty);
    expect(find.byType(RegistrationOutcomeView), findsNothing);
  });

  testWidgets('RF_GA_2 "Genera" shows the new credentials once, then "Torna '
      'all\'elenco" reads the list again', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    await openDialog(tester);

    await tapKey(tester, RegionView.generateKey);

    expect(gui.regenerated, [seedRegion.id]);
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
    expect(find.text(RegionView.newCredentialsTitle), findsOneWidget);
    expect(find.text(RegionView.outcomeTitle), findsNothing);
    expect(find.text(fakeNewCredentials.message), findsOneWidget);
    final SelectableText username = tester.widget(
      find.byKey(RegistrationOutcomeView.usernameKey),
    );
    final SelectableText password = tester.widget(
      find.byKey(RegistrationOutcomeView.passwordKey),
    );
    expect(username.data, 'regione.campania@example.com');
    expect(password.data, 'Nw4!kQ8z#Lp2');

    await tapKey(tester, RegistrationOutcomeView.backKey);

    expect(gui.listCalls, 2);
    expect(find.byType(RegistrationOutcomeView), findsNothing);
    expect(find.text('Nw4!kQ8z#Lp2'), findsNothing);
    expect(find.text('Regione Campania'), findsOneWidget);
  });

  testWidgets('RF_GA_1 after new credentials a created region still gets the '
      'title of the new region', (tester) async {
    await pumpRegions(tester);
    await openDialog(tester);
    await tapKey(tester, RegionView.generateKey);
    await tapKey(tester, RegistrationOutcomeView.backKey);

    await tapKey(tester, RegionView.newRegionKey);
    await tester.enterText(find.byKey(RegionView.nameKey), 'Regione Lazio');
    await tester.enterText(
      find.byKey(RegionView.emailKey),
      'regione.lazio@example.com',
    );
    await tapKey(tester, RegionView.confirmKey);

    expect(find.text(RegionView.outcomeTitle), findsOneWidget);
    expect(find.text(RegionView.newCredentialsTitle), findsNothing);
  });

  testWidgets('RNF_US_1 while the credentials are generated the row shows '
      'progress and its buttons are disabled', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.pending = Completer<void>();
    await openDialog(tester);

    await tester.tap(find.byKey(RegionView.generateKey));
    await tester.pump();
    await tester.pump();

    final Finder newCredentials = find.byKey(
      RegionView.newCredentialsKey(seedRegion.id),
    );
    expect(
      find.descendant(
        of: newCredentials,
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );
    final OutlinedButton edit = tester.widget(
      find.byKey(RegionView.editKey(seedRegion.id)),
    );
    final OutlinedButton regenerate = tester.widget(newCredentials);
    expect(edit.onPressed, isNull);
    expect(regenerate.onPressed, isNull);

    gui.pending!.complete();
    await tester.pumpAndSettle();

    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RF_GA_2 an error while generating is shown in a SnackBar and '
      'the list stays', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.regenerateError = const ApiException(
      'DATABASE_CONNECTION_ERROR',
      'Impossibile connettersi al database, riprovare più tardi',
    );
    await openDialog(tester);

    await tapKey(tester, RegionView.generateKey);

    expect(find.byType(SnackBar), findsOneWidget);
    expect(
      find.text('Impossibile connettersi al database, riprovare più tardi'),
      findsOneWidget,
    );
    expect(find.byType(RegistrationOutcomeView), findsNothing);
    final OutlinedButton regenerate = tester.widget(
      find.byKey(RegionView.newCredentialsKey(seedRegion.id)),
    );
    expect(regenerate.onPressed, isNotNull);
    expect(gui.listCalls, 1);
  });

  testWidgets('RF_GA_2 a region that no longer exists is reported and the '
      'list is read again', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.regenerateError = const ApiException(
      'NOT_FOUND',
      'Regione non trovata',
    );
    await openDialog(tester);
    gui.regions.clear();

    await tapKey(tester, RegionView.generateKey);

    expect(find.text('Regione non trovata'), findsOneWidget);
    expect(gui.listCalls, 2);
    expect(find.text(RegionView.emptyMessage), findsOneWidget);
  });

  testWidgets('RF_GU_1 a 401 from "Nuove credenziali" opens the login page', (
    tester,
  ) async {
    late LogoutCounter userGui;
    final FakeAdminGui gui = await pumpRegions(
      tester,
      userGui: (session) => userGui = LogoutCounter(session),
    );
    gui.regenerateError = const ApiException(
      ApiClient.unauthorizedCode,
      sessionExpired,
    );
    await openDialog(tester);

    await tapKey(tester, RegionView.generateKey);

    expect(userGui.logouts, 1);
    expect(find.byType(LoginView), findsOneWidget);
    expect(find.text(sessionExpired), findsOneWidget);
  });

  testWidgets('RNF_PA_2 on a phone (360 x 740) the buttons of the rows, the '
      'edit form, the dialog and the new credentials fit the page', (
    tester,
  ) async {
    await pumpRegions(tester, size: const Size(360, 740));
    expect(tester.takeException(), isNull);
    expect(find.text(RegionView.newCredentialsLabel), findsOneWidget);

    await openEdit(tester);
    expect(tester.takeException(), isNull);
    expect(find.text(RegionView.saveLabel), findsOneWidget);
    await tapKey(tester, RegionView.cancelKey);

    await openDialog(tester);
    expect(tester.takeException(), isNull);
    await tapKey(tester, RegionView.generateKey);

    expect(tester.takeException(), isNull);
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });
}
