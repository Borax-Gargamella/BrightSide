import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/region/municipality_management_view.dart';
import 'package:brightside_webapp/region/region_gui.dart';
import 'package:brightside_webapp/region/registration_outcome_view.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/fake_municipality_gui.dart';
import 'fake_region_gui.dart';

const Color gold = Color(0xFFF4AF25);
const Color red = Color(0xFF941C1C);

/// Pumps the web app of the region, which opens on "Gestione Comuni", in a
/// window of [size].
Future<FakeRegionGui> pumpMunicipalities(
  WidgetTester tester, {
  List<MunicipalitySummary>? municipalities,
  ApiException? listError,
  Size size = const Size(1440, 900),
  UserGUI Function(Session session)? userGui,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final FakeRegionGui gui = FakeRegionGui()
    ..municipalities = <MunicipalitySummary>[...?municipalities]
    ..listMunicipalitiesError = listError;
  final Session session = Session(token: 't', role: 'REGION');
  await tester.pumpWidget(
    WebApp(
      session: session,
      userGui: userGui?.call(session),
      municipalityGui: FakeMunicipalityGui(),
      regionGui: gui,
    ),
  );
  await tester.pumpAndSettle();
  return gui;
}

/// Opens the form from the list.
Future<void> openForm(WidgetTester tester) async {
  await tester.tap(find.byKey(MunicipalityManagementView.newMunicipalityKey));
  await tester.pumpAndSettle();
}

/// Chooses the province with [label] in the form.
Future<void> chooseProvince(WidgetTester tester, String label) async {
  await tester.ensureVisible(
    find.byKey(MunicipalityManagementView.provinceKey),
  );
  await tester.tap(find.byKey(MunicipalityManagementView.provinceKey));
  await tester.pumpAndSettle();
  await tester.tap(find.text(label).last);
  await tester.pumpAndSettle();
}

/// Fills in the form; no province is chosen when [province] is null.
Future<void> fillForm(
  WidgetTester tester, {
  String name = "Pomigliano d'Arco",
  String? province = 'Napoli (NA)',
  String email = 'comune.pomigliano@pec.it',
}) async {
  await tester.enterText(find.byKey(MunicipalityManagementView.nameKey), name);
  await tester.enterText(
    find.byKey(MunicipalityManagementView.emailKey),
    email,
  );
  if (province != null) {
    await chooseProvince(tester, province);
  }
}

Future<void> generate(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(MunicipalityManagementView.confirmKey));
  await tester.tap(find.byKey(MunicipalityManagementView.confirmKey));
  await tester.pumpAndSettle();
}

/// Border colour of the text field with [key].
Color borderOf(WidgetTester tester, Key key) {
  final TextField text = tester.widget(find.byKey(key));
  return text.decoration!.enabledBorder!.borderSide.color;
}

/// Border colour of the province field.
Color provinceBorder(WidgetTester tester) {
  final InputDecorator decorator = tester.widget(
    find.descendant(
      of: find.byKey(MunicipalityManagementView.provinceKey),
      matching: find.byType(InputDecorator),
    ),
  );
  return decorator.decoration.enabledBorder!.borderSide.color;
}

/// Text in the field with [key].
String valueOf(WidgetTester tester, Key key) {
  final TextField text = tester.widget(find.byKey(key));
  return text.controller!.text;
}

ListTile menuItem(WidgetTester tester, AppRoute route) =>
    tester.widget(find.byKey(ValueKey<String>('menu-${route.path}')));

void main() {
  testWidgets('RF_GR_5 "Gestione Comuni" lists the municipalities of the '
      'region', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );

    expect(find.byType(MunicipalityManagementView), findsOneWidget);
    expect(gui.listMunicipalitiesCalls, 1);
    expect(find.text(MunicipalityManagementView.title), findsOneWidget);
    expect(find.text(MunicipalityManagementView.subtitle), findsOneWidget);
    for (final String text in [
      ...MunicipalityManagementView.headers,
      'Battipaglia',
      'Salerno (SA)',
      'comune.battipaglia@example.com',
      'Cicciano',
      'comune.cicciano@example.com',
      'Nola',
      'Ottaviano',
    ]) {
      expect(find.text(text), findsOneWidget, reason: text);
    }
    expect(find.text('Napoli (NA)'), findsNWidgets(3));
  });

  testWidgets('RF_GR_5 with no municipalities the list says so', (
    tester,
  ) async {
    await pumpMunicipalities(tester);

    expect(find.text(MunicipalityManagementView.emptyMessage), findsOneWidget);
  });

  testWidgets('RF_GR_5 a list error is shown with "Riprova"', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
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

    gui.listMunicipalitiesError = null;
    gui.municipalities = seedMunicipalities;
    await tester.tap(find.text('Riprova'));
    await tester.pumpAndSettle();

    expect(gui.listMunicipalitiesCalls, 2);
    expect(find.text('Cicciano'), findsOneWidget);
  });

  testWidgets('RF_GR_5 "Registra Comune" opens the empty form', (tester) async {
    await pumpMunicipalities(tester, municipalities: seedMunicipalities);

    expect(
      find.text(MunicipalityManagementView.newMunicipalityLabel),
      findsOneWidget,
    );
    await openForm(tester);

    expect(find.text(MunicipalityManagementView.formTitle), findsOneWidget);
    expect(find.text(MunicipalityManagementView.nameHint), findsOneWidget);
    expect(find.text(MunicipalityManagementView.provinceHint), findsOneWidget);
    expect(valueOf(tester, MunicipalityManagementView.nameKey), isEmpty);
    expect(valueOf(tester, MunicipalityManagementView.emailKey), isEmpty);
    expect(borderOf(tester, MunicipalityManagementView.nameKey), gold);
    expect(borderOf(tester, MunicipalityManagementView.emailKey), gold);
    expect(provinceBorder(tester), gold);
    final TextField email = tester.widget(
      find.byKey(MunicipalityManagementView.emailKey),
    );
    expect(email.keyboardType, TextInputType.emailAddress);
  });

  testWidgets('RF_GR_5 the province is one of the five of Campania', (
    tester,
  ) async {
    await pumpMunicipalities(tester);
    await openForm(tester);

    await tester.tap(find.byKey(MunicipalityManagementView.provinceKey));
    await tester.pumpAndSettle();

    final Iterable<DropdownMenuItem<String>> items = tester
        .widgetList<DropdownMenuItem<String>>(
          find.byType(DropdownMenuItem<String>),
        );
    expect(items.map((item) => item.value).toSet(), {
      'AV',
      'BN',
      'CE',
      'NA',
      'SA',
    });
    for (final String label in [
      'Avellino (AV)',
      'Benevento (BN)',
      'Caserta (CE)',
      'Napoli (NA)',
      'Salerno (SA)',
    ]) {
      expect(find.text(label), findsWidgets, reason: label);
    }
  });

  testWidgets('RF_GR_5 creation: the form sends Nome, Provincia and E-mail '
      'PEC and shows the credentials, then "Torna all\'elenco" reads the '
      'list again', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    await openForm(tester);
    await fillForm(tester);

    await generate(tester);

    final MunicipalityData sent = gui.created.single;
    expect(sent.name, "Pomigliano d'Arco");
    expect(sent.province, 'NA');
    expect(sent.email, 'comune.pomigliano@pec.it');
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
    expect(find.text(MunicipalityManagementView.outcomeTitle), findsOneWidget);
    expect(find.text('Comune registrato con successo'), findsOneWidget);
    expect(find.text(MunicipalityManagementView.outcomeNote), findsOneWidget);
    final SelectableText username = tester.widget(
      find.byKey(RegistrationOutcomeView.usernameKey),
    );
    final SelectableText password = tester.widget(
      find.byKey(RegistrationOutcomeView.passwordKey),
    );
    expect(username.data, 'comune.pomigliano@pec.it');
    expect(password.data, 'Mz4!tQ8w#Lp2');

    gui.municipalities = [
      ...seedMunicipalities,
      const MunicipalitySummary(
        id: 5,
        name: "Pomigliano d'Arco",
        province: 'NA',
        email: 'comune.pomigliano@pec.it',
      ),
    ];
    await tester.tap(find.byKey(RegistrationOutcomeView.backKey));
    await tester.pumpAndSettle();

    expect(gui.listMunicipalitiesCalls, 2);
    expect(find.byType(RegistrationOutcomeView), findsNothing);
    expect(find.text("Pomigliano d'Arco"), findsOneWidget);
    expect(find.text('Mz4!tQ8w#Lp2'), findsNothing);
  });

  testWidgets('RF_GR_5 invalid fields get a red border and the message, '
      'the values are kept', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(tester);
    gui.createMunicipalityError = const ApiException(
      'INVALID_DATA',
      'Compilare tutti i campi obbligatori: nome del Comune, provincia e PEC '
          'con «@» e dominio.',
      ['name', 'province', 'email'],
    );
    await openForm(tester);
    await fillForm(tester, name: '', province: null, email: 'comune');

    await generate(tester);

    expect(gui.created.single.province, isNull);
    expect(find.byKey(MunicipalityManagementView.warningKey), findsOneWidget);
    expect(find.text(MunicipalityManagementView.warningTitle), findsOneWidget);
    expect(
      find.text(
        'Compilare tutti i campi obbligatori: nome del Comune, provincia e '
        'PEC con «@» e dominio.',
      ),
      findsOneWidget,
    );
    expect(borderOf(tester, MunicipalityManagementView.nameKey), red);
    expect(borderOf(tester, MunicipalityManagementView.emailKey), red);
    expect(provinceBorder(tester), red);
    expect(valueOf(tester, MunicipalityManagementView.emailKey), 'comune');
    expect(find.byType(RegistrationOutcomeView), findsNothing);
  });

  testWidgets('RF_GR_5 duplicate municipality: shown under "ATTENZIONE!" '
      'with Nome and Provincia highlighted', (tester) async {
    final FakeRegionGui gui = await pumpMunicipalities(tester);
    gui.createMunicipalityError = const ApiException(
      'CONFLICT',
      'Comune già registrato nel sistema',
      ['name', 'province'],
    );
    await openForm(tester);
    await fillForm(tester, name: 'Cicciano');

    await generate(tester);

    expect(find.text(MunicipalityManagementView.warningTitle), findsOneWidget);
    expect(find.text('Comune già registrato nel sistema'), findsOneWidget);
    expect(borderOf(tester, MunicipalityManagementView.nameKey), red);
    expect(provinceBorder(tester), red);
    expect(borderOf(tester, MunicipalityManagementView.emailKey), gold);
    expect(valueOf(tester, MunicipalityManagementView.nameKey), 'Cicciano');
    expect(find.text('Napoli (NA)'), findsOneWidget);
  });

  testWidgets('RF_GR_5 wrong province: only Provincia is highlighted', (
    tester,
  ) async {
    final FakeRegionGui gui = await pumpMunicipalities(tester);
    gui.createMunicipalityError = const ApiException(
      'INVALID_DATA',
      'Selezionare la provincia',
      ['province'],
    );
    await openForm(tester);
    await fillForm(tester, province: null);

    await generate(tester);

    expect(find.text('Selezionare la provincia'), findsWidgets);
    expect(provinceBorder(tester), red);
    expect(borderOf(tester, MunicipalityManagementView.nameKey), gold);
    expect(borderOf(tester, MunicipalityManagementView.emailKey), gold);
  });

  testWidgets('RF_GR_5 PEC already used: the PEC is highlighted', (
    tester,
  ) async {
    final FakeRegionGui gui = await pumpMunicipalities(tester);
    gui.createMunicipalityError = const ApiException(
      'CONFLICT',
      'PEC già registrata nel sistema',
      ['email'],
    );
    await openForm(tester);
    await fillForm(tester, email: 'giulia@example.com');

    await generate(tester);

    expect(find.text('PEC già registrata nel sistema'), findsOneWidget);
    expect(borderOf(tester, MunicipalityManagementView.emailKey), red);
    expect(borderOf(tester, MunicipalityManagementView.nameKey), gold);
  });

  testWidgets('RF_GR_5 (RNF_US_1) while the request runs the button shows '
      'progress, the form cannot be changed and a second tap sends nothing', (
    tester,
  ) async {
    final FakeRegionGui gui = await pumpMunicipalities(tester);
    gui.pendingMunicipality = Completer<void>();
    await openForm(tester);
    await fillForm(tester);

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
    final OutlinedButton cancel = tester.widget(
      find.byKey(MunicipalityManagementView.cancelKey),
    );
    final TextField name = tester.widget(
      find.byKey(MunicipalityManagementView.nameKey),
    );
    final DropdownButton<String> province = tester.widget(
      find.descendant(
        of: find.byKey(MunicipalityManagementView.provinceKey),
        matching: find.byType(DropdownButton<String>),
      ),
    );
    expect(confirm.onPressed, isNull);
    expect(cancel.onPressed, isNull);
    expect(name.enabled, isFalse);
    expect(province.onChanged, isNull);

    gui.pendingMunicipality!.complete();
    await tester.pumpAndSettle();

    expect(gui.created, hasLength(1));
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RF_GR_5 "Annulla" returns to the list without sending', (
    tester,
  ) async {
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
    );
    await openForm(tester);
    await fillForm(tester);

    await tester.tap(find.byKey(MunicipalityManagementView.cancelKey));
    await tester.pumpAndSettle();

    expect(gui.created, isEmpty);
    expect(find.text(MunicipalityManagementView.title), findsOneWidget);
    expect(find.text('Cicciano'), findsOneWidget);
  });

  testWidgets('RF_GR_5 a 401 opens the login page with its message', (
    tester,
  ) async {
    late LogoutCounter userGui;
    final FakeRegionGui gui = await pumpMunicipalities(
      tester,
      userGui: (session) => userGui = LogoutCounter(session),
    );
    gui.createMunicipalityError = const ApiException(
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

  testWidgets('RF_GR_5 a 401 on the list opens the login page', (tester) async {
    late LogoutCounter userGui;
    await pumpMunicipalities(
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

  testWidgets('RF_GR_5 on a phone (360 x 740) the list, the form and the '
      'credentials fit the page', (tester) async {
    await pumpMunicipalities(
      tester,
      municipalities: seedMunicipalities,
      size: const Size(360, 740),
    );
    expect(tester.takeException(), isNull);
    expect(find.text('Battipaglia'), findsOneWidget);

    await openForm(tester);
    expect(tester.takeException(), isNull);
    await fillForm(tester);
    await generate(tester);

    expect(tester.takeException(), isNull);
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RF_GR_5 "Gestione Comuni" stays highlighted on the form and '
      'on the credentials', (tester) async {
    await pumpMunicipalities(tester);
    expect(menuItem(tester, Routes.municipalities).selected, isTrue);

    await openForm(tester);
    expect(menuItem(tester, Routes.municipalities).selected, isTrue);
    expect(menuItem(tester, Routes.installers).selected, isFalse);

    await fillForm(tester);
    await generate(tester);
    expect(menuItem(tester, Routes.municipalities).selected, isTrue);
  });

  testWidgets('RF_GR_5 with a dark system the page has no overflow and no '
      'subtitle', (tester) async {
    tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
    addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);

    await pumpMunicipalities(tester, municipalities: seedMunicipalities);

    expect(tester.takeException(), isNull);
    expect(find.text(MunicipalityManagementView.title), findsOneWidget);
    expect(find.text(MunicipalityManagementView.subtitle), findsNothing);
  });
}
