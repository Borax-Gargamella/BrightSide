/// Issue #47: "Presenta offerta" of the installer (UC_GI_2, RF_GI_2).
///
/// One test per frame of `docs/spec/test/cp_UC_GI_2.md` that the web app
/// shows, on the web app logged in as Fotovoltaica Vesuviana with a mocked
/// [InstallerGUI]; then the change and the withdrawal of the offer.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/installer/installer_gui.dart';
import 'package:brightside_webapp/installer/lot_details_view.dart';
import 'package:brightside_webapp/installer/offer_submission_form_view.dart';
import 'package:brightside_webapp/installer/offer_summary_view.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../region/fake_region_gui.dart' show LogoutCounter;
import 'fake_installer_gui.dart';
import 'installer_campaigns_test.dart' show openLots, pumpCampaigns;

/// The offer of Fotovoltaica Vesuviana for "Lotto 2" in TC_GI_2_3.
const InstallerOffer submittedOffer = InstallerOffer(
  id: 7,
  lotId: 2,
  pricePerKwp: 1500,
  warrantyYears: 12,
  installationDays: 40,
  status: 'SUBMITTED',
);

/// Opens "Dettaglio lotti" of "Ottaviano Solare 2027" and taps "Presenta
/// offerta" of the lot [lotId].
Future<FakeInstallerGui> openOffer(
  WidgetTester tester, {
  FakeInstallerGui? gui,
  int lotId = 2,
  UserGUI Function(Session session)? userGui,
}) async {
  final FakeInstallerGui installerGui = await pumpCampaigns(
    tester,
    gui: gui,
    userGui: userGui,
  );
  await openLots(tester, 'Ottaviano Solare 2027');
  final Finder button = offerButton(lotId);
  await tester.ensureVisible(button);
  await tester.tap(button);
  await tester.pumpAndSettle();
  return installerGui;
}

/// "Presenta offerta" of the card of the lot [lotId].
Finder offerButton(int lotId) => find.descendant(
  of: find.byKey(ValueKey<int>(lotId)),
  matching: find.text(LotDetailsView.offerLabel),
);

/// Types the offer and taps "Avanti" (UC_GI_2, steps 3-4).
Future<void> fillIn(
  WidgetTester tester, {
  String price = '1400',
  String warranty = '10',
  String installation = '30',
}) async {
  final Map<String, Key> keys = OfferSubmissionFormView.fieldKeys;
  await tester.enterText(find.byKey(keys['pricePerKwp']!), price);
  await tester.enterText(find.byKey(keys['warrantyYears']!), warranty);
  await tester.enterText(find.byKey(keys['installationDays']!), installation);
  await tap(tester, OfferSubmissionFormView.nextKey);
}

Future<void> tap(WidgetTester tester, Key key) async {
  await tester.ensureVisible(find.byKey(key));
  await tester.tap(find.byKey(key));
  await tester.pumpAndSettle();
}

/// The error text under the field [field], or null.
String? errorOf(WidgetTester tester, String field) => tester
    .widget<TextField>(find.byKey(OfferSubmissionFormView.fieldKeys[field]!))
    .decoration
    ?.errorText;

void main() {
  testWidgets('RF_GI_2 "Presenta offerta" opens the form with the lot', (
    tester,
  ) async {
    final FakeInstallerGui gui = await openOffer(tester);

    expect(gui.offerCalls, <String>['start 2']);
    expect(find.text(OfferSubmissionFormView.title('Lotto 2')), findsOneWidget);
    expect(find.text('Solo impianto, Impianto + batteria'), findsOneWidget);
    for (final Key key in OfferSubmissionFormView.fieldKeys.values) {
      expect(find.byKey(key), findsOneWidget);
    }
  });

  testWidgets('TC_GI_2_1 deadline passed: the message and no form', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui()
      ..startError = const ApiException('CONFLICT', deadlineMessage);

    await openOffer(tester, gui: gui);

    expect(find.text(deadlineMessage), findsOneWidget);
    expect(find.byKey(OfferSubmissionFormView.nextKey), findsNothing);
  });

  testWidgets('TC_GI_2_2 a lot closed by the municipality has no "Presenta '
      'offerta"', (tester) async {
    await pumpCampaigns(tester);
    await openLots(tester, 'Ottaviano Solare 2027');

    expect(offerButton(3), findsNothing);
    expect(offerButton(1), findsOneWidget);
  });

  testWidgets('TC_GI_2_3 an offer already submitted shows it with "Modifica" '
      'and "Ritira"', (tester) async {
    final FakeInstallerGui gui = FakeInstallerGui();
    gui.offers[2] = submittedOffer;

    await openOffer(tester, gui: gui);

    expect(find.text(alreadySubmittedMessage), findsOneWidget);
    expect(find.text('1.500 €/kWp'), findsOneWidget);
    expect(find.text('12 anni'), findsOneWidget);
    expect(find.text('40 giorni'), findsOneWidget);
    expect(find.text('Presentata'), findsOneWidget);
    expect(find.byKey(OfferSubmissionFormView.editKey), findsOneWidget);
    expect(find.byKey(OfferSubmissionFormView.withdrawKey), findsOneWidget);
    expect(find.byKey(OfferSubmissionFormView.nextKey), findsNothing);
  });

  for (final (
        String frame,
        String price,
        String warranty,
        String days,
        String field,
      )
      in <(String, String, String, String, String)>[
        ('TC_GI_2_4', '', '10', '30', 'pricePerKwp'),
        ('TC_GI_2_5', 'mille', '10', '30', 'pricePerKwp'),
        ('TC_GI_2_6', '0', '10', '30', 'pricePerKwp'),
        ('TC_GI_2_7', '1400', '', '30', 'warrantyYears'),
        ('TC_GI_2_8', '1400', '0', '30', 'warrantyYears'),
        ('TC_GI_2_9', '1400', '10', 'trenta', 'installationDays'),
        ('TC_GI_2_10', '1400', '10', '-5', 'installationDays'),
      ]) {
    testWidgets(
      '$frame invalid data: the field is marked and nothing is sent',
      (tester) async {
        final FakeInstallerGui gui = await openOffer(tester);

        await fillIn(
          tester,
          price: price,
          warranty: warranty,
          installation: days,
        );

        for (final String key in OfferInput.fields) {
          expect(
            errorOf(tester, key),
            key == field ? OfferSubmissionFormView.invalidMessage : isNull,
          );
        }
        expect(find.byKey(OfferSummaryView.confirmKey), findsNothing);
        expect(gui.offerCalls, <String>['start 2']);
      },
    );
  }

  testWidgets('TC_GI_2_11 deadline passed while filling in: the message and '
      'nothing saved', (tester) async {
    final FakeInstallerGui gui = await openOffer(tester);
    await fillIn(tester);
    gui.saveError = const ApiException('CONFLICT', deadlineMessage);

    await tap(tester, OfferSummaryView.confirmKey);

    expect(find.text(deadlineMessage), findsOneWidget);
    expect(gui.offers, isEmpty);
  });

  testWidgets('TC_GI_2_12 "Annulla" on the summary goes back to the lots '
      'without saving', (tester) async {
    final FakeInstallerGui gui = await openOffer(tester);
    await fillIn(tester);
    expect(find.text(OfferSummaryView.title), findsOneWidget);
    expect(find.text(OfferSummaryView.subtitle), findsOneWidget);
    expect(OfferSummaryView.subtitle, contains('modificarla o ritirarla'));
    expect(find.text('1.400 €/kWp'), findsOneWidget);

    await tap(tester, OfferSummaryView.cancelKey);

    expect(gui.offerCalls, <String>['start 2']);
    expect(offerButton(2), findsOneWidget);
    expect(find.text(LotDetailsView.offerSubmittedLabel), findsNothing);
  });

  testWidgets('TC_GI_2_13 save failed: the message, the summary stays', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui()
      ..saveError = const ApiException('PERSISTENCE_ERROR', saveFailedMessage);
    await openOffer(tester, gui: gui);
    await fillIn(tester);

    await tap(tester, OfferSummaryView.confirmKey);

    expect(find.text(saveFailedMessage), findsOneWidget);
    expect(find.byKey(OfferSummaryView.confirmKey), findsOneWidget);
    expect(gui.offers, isEmpty);
  });

  testWidgets('TC_GI_2_14 "Conferma" submits the offer and marks the lot', (
    tester,
  ) async {
    final FakeInstallerGui gui = await openOffer(tester);
    await fillIn(tester, price: '1.400');

    await tap(tester, OfferSummaryView.confirmKey);

    expect(gui.offerCalls, <String>['start 2', 'submit 2']);
    expect(gui.inputs.single.toJson(), <String, Object?>{
      'pricePerKwp': 1400,
      'warrantyYears': 10,
      'installationDays': 30,
    });
    expect(find.text(submittedMessage), findsOneWidget);
    expect(
      find.descendant(
        of: find.byKey(const ValueKey<int>(2)),
        matching: find.text('✓ ${LotDetailsView.offerSubmittedLabel}'),
      ),
      findsOneWidget,
    );
  });

  testWidgets('RF_GI_2 fields refused by the backend are marked in the form', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui()
      ..saveError = const ApiException(
        'INVALID_DATA',
        OfferSubmissionFormView.invalidMessage,
        <String>['warrantyYears'],
      );
    await openOffer(tester, gui: gui);
    await fillIn(tester);

    await tap(tester, OfferSummaryView.confirmKey);

    expect(errorOf(tester, 'warrantyYears'), isNotNull);
    expect(errorOf(tester, 'pricePerKwp'), isNull);
  });

  testWidgets('RF_GI_2 "Modifica" opens the form filled in and changes the '
      'offer', (tester) async {
    final FakeInstallerGui gui = FakeInstallerGui();
    gui.offers[2] = submittedOffer;
    await openOffer(tester, gui: gui);

    await tap(tester, OfferSubmissionFormView.editKey);
    final Map<String, Key> keys = OfferSubmissionFormView.fieldKeys;
    expect(find.widgetWithText(TextField, '1500'), findsOneWidget);
    expect(
      tester
          .widget<TextField>(find.byKey(keys['warrantyYears']!))
          .controller!
          .text,
      '12',
    );
    await tester.enterText(find.byKey(keys['pricePerKwp']!), '1350,5');
    await tap(tester, OfferSubmissionFormView.nextKey);
    await tap(tester, OfferSummaryView.confirmKey);

    expect(gui.offerCalls, <String>['start 2', 'update 2']);
    expect(gui.inputs.single.pricePerKwp, 1350.5);
    expect(find.text(updatedMessage), findsOneWidget);
  });

  testWidgets('RF_GI_2 "Ritira" asks for a confirmation and withdraws the '
      'offer', (tester) async {
    final FakeInstallerGui gui = FakeInstallerGui();
    gui.offers[2] = submittedOffer;
    await openOffer(tester, gui: gui);

    await tap(tester, OfferSubmissionFormView.withdrawKey);
    expect(find.text(OfferSubmissionFormView.withdrawQuestion), findsOneWidget);
    await tester.tap(find.text(OfferSummaryView.cancelLabel).last);
    await tester.pumpAndSettle();
    expect(gui.offerCalls, <String>['start 2']);

    await tap(tester, OfferSubmissionFormView.withdrawKey);
    await tap(tester, OfferSubmissionFormView.withdrawConfirmKey);

    expect(gui.offerCalls, <String>['start 2', 'withdraw 2']);
    expect(gui.offers, isEmpty);
    expect(find.text(withdrawnMessage), findsOneWidget);
    expect(offerButton(2), findsOneWidget);
  });

  testWidgets('RF_GI_2 withdrawing after the deadline shows the message', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui();
    gui.offers[2] = submittedOffer;
    await openOffer(tester, gui: gui);
    gui.saveError = const ApiException('CONFLICT', deadlineMessage);

    await tap(tester, OfferSubmissionFormView.withdrawKey);
    await tap(tester, OfferSubmissionFormView.withdrawConfirmKey);

    expect(find.text(deadlineMessage), findsOneWidget);
    expect(gui.offers, isNotEmpty);
  });

  testWidgets('RF_GI_2 "Torna ai lotti" goes back without saving', (
    tester,
  ) async {
    final FakeInstallerGui gui = await openOffer(tester);

    await tap(tester, OfferSubmissionFormView.backKey);

    expect(offerButton(2), findsOneWidget);
    expect(gui.offerCalls, <String>['start 2']);
  });

  testWidgets('RF_GI_2 an expired session opens the login page', (
    tester,
  ) async {
    final FakeInstallerGui gui = FakeInstallerGui()
      ..startError = const ApiException(
        ApiClient.unauthorizedCode,
        'Sessione scaduta, effettuare di nuovo il login',
      );

    late LogoutCounter userGui;
    await openOffer(
      tester,
      gui: gui,
      userGui: (Session session) => userGui = LogoutCounter(session),
    );

    expect(find.byType(LoginView), findsOneWidget);
    expect(userGui.logouts, 1);
  });
}
