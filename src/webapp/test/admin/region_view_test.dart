import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/admin/admin_gui.dart';
import 'package:brightside_webapp/admin/region_view.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/region/registration_outcome_view.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/fake_municipality_gui.dart';
import '../region/fake_region_gui.dart' show LogoutCounter;
import 'fake_admin_gui.dart';

const Color gold = Color(0xFFF4AF25);
const Color red = Color(0xFF941C1C);

/// Pumps the web app of the admin, which opens on "Regione", in a window of
/// [size].
Future<FakeAdminGui> pumpRegions(
  WidgetTester tester, {
  List<RegionSummary>? regions,
  ApiException? listError,
  Size size = const Size(1440, 900),
  UserGUI Function(Session session)? userGui,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final FakeAdminGui gui = FakeAdminGui(regions: regions)
    ..listError = listError;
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

/// Opens the form from the list.
Future<void> openForm(WidgetTester tester) async {
  await tester.tap(find.byKey(RegionView.newRegionKey));
  await tester.pumpAndSettle();
}

/// Fills in the form.
Future<void> fillForm(
  WidgetTester tester, {
  String name = 'Regione Lazio',
  String email = 'regione.lazio@example.com',
}) async {
  await tester.enterText(find.byKey(RegionView.nameKey), name);
  await tester.enterText(find.byKey(RegionView.emailKey), email);
}

Future<void> generate(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(RegionView.confirmKey));
  await tester.tap(find.byKey(RegionView.confirmKey));
  await tester.pumpAndSettle();
}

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
  testWidgets('RF_GA_1 the page of the admin lists the regions', (
    tester,
  ) async {
    await pumpRegions(tester, regions: [seedRegion]);

    expect(find.byType(RegionView), findsOneWidget);
    expect(find.text(Routes.region.title), findsWidgets);
    expect(find.text(RegionView.title), findsOneWidget);
    for (final String text in [
      ...RegionView.headers,
      'Regione Campania',
      'regione.campania@example.com',
    ]) {
      expect(find.text(text), findsOneWidget, reason: text);
    }
  });

  testWidgets('RF_GA_1 with no regions the list says so', (tester) async {
    await pumpRegions(tester);

    expect(find.text(RegionView.emptyMessage), findsOneWidget);
  });

  testWidgets('RF_GA_1 a list error is shown with "Riprova"', (tester) async {
    final FakeAdminGui gui = await pumpRegions(
      tester,
      listError: const ApiException(
        'DATABASE_CONNECTION_ERROR',
        'Impossibile connettersi al database, riprovare più tardi',
      ),
    );
    expect(
      find.text('Impossibile connettersi al database, riprovare più tardi'),
      findsOneWidget,
    );

    gui.listError = null;
    gui.regions.add(seedRegion);
    await tester.tap(find.text('Riprova'));
    await tester.pumpAndSettle();

    expect(gui.listCalls, 2);
    expect(find.text('Regione Campania'), findsOneWidget);
  });

  testWidgets('RF_GA_1 creation: the form sends Nome and E-mail and shows '
      'the credentials ready to copy', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester, regions: [seedRegion]);
    await openForm(tester);

    expect(find.text(RegionView.formTitle), findsOneWidget);
    expect(borderOf(tester, RegionView.nameKey), gold);
    expect(borderOf(tester, RegionView.emailKey), gold);
    await fillForm(tester);
    await generate(tester);

    final RegionData sent = gui.created.single;
    expect(sent.name, 'Regione Lazio');
    expect(sent.email, 'regione.lazio@example.com');
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
    expect(find.text(RegionView.outcomeTitle), findsOneWidget);
    expect(find.text('Regione registrata con successo'), findsOneWidget);
    expect(find.text(RegionView.outcomeNote), findsOneWidget);
    final SelectableText username = tester.widget(
      find.byKey(RegistrationOutcomeView.usernameKey),
    );
    final SelectableText password = tester.widget(
      find.byKey(RegistrationOutcomeView.passwordKey),
    );
    expect(username.data, 'regione.lazio@example.com');
    expect(password.data, 'Xk7#pQ2m!aR9');
    expect(find.byKey(RegistrationOutcomeView.copyUsernameKey), findsOneWidget);
    expect(find.byKey(RegistrationOutcomeView.copyPasswordKey), findsOneWidget);
  });

  testWidgets('RF_GA_1 "Torna all\'elenco" reads the list again', (
    tester,
  ) async {
    final FakeAdminGui gui = await pumpRegions(tester, regions: [seedRegion]);
    await openForm(tester);
    await fillForm(tester);
    await generate(tester);
    gui.regions.add(
      const RegionSummary(
        id: 2,
        name: 'Regione Lazio',
        email: 'regione.lazio@example.com',
      ),
    );

    await tester.tap(find.byKey(RegistrationOutcomeView.backKey));
    await tester.pumpAndSettle();

    expect(gui.listCalls, 2);
    expect(find.byType(RegistrationOutcomeView), findsNothing);
    expect(find.text('Regione Lazio'), findsOneWidget);
    // The password is not shown any more.
    expect(find.text('Xk7#pQ2m!aR9'), findsNothing);
  });

  testWidgets('RF_GA_1 a new form after a creation starts empty', (
    tester,
  ) async {
    await pumpRegions(tester);
    await openForm(tester);
    await fillForm(tester);
    await generate(tester);
    await tester.tap(find.byKey(RegistrationOutcomeView.backKey));
    await tester.pumpAndSettle();

    await openForm(tester);

    expect(valueOf(tester, RegionView.nameKey), isEmpty);
    expect(valueOf(tester, RegionView.emailKey), isEmpty);
    expect(find.byKey(RegionView.warningKey), findsNothing);
  });

  testWidgets('RF_GA_1 "Annulla" returns to the list without creating', (
    tester,
  ) async {
    final FakeAdminGui gui = await pumpRegions(tester, regions: [seedRegion]);
    await openForm(tester);
    await fillForm(tester);

    await tester.tap(find.byKey(RegionView.cancelKey));
    await tester.pumpAndSettle();

    expect(gui.created, isEmpty);
    expect(find.text(RegionView.title), findsOneWidget);
    expect(find.text('Regione Campania'), findsOneWidget);
  });

  testWidgets('RF_GA_1 missing field: only that field is highlighted and '
      'the other value is kept', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.createError = const ApiException(
      'INVALID_DATA',
      'Inserire il nome della Regione',
      ['name'],
    );
    await openForm(tester);
    await fillForm(tester, name: '');

    await generate(tester);

    expect(find.byKey(RegionView.warningKey), findsOneWidget);
    expect(find.text(RegionView.warningTitle), findsOneWidget);
    expect(find.text('Inserire il nome della Regione'), findsOneWidget);
    expect(borderOf(tester, RegionView.nameKey), red);
    expect(borderOf(tester, RegionView.emailKey), gold);
    expect(valueOf(tester, RegionView.emailKey), 'regione.lazio@example.com');
    expect(find.byType(RegistrationOutcomeView), findsNothing);
  });

  testWidgets('RF_GA_1 both fields missing: both are highlighted', (
    tester,
  ) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.createError = const ApiException(
      'INVALID_DATA',
      'Compilare tutti i campi obbligatori: nome e indirizzo e-mail valido.',
      ['name', 'email'],
    );
    await openForm(tester);

    await generate(tester);

    expect(
      find.text(
        'Compilare tutti i campi obbligatori: nome e indirizzo e-mail valido.',
      ),
      findsOneWidget,
    );
    expect(borderOf(tester, RegionView.nameKey), red);
    expect(borderOf(tester, RegionView.emailKey), red);
  });

  testWidgets('RF_GA_1 duplicate e-mail: the e-mail is highlighted and the '
      'data are kept', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.createError = const ApiException(
      'CONFLICT',
      'Indirizzo e-mail già registrato',
      ['email'],
    );
    await openForm(tester);
    await fillForm(tester, email: 'regione.campania@example.com');

    await generate(tester);

    expect(find.text('Indirizzo e-mail già registrato'), findsOneWidget);
    expect(borderOf(tester, RegionView.emailKey), red);
    expect(borderOf(tester, RegionView.nameKey), gold);
    expect(valueOf(tester, RegionView.nameKey), 'Regione Lazio');
    expect(
      valueOf(tester, RegionView.emailKey),
      'regione.campania@example.com',
    );
  });

  testWidgets('RF_GA_1 a database error is shown and the data are kept, then '
      'a second try succeeds', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.createError = const ApiException(
      'DATABASE_CONNECTION_ERROR',
      'Impossibile connettersi al database, riprovare più tardi',
    );
    await openForm(tester);
    await fillForm(tester);

    await generate(tester);

    expect(
      find.text('Impossibile connettersi al database, riprovare più tardi'),
      findsOneWidget,
    );
    expect(borderOf(tester, RegionView.nameKey), gold);
    expect(borderOf(tester, RegionView.emailKey), gold);
    expect(valueOf(tester, RegionView.nameKey), 'Regione Lazio');

    gui.createError = null;
    await generate(tester);

    expect(gui.created, hasLength(2));
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RNF_US_1 while the request runs the button shows progress '
      'and the form cannot be changed', (tester) async {
    final FakeAdminGui gui = await pumpRegions(tester);
    gui.pending = Completer<void>();
    await openForm(tester);
    await fillForm(tester);

    await tester.tap(find.byKey(RegionView.confirmKey));
    await tester.pump();

    expect(
      find.descendant(
        of: find.byKey(RegionView.confirmKey),
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );
    final FilledButton confirm = tester.widget(
      find.byKey(RegionView.confirmKey),
    );
    final OutlinedButton cancel = tester.widget(
      find.byKey(RegionView.cancelKey),
    );
    final TextField name = tester.widget(find.byKey(RegionView.nameKey));
    expect(confirm.onPressed, isNull);
    expect(cancel.onPressed, isNull);
    expect(name.enabled, isFalse);

    gui.pending!.complete();
    await tester.pumpAndSettle();

    expect(gui.created, hasLength(1));
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RF_GU_1 a 401 opens the login page from "Genera Credenziali"', (
    tester,
  ) async {
    late LogoutCounter userGui;
    final FakeAdminGui gui = await pumpRegions(
      tester,
      userGui: (session) => userGui = LogoutCounter(session),
    );
    gui.createError = const ApiException(
      ApiClient.unauthorizedCode,
      "Sessione scaduta, effettuare di nuovo l'accesso",
    );
    await openForm(tester);
    await fillForm(tester);

    await generate(tester);

    expect(userGui.logouts, 1);
    expect(find.byType(LoginView), findsOneWidget);
    expect(
      find.text("Sessione scaduta, effettuare di nuovo l'accesso"),
      findsOneWidget,
    );
  });

  testWidgets('RF_GU_1 a 401 on the list opens the login page', (tester) async {
    late LogoutCounter userGui;
    await pumpRegions(
      tester,
      listError: const ApiException(
        ApiClient.unauthorizedCode,
        "Sessione scaduta, effettuare di nuovo l'accesso",
      ),
      userGui: (session) => userGui = LogoutCounter(session),
    );

    expect(userGui.logouts, 1);
    expect(find.byType(LoginView), findsOneWidget);
  });

  testWidgets('RNF_PA_2 on a phone (360 x 740) the list, the form and the '
      'credentials fit the page', (tester) async {
    await pumpRegions(
      tester,
      regions: [seedRegion],
      size: const Size(360, 740),
    );
    expect(tester.takeException(), isNull);
    expect(find.text('Regione Campania'), findsOneWidget);

    await openForm(tester);
    expect(tester.takeException(), isNull);
    await fillForm(tester);
    await generate(tester);

    expect(tester.takeException(), isNull);
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RF_GA_1 with a dark system the page has no overflow and no '
      'subtitle', (tester) async {
    tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
    addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);

    await pumpRegions(tester, regions: [seedRegion]);

    expect(tester.takeException(), isNull);
    expect(find.text(RegionView.title), findsOneWidget);
    expect(find.text(RegionView.subtitle), findsNothing);
  });
}
