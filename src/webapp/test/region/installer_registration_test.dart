import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/region/installer_management_view.dart';
import 'package:brightside_webapp/region/installer_registration_form_view.dart';
import 'package:brightside_webapp/region/region_gui.dart';
import 'package:brightside_webapp/region/registration_outcome_view.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/fake_municipality_gui.dart';
import 'fake_region_gui.dart';

/// Pumps the web app of the Regione Campania on "Gestione Installatori", in
/// a window of [size].
Future<FakeRegionGui> pumpInstallers(
  WidgetTester tester, {
  List<InstallerSummary>? installers,
  Size size = const Size(1440, 900),
  UserGUI Function(Session session)? userGui,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final FakeRegionGui gui = FakeRegionGui(installers: installers);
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
  final Finder menu = find.byKey(
    ValueKey<String>('menu-${Routes.installers.path}'),
  );
  if (menu.evaluate().isEmpty) {
    // Narrow window: the menu is in the drawer.
    await tester.tap(find.byIcon(Icons.menu));
    await tester.pumpAndSettle();
  }
  await tester.tap(menu);
  await tester.pumpAndSettle();
  return gui;
}

/// Opens the form from the list (UC_GR_4, step 1).
Future<void> openForm(WidgetTester tester) async {
  await tester.tap(find.byKey(InstallerManagementView.registerKey));
  await tester.pumpAndSettle();
}

/// Valid input of the test frames (test plan C10_TP 9.5.4).
const Map<String, String?> validInput = <String, String?>{
  'companyName': 'SoleSud S.r.l.',
  'vatNumber': '05218790652',
  'certifiedEmail': 'solesud@pec.it',
  'contactPerson': 'Vincenzo Esposito',
  'operatingArea': 'Provincia di Salerno',
};

const Map<String, Key> textKeys = <String, Key>{
  'companyName': InstallerRegistrationFormView.companyNameKey,
  'vatNumber': InstallerRegistrationFormView.vatNumberKey,
  'certifiedEmail': InstallerRegistrationFormView.certifiedEmailKey,
  'contactPerson': InstallerRegistrationFormView.contactPersonKey,
};

/// Fills in the form with [input]; a null area is not chosen.
Future<void> fillForm(WidgetTester tester, Map<String, String?> input) async {
  for (final MapEntry<String, Key> field in textKeys.entries) {
    await tester.ensureVisible(find.byKey(field.value));
    await tester.enterText(find.byKey(field.value), input[field.key]!);
  }
  final String? area = input['operatingArea'];
  if (area != null) {
    await tester.ensureVisible(
      find.byKey(InstallerRegistrationFormView.operatingAreaKey),
    );
    await tester.pumpAndSettle();
    await tester.tap(
      find.byKey(InstallerRegistrationFormView.operatingAreaKey),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text(area).last);
    await tester.pumpAndSettle();
  }
}

Future<void> generate(WidgetTester tester) async {
  await tester.ensureVisible(
    find.byKey(InstallerRegistrationFormView.confirmKey),
  );
  await tester.tap(find.byKey(InstallerRegistrationFormView.confirmKey));
  await tester.pumpAndSettle();
}

/// Border colour of the field of the JSON key [field].
Color borderOf(WidgetTester tester, String field) {
  if (field == 'operatingArea') {
    final InputDecorator decorator = tester.widget(
      find.descendant(
        of: find.byKey(InstallerRegistrationFormView.operatingAreaKey),
        matching: find.byType(InputDecorator),
      ),
    );
    return decorator.decoration.enabledBorder!.borderSide.color;
  }
  final TextField text = tester.widget(find.byKey(textKeys[field]!));
  return text.decoration!.enabledBorder!.borderSide.color;
}

/// Text in the field of the JSON key [field], as the user sees it.
String? valueOf(WidgetTester tester, String field) {
  if (field == 'operatingArea') {
    final DropdownButton<String> dropdown = tester.widget(
      find.descendant(
        of: find.byKey(InstallerRegistrationFormView.operatingAreaKey),
        matching: find.byType(DropdownButton<String>),
      ),
    );
    return dropdown.value == null
        ? null
        : OperatingAreas.labelOf(dropdown.value!);
  }
  final TextField text = tester.widget(find.byKey(textKeys[field]!));
  return text.controller!.text;
}

const Color gold = Color(0xFFF4AF25);
const Color red = Color(0xFF941C1C);

/// A frame of flows 4.a or 4.b of the test plan: the input changed from
/// [validInput], and the field and message of the error of the API.
class Frame {
  const Frame(this.id, this.description, this.changes, this.field, this.msg);

  final String id;
  final String description;
  final Map<String, String?> changes;
  final String field;
  final String msg;
}

const List<Frame> fieldFrames = [
  Frame(
    'TC_GR_4_1',
    'empty company name',
    {'companyName': ''},
    'companyName',
    "Inserire il nome dell'azienda",
  ),
  Frame(
    'TC_GR_4_2',
    'company name of 256 characters',
    {'companyName': 'long'},
    'companyName',
    "Il nome dell'azienda può avere al massimo 255 caratteri",
  ),
  Frame(
    'TC_GR_4_3',
    'empty VAT number',
    {'vatNumber': ''},
    'vatNumber',
    'Inserire la Partita IVA',
  ),
  Frame(
    'TC_GR_4_4',
    'VAT number not of 11 digits',
    {'vatNumber': '0521879065A'},
    'vatNumber',
    'La Partita IVA deve avere 11 cifre',
  ),
  Frame(
    'TC_GR_4_5',
    'VAT number already registered',
    {'companyName': 'Vesuviana Impianti S.r.l.', 'vatNumber': '07345120631'},
    'vatNumber',
    'Attenzione: Partita IVA già registrata nel sistema',
  ),
  Frame(
    'TC_GR_4_6',
    'empty PEC',
    {'certifiedEmail': ''},
    'certifiedEmail',
    'Inserire la PEC aziendale',
  ),
  Frame(
    'TC_GR_4_7',
    'PEC without "@"',
    {'certifiedEmail': 'solesud.pec.it'},
    'certifiedEmail',
    'Inserire una PEC aziendale valida, con «@» e dominio',
  ),
  Frame(
    'TC_GR_4_8',
    'empty contact person',
    {'contactPerson': ''},
    'contactPerson',
    'Inserire il referente',
  ),
  Frame(
    'TC_GR_4_9',
    'no operating area',
    {'operatingArea': null},
    'operatingArea',
    "Selezionare l'area operativa",
  ),
];

void main() {
  testWidgets('RF_GR_4 the list shows the installers of the region', (
    tester,
  ) async {
    await pumpInstallers(tester, installers: seedInstallers);

    expect(find.text('MENU REGIONE'), findsOneWidget);
    expect(find.text(InstallerManagementView.title), findsOneWidget);
    for (final String text in [
      'Fotovoltaica Vesuviana S.r.l.',
      '07345120631',
      'vesuviana@pec.example.com',
      'Roberto',
      'Provincia di Napoli',
      'SoleSud S.r.l.',
      'Campania - Tutte le province',
    ]) {
      expect(find.text(text), findsOneWidget, reason: text);
    }
  });

  testWidgets('RF_GR_4 with no installers the list says so', (tester) async {
    await pumpInstallers(tester);

    expect(find.text(InstallerManagementView.emptyMessage), findsOneWidget);
  });

  testWidgets('RF_GR_4 a list error is shown with "Riprova"', (tester) async {
    tester.view.physicalSize = const Size(1440, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final FakeRegionGui gui = FakeRegionGui()
      ..listError = const ApiException(
        'DATABASE_CONNECTION_ERROR',
        'Impossibile connettersi al database, riprovare più tardi',
      );
    await tester.pumpWidget(
      WebApp(
        session: Session(token: 't', role: 'REGION'),
        municipalityGui: FakeMunicipalityGui(),
        regionGui: gui,
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(
      find.byKey(ValueKey<String>('menu-${Routes.installers.path}')),
    );
    await tester.pumpAndSettle();

    expect(
      find.text('Impossibile connettersi al database, riprovare più tardi'),
      findsOneWidget,
    );
    gui.listError = null;
    await tester.tap(find.text('Riprova'));
    await tester.pumpAndSettle();

    expect(find.text(InstallerManagementView.emptyMessage), findsOneWidget);
  });

  testWidgets('RF_GR_4 "Registra installatore" opens the form, with '
      '"Gestione Installatori" still highlighted', (tester) async {
    await pumpInstallers(tester);

    await openForm(tester);

    expect(find.byType(InstallerRegistrationFormView), findsOneWidget);
    expect(find.text(InstallerRegistrationFormView.title), findsOneWidget);
    for (final String label in [
      'Nome Azienda',
      'Partita IVA (11 cifre)',
      'PEC Aziendale',
      'Referente Aziendale',
      'Area Operativa',
    ]) {
      expect(find.text('$label*', findRichText: true), findsOneWidget);
    }
    final ListTile item = tester.widget(
      find.byKey(ValueKey<String>('menu-${Routes.installers.path}')),
    );
    expect(item.selected, isTrue);
  });

  testWidgets('RF_GR_4 the areas are Campania and its five provinces', (
    tester,
  ) async {
    await pumpInstallers(tester);
    await openForm(tester);

    await tester.tap(
      find.byKey(InstallerRegistrationFormView.operatingAreaKey),
    );
    await tester.pumpAndSettle();

    for (final String label in OperatingAreas.labels.values) {
      expect(find.text(label), findsWidgets, reason: label);
    }
    expect(OperatingAreas.labels.keys, [
      'Campania',
      'Avellino',
      'Benevento',
      'Caserta',
      'Napoli',
      'Salerno',
    ]);
  });

  testWidgets('TC_GR_4_11 the credentials are shown ready to copy', (
    tester,
  ) async {
    final List<String> clipboard = <String>[];
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (call) async {
        if (call.method == 'Clipboard.setData') {
          clipboard.add((call.arguments as Map)['text'] as String);
        }
        return null;
      },
    );
    addTearDown(
      () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        null,
      ),
    );
    final FakeRegionGui gui = await pumpInstallers(tester);
    await openForm(tester);
    await fillForm(tester, validInput);

    await generate(tester);

    expect(gui.registered.single.toJson(), {
      'companyName': 'SoleSud S.r.l.',
      'vatNumber': '05218790652',
      'certifiedEmail': 'solesud@pec.it',
      'contactPerson': 'Vincenzo Esposito',
      'operatingArea': 'Salerno',
    });
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
    expect(find.text('Azienda registrata con successo'), findsOneWidget);
    expect(find.text(RegistrationOutcomeView.installerNote), findsOneWidget);
    final SelectableText username = tester.widget(
      find.byKey(RegistrationOutcomeView.usernameKey),
    );
    final SelectableText password = tester.widget(
      find.byKey(RegistrationOutcomeView.passwordKey),
    );
    expect(username.data, 'solesud@pec.it');
    expect(password.data, 'Xk7#pQ2m!aR9');

    await tester.tap(find.byKey(RegistrationOutcomeView.copyUsernameKey));
    await tester.pump();
    expect(find.text(RegistrationOutcomeView.copiedMessage), findsOneWidget);
    await tester.tap(find.byKey(RegistrationOutcomeView.copyPasswordKey));
    await tester.pumpAndSettle();
    expect(clipboard, ['solesud@pec.it', 'Xk7#pQ2m!aR9']);

    await tester.tap(find.byKey(RegistrationOutcomeView.backKey));
    await tester.pumpAndSettle();

    expect(find.byType(InstallerManagementView), findsOneWidget);
    expect(find.text('Xk7#pQ2m!aR9'), findsNothing);
    expect(gui.listCalls, 2);
  });

  for (final Frame frame in fieldFrames) {
    testWidgets('${frame.id} ${frame.description}: the field is highlighted '
        'and the correct data are kept', (tester) async {
      final FakeRegionGui gui = await pumpInstallers(tester);
      gui.registerError = ApiException('INVALID_DATA', frame.msg, [
        frame.field,
      ]);
      await openForm(tester);
      final Map<String, String?> input = {...validInput, ...frame.changes};
      if (frame.id == 'TC_GR_4_2') {
        input['companyName'] = 'S' * 256;
      }
      await fillForm(tester, input);

      await generate(tester);

      expect(gui.registered, hasLength(1));
      expect(find.byKey(InstallerRegistrationFormView.warningKey), findsOne);
      expect(find.text(frame.msg), findsOneWidget);
      expect(find.byType(RegistrationOutcomeView), findsNothing);
      for (final String field in validInput.keys) {
        expect(
          borderOf(tester, field),
          field == frame.field ? red : gold,
          reason: field,
        );
        expect(valueOf(tester, field), input[field], reason: field);
      }
    });
  }

  testWidgets('TC_GR_4_10 the database error is shown and the data are kept '
      'for a new attempt', (tester) async {
    const String message =
        'Impossibile connettersi al database, riprovare più tardi';
    final FakeRegionGui gui = await pumpInstallers(tester);
    gui.registerError = const ApiException(
      'DATABASE_CONNECTION_ERROR',
      message,
    );
    await openForm(tester);
    await fillForm(tester, validInput);

    await generate(tester);

    expect(find.text(message), findsOneWidget);
    expect(find.byType(RegistrationOutcomeView), findsNothing);
    for (final String field in validInput.keys) {
      expect(borderOf(tester, field), gold, reason: field);
      expect(valueOf(tester, field), validInput[field], reason: field);
    }

    gui.registerError = null;
    await generate(tester);

    expect(gui.registered, hasLength(2));
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RF_GR_4 PEC already used is highlighted', (tester) async {
    final FakeRegionGui gui = await pumpInstallers(tester);
    gui.registerError = const ApiException(
      'CONFLICT',
      'PEC aziendale già registrata nel sistema',
      ['certifiedEmail'],
    );
    await openForm(tester);
    await fillForm(tester, validInput);

    await generate(tester);

    expect(
      find.text('PEC aziendale già registrata nel sistema'),
      findsOneWidget,
    );
    expect(borderOf(tester, 'certifiedEmail'), red);
    expect(borderOf(tester, 'vatNumber'), gold);
  });

  testWidgets('RF_GR_4 "Annulla" returns to the list without registering', (
    tester,
  ) async {
    final FakeRegionGui gui = await pumpInstallers(tester);
    await openForm(tester);
    await fillForm(tester, validInput);

    await tester.tap(find.byKey(InstallerRegistrationFormView.cancelKey));
    await tester.pumpAndSettle();

    expect(gui.registered, isEmpty);
    expect(find.byType(InstallerManagementView), findsOneWidget);
  });

  testWidgets('RNF_US_1 while the request runs the button shows progress '
      'and the form is disabled', (tester) async {
    final FakeRegionGui gui = await pumpInstallers(tester);
    gui.pending = Completer<void>();
    await openForm(tester);
    await fillForm(tester, validInput);

    await tester.tap(find.byKey(InstallerRegistrationFormView.confirmKey));
    await tester.pump();

    expect(
      find.descendant(
        of: find.byKey(InstallerRegistrationFormView.confirmKey),
        matching: find.byType(CircularProgressIndicator),
      ),
      findsOneWidget,
    );
    final FilledButton button = tester.widget(
      find.byKey(InstallerRegistrationFormView.confirmKey),
    );
    expect(button.onPressed, isNull);
    final TextField name = tester.widget(
      find.byKey(InstallerRegistrationFormView.companyNameKey),
    );
    expect(name.enabled, isFalse);

    gui.pending!.complete();
    await tester.pumpAndSettle();

    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });

  testWidgets('RF_GU_1 a 401 opens the login page from "Genera Credenziali"', (
    tester,
  ) async {
    late LogoutCounter userGui;
    final FakeRegionGui gui = await pumpInstallers(
      tester,
      userGui: (session) => userGui = LogoutCounter(session),
    );
    gui.registerError = const ApiException(
      ApiClient.unauthorizedCode,
      "Sessione scaduta, effettuare di nuovo l'accesso",
    );
    await openForm(tester);
    await fillForm(tester, validInput);

    await generate(tester);

    expect(userGui.logouts, 1);
    expect(find.byType(LoginView), findsOneWidget);
    expect(
      find.text("Sessione scaduta, effettuare di nuovo l'accesso"),
      findsOneWidget,
    );
  });

  testWidgets('RNF_PA_2 on a phone (360 x 740) the list, the form and the '
      'credentials fit the page', (tester) async {
    await pumpInstallers(
      tester,
      installers: seedInstallers,
      size: const Size(360, 740),
    );
    expect(tester.takeException(), isNull);
    expect(find.text('SoleSud S.r.l.'), findsOneWidget);

    await openForm(tester);
    expect(tester.takeException(), isNull);
    await fillForm(tester, validInput);
    await generate(tester);

    expect(tester.takeException(), isNull);
    expect(find.byType(RegistrationOutcomeView), findsOneWidget);
  });
}
