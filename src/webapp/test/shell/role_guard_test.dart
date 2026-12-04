import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:brightside_webapp/region/installer_management_view.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:brightside_webapp/shell/app_shell.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/fake_municipality_gui.dart';
import '../region/fake_region_gui.dart';

const String expiredMessage = "Sessione scaduta, effettuare di nuovo l'accesso";

/// Pumps [app] in a window of 1440×900.
Future<void> pumpApp(WidgetTester tester, WebApp app) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(app);
  await tester.pumpAndSettle();
}

/// Opens [path] with the navigator of the web app, as the address bar does.
Future<void> open(WidgetTester tester, String path) async {
  tester
      .state<NavigatorState>(find.byType(Navigator).first)
      .pushNamedAndRemoveUntil(path, (_) => false);
  await tester.pumpAndSettle();
}

/// [MunicipalityGUI] on the [ApiClient] of the web app whose campaign list
/// fails with a 403 of [message], as [ApiClient] does: the listener of the
/// client gets the error first, then the page (the order is tested in
/// `brightside_core`, api_client_error_listener_test.dart).
class _ForbiddenGui extends MunicipalityGUI {
  _ForbiddenGui(super.api, this.message);

  final String message;

  @override
  Future<List<CampaignSummary>> listCampaigns() async {
    // The answer arrives after the request, as with [ApiClient]: never while
    // the page is being built.
    await Future<void>.delayed(Duration.zero);
    final ApiException error = ApiException(ApiClient.forbiddenCode, message);
    api.onError?.call(error);
    throw error;
  }
}

/// Pumps the web app of a municipality whose campaign list gets a 403 of
/// [message]; returns the session.
Future<Session> pumpForbidden(WidgetTester tester, String message) async {
  final Session session = Session(token: 't', role: 'MUNICIPALITY');
  final LogoutCounter userGui = LogoutCounter(session);
  await pumpApp(
    tester,
    WebApp(
      session: session,
      userGui: userGui,
      municipalityGui: _ForbiddenGui(userGui.api, message),
    ),
  );
  return session;
}

Finder snackBarText(String text) =>
    find.descendant(of: find.byType(SnackBar), matching: find.text(text));

void main() {
  testWidgets(
    'RNF_AF_2 a MUNICIPALITY session opening a REGION page gets the login page',
    (tester) async {
      final Session session = Session(token: 't', role: 'MUNICIPALITY');
      final FakeRegionGui regionGui = FakeRegionGui();
      await pumpApp(
        tester,
        WebApp(
          session: session,
          userGui: LogoutCounter(session),
          municipalityGui: FakeMunicipalityGui(),
          regionGui: regionGui,
        ),
      );
      expect(find.byType(AppShell), findsOneWidget);

      for (final AppRoute page in Routes.pagesFor('REGION')) {
        await open(tester, page.path);

        expect(find.byType(LoginView), findsOneWidget, reason: page.path);
        expect(find.byType(AppShell), findsNothing, reason: page.path);
      }
      expect(find.byType(InstallerManagementView), findsNothing);
      expect(regionGui.listCalls, 0);
      // The guard does not log out.
      expect(session.isLoggedIn, isTrue);
      expect(session.role, 'MUNICIPALITY');

      // The pages of the role still open.
      await open(tester, Routes.municipalityDashboard.path);
      expect(find.byType(AppShell), findsOneWidget);
    },
  );

  testWidgets(
    'RNF_AF_2 an expired session goes back to the login page with its message',
    (tester) async {
      final Session session = Session(token: 't', role: 'MUNICIPALITY');
      final LogoutCounter userGui = LogoutCounter(session);
      final FakeMunicipalityGui municipalityGui = FakeMunicipalityGui()
        ..listError = const ApiException('UNAUTHORIZED', expiredMessage);
      await pumpApp(
        tester,
        WebApp(
          session: session,
          userGui: userGui,
          municipalityGui: municipalityGui,
        ),
      );

      expect(userGui.logouts, 1);
      expect(session.isLoggedIn, isFalse);
      expect(snackBarText(expiredMessage), findsOneWidget);
      expect(find.byType(LoginView), findsOneWidget);
      expect(find.byType(AppShell), findsNothing);
      expect(
        tester.state<NavigatorState>(find.byType(Navigator).first).canPop(),
        isFalse,
      );
    },
  );

  testWidgets('RNF_AF_2 without a session every page opens the login page', (
    tester,
  ) async {
    final Session session = Session();
    await pumpApp(
      tester,
      WebApp(
        session: session,
        userGui: LogoutCounter(session),
        municipalityGui: FakeMunicipalityGui(),
        regionGui: FakeRegionGui(),
      ),
    );
    expect(find.byType(LoginView), findsOneWidget);

    for (final String role in Routes.allowedRoles) {
      for (final AppRoute page in Routes.pagesFor(role)) {
        await open(tester, page.path);

        expect(find.byType(LoginView), findsOneWidget, reason: page.path);
        expect(find.byType(AppShell), findsNothing, reason: page.path);
      }
    }
  });

  testWidgets(
    'RNF_AF_2 a forbidden operation shows "Operazione non consentita"',
    (tester) async {
      final Session session = await pumpForbidden(
        tester,
        Routes.forbiddenMessage,
      );

      expect(snackBarText('Operazione non consentita'), findsOneWidget);
      // The page shows the error in its own place too: the message inline and
      // once more in the SnackBar.
      expect(
        find.descendant(
          of: find.byType(ErrorMessage),
          matching: find.text('Operazione non consentita'),
        ),
        findsOneWidget,
      );
      expect(find.text('Operazione non consentita'), findsNWidgets(2));
      final SnackBar snackBar = tester.widget(find.byType(SnackBar));
      expect(
        snackBar.backgroundColor,
        Theme.of(tester.element(find.byType(AppShell))).colorScheme.error,
      );
      // A 403 does not end the session.
      expect(session.isLoggedIn, isTrue);
      expect(find.byType(AppShell), findsOneWidget);
    },
  );

  testWidgets('RNF_AF_2 a 403 on a GUI with its own client shows '
      '"Operazione non consentita"', (tester) async {
    final Session session = Session(token: 't', role: 'MUNICIPALITY');
    await pumpApp(
      tester,
      WebApp(
        session: session,
        userGui: LogoutCounter(session),
        // A client that is not userGui.api: the web app must listen to it
        // too.
        municipalityGui: _ForbiddenGui(
          ApiClient(baseUrl: 'http://other.test'),
          Routes.forbiddenMessage,
        ),
      ),
    );

    expect(snackBarText('Operazione non consentita'), findsOneWidget);
    expect(session.isLoggedIn, isTrue);
  });

  testWidgets(
    'RNF_AF_2 an ownership 403 does not add "Operazione non consentita"',
    (tester) async {
      const String ownMessage = 'Campagna non disponibile per il tuo Comune';
      final Session session = await pumpForbidden(tester, ownMessage);

      expect(find.text(ownMessage), findsOneWidget);
      expect(find.text('Operazione non consentita'), findsNothing);
      expect(find.byType(SnackBar), findsNothing);
      expect(session.isLoggedIn, isTrue);
    },
  );
}
