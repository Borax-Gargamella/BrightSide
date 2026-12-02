import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/municipality/enrollment_monitoring_view.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:brightside_webapp/shell/app_shell.dart';
import 'package:brightside_webapp/shell/empty_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/fake_municipality_gui.dart';

const roles = ['MUNICIPALITY', 'REGION', 'INSTALLER', 'ADMIN'];

/// A phone held upright, and a narrow browser window.
const sizes = [Size(360, 740), Size(600, 900)];

Future<void> pumpShell(WidgetTester tester, String role, Size size) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(const SizedBox());
  await tester.pumpWidget(
    WebApp(
      session: Session(token: 't', role: role),
      municipalityGui: FakeMunicipalityGui(),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('RNF_PA_2 in a narrow window the menu opens from "☰"', (
    tester,
  ) async {
    for (final Size size in sizes) {
      for (final String role in roles) {
        await pumpShell(tester, role, size);
        final String reason = '$role $size';

        expect(tester.takeException(), isNull, reason: reason);
        expect(find.byKey(AppShell.logoKey), findsOneWidget, reason: reason);
        expect(find.text(LogoutButton.label), findsOneWidget, reason: reason);
        final AppRoute first = Routes.forRole(role).first;
        final Finder item = find.byKey(ValueKey<String>('menu-${first.path}'));
        // The menu is not in the page until "☰" opens it.
        expect(item, findsNothing, reason: reason);

        await tester.tap(find.byKey(AppShell.menuButtonKey));
        await tester.pumpAndSettle();

        expect(find.byType(Drawer), findsOneWidget, reason: reason);
        expect(item, findsOneWidget, reason: reason);
        expect(tester.takeException(), isNull, reason: reason);
      }
    }
  });

  testWidgets('RNF_PA_2 a menu item of the drawer opens its page', (
    tester,
  ) async {
    await pumpShell(tester, 'MUNICIPALITY', sizes.first);
    await tester.tap(find.byKey(AppShell.menuButtonKey));
    await tester.pumpAndSettle();

    await tester.tap(
      find.byKey(ValueKey<String>('menu-${Routes.enrollmentMonitoring.path}')),
    );
    await tester.pumpAndSettle();

    expect(find.byType(Drawer), findsNothing);
    expect(find.byType(EnrollmentMonitoringView), findsOneWidget);
    expect(find.byType(EmptyPage), findsNothing);
    expect(
      find.descendant(
        of: find.byType(AppBar),
        matching: find.text(Routes.enrollmentMonitoring.title),
      ),
      findsOneWidget,
    );
  });

  testWidgets('RNF_PA_2 from 720 px the side menu stays in the card', (
    tester,
  ) async {
    await pumpShell(tester, 'MUNICIPALITY', const Size(720, 600));

    expect(find.byKey(AppShell.menuButtonKey), findsNothing);
    expect(
      find.descendant(
        of: find.byKey(AppShell.cardKey),
        matching: find.byKey(
          ValueKey<String>('menu-${Routes.municipalityDashboard.path}'),
        ),
      ),
      findsOneWidget,
    );
  });
}
