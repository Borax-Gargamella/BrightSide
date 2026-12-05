import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/admin/region_view.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/installer/installer_campaigns_view.dart';
import 'package:brightside_webapp/routes.dart';
import 'package:brightside_webapp/shell/app_shell.dart';
import 'package:brightside_webapp/municipality/enrollment_monitoring_view.dart';
import 'package:brightside_webapp/municipality/municipality_dashboard_view.dart';
import 'package:brightside_webapp/region/installer_management_view.dart';
import 'package:brightside_webapp/region/municipality_management_view.dart';
import 'package:brightside_webapp/shell/empty_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/fake_municipality_gui.dart';

const roles = ['MUNICIPALITY', 'REGION', 'INSTALLER', 'ADMIN'];

/// Pumps the web app logged in as [role] in a window of [size].
Future<void> pumpShell(
  WidgetTester tester,
  String role, {
  Size size = const Size(1440, 810),
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  // A fresh navigator, also when the test pumps the app more than once.
  await tester.pumpWidget(const SizedBox());
  await tester.pumpWidget(
    WebApp(
      session: Session(token: 't', role: role),
      municipalityGui: FakeMunicipalityGui(),
    ),
  );
  await tester.pumpAndSettle();
}

Finder inAppBar(Finder finder) =>
    find.descendant(of: find.byType(AppBar), matching: finder);

ListTile menuItem(WidgetTester tester, AppRoute route) =>
    tester.widget(find.byKey(ValueKey<String>('menu-${route.path}')));

void main() {
  testWidgets('RF_GU_1 after the login the top bar shows the logo and only '
      'the name of the page', (tester) async {
    await pumpShell(tester, 'MUNICIPALITY');

    expect(inAppBar(find.byKey(AppShell.logoKey)), findsOneWidget);
    expect(inAppBar(find.text(Routes.municipalityDashboard.title)), findsOne);
    final Image logo = tester.widget(find.byKey(AppShell.logoKey));
    expect((logo.image as AssetImage).assetName, brightSideLogoAsset);
  });

  testWidgets('RF_GU_1 the menu and the page are in a rounded card', (
    tester,
  ) async {
    await pumpShell(tester, 'REGION');

    final Container card = tester.widget(find.byKey(AppShell.cardKey));
    final BoxDecoration decoration = card.decoration! as BoxDecoration;
    expect(
      decoration.borderRadius,
      const BorderRadius.all(Radius.circular(32)),
    );
    expect(
      (decoration.border! as Border).top.color,
      const Color(0xFF4C4C4C), // --border-card, light
    );
    for (final String title in ['Gestione Comuni', 'Gestione Installatori']) {
      expect(
        find.descendant(
          of: find.byKey(AppShell.cardKey),
          matching: find.text(title),
        ),
        findsOneWidget,
      );
    }
  });

  testWidgets('RF_GU_1 the active menu item is filled with the gold, the '
      'others are outlined', (tester) async {
    await pumpShell(tester, 'MUNICIPALITY');

    final ListTile active = menuItem(tester, Routes.municipalityDashboard);
    expect(active.selected, isTrue);
    expect(active.selectedTileColor, const Color(0xFFF4AF25)); // --accent
    expect(active.selectedColor, const Color(0xFF17171A)); // --text-on-accent

    final ListTile other = menuItem(tester, Routes.enrollmentMonitoring);
    expect(other.selected, isFalse);
    expect(other.textColor, const Color(0xFFF4AF25));
    final RoundedRectangleBorder shape = other.shape! as RoundedRectangleBorder;
    expect(shape.side.color, const Color(0xFFF4AF25));
    expect(shape.side.width, 2);
  });

  // Issue #14: the municipality dashboard has its view (UC_GCO_1); issue #44:
  // so has the monitoring of the enrollments (RF_GCO_4); issue #35: so has
  // the region's "Gestione Installatori" (UC_GR_4); issue #45: so has the
  // installer's "Campagne" (UC_GI_1); issue #36: so has the admin's
  // "Regione" (RF_GA_1); issue #37: so has the region's "Gestione Comuni"
  // (RF_GR_5); every other page still shows "In arrivo". Every page is still
  // opened and checked.
  testWidgets('RF_GU_1 every page shows its view or only "In arrivo"', (
    tester,
  ) async {
    for (final String role in roles) {
      await pumpShell(tester, role);
      for (final AppRoute route in Routes.forRole(role)) {
        await tester.tap(find.byKey(ValueKey<String>('menu-${route.path}')));
        await tester.pumpAndSettle();

        if (route == Routes.municipalityDashboard) {
          expect(find.byType(MunicipalityDashboardView), findsOneWidget);
          expect(find.byType(EmptyPage), findsNothing);
          expect(inAppBar(find.text(route.title)), findsOneWidget);
          continue;
        }
        if (route == Routes.enrollmentMonitoring) {
          expect(find.byType(EnrollmentMonitoringView), findsOneWidget);
          expect(find.byType(EmptyPage), findsNothing);
          expect(inAppBar(find.text(route.title)), findsOneWidget);
          continue;
        }
        if (route == Routes.installers) {
          expect(find.byType(InstallerManagementView), findsOneWidget);
          expect(find.byType(EmptyPage), findsNothing);
          expect(inAppBar(find.text(route.title)), findsOneWidget);
          continue;
        }
        if (route == Routes.municipalities) {
          expect(find.byType(MunicipalityManagementView), findsOneWidget);
          expect(find.byType(EmptyPage), findsNothing);
          expect(inAppBar(find.text(route.title)), findsOneWidget);
          continue;
        }
        if (route == Routes.installerCampaigns) {
          expect(find.byType(InstallerCampaignsView), findsOneWidget);
          expect(find.byType(EmptyPage), findsNothing);
          expect(inAppBar(find.text(route.title)), findsOneWidget);
          continue;
        }
        if (route == Routes.region) {
          expect(find.byType(RegionView), findsOneWidget);
          expect(find.byType(EmptyPage), findsNothing);
          expect(inAppBar(find.text(route.title)), findsOneWidget);
          continue;
        }

        expect(find.byType(EmptyPage), findsOneWidget, reason: route.path);
        expect(find.text(EmptyPage.message), findsOneWidget);
        expect(inAppBar(find.text(route.title)), findsOneWidget);
        // No button on the page: its features have no backend yet.
        expect(
          find.descendant(
            of: find.byType(EmptyPage),
            matching: find.byWidgetPredicate((w) => w is ButtonStyleButton),
          ),
          findsNothing,
        );
      }
    }
  });

  testWidgets('RF_GU_1 the shell fits a small and a large window', (
    tester,
  ) async {
    for (final Size size in [const Size(800, 600), const Size(1440, 810)]) {
      for (final String role in roles) {
        await pumpShell(tester, role, size: size);
        expect(tester.takeException(), isNull, reason: '$role $size');
        expect(find.byType(AppShell), findsOneWidget);
      }
    }
  });

  testWidgets('RF_GU_4 "Esci" stays at the top right in a small window', (
    tester,
  ) async {
    await pumpShell(tester, 'INSTALLER', size: const Size(800, 600));

    final Rect button = tester.getRect(
      find.widgetWithText(OutlinedButton, LogoutButton.label),
    );
    expect(button.right, 800 - 32);
    expect(button.center.dy, lessThan(AppShell.topBarHeight));
  });

  testWidgets('RF_GU_1 with a dark system the shell has the dark logo and '
      'the dark colours', (tester) async {
    tester.platformDispatcher.platformBrightnessTestValue = Brightness.dark;
    addTearDown(tester.platformDispatcher.clearPlatformBrightnessTestValue);
    await pumpShell(tester, 'ADMIN');

    final Image logo = tester.widget(find.byKey(AppShell.logoKey));
    expect((logo.image as AssetImage).assetName, brightSideLogoDarkAsset);
    final Container card = tester.widget(find.byKey(AppShell.cardKey));
    final BoxDecoration decoration = card.decoration! as BoxDecoration;
    expect(
      (decoration.border! as Border).top.color,
      const Color(0xFFB8B8B9), // --border-card, dark
    );
    expect(
      Theme.of(tester.element(find.byType(Scaffold))).scaffoldBackgroundColor,
      const Color(0xFF17171A), // --bg, dark
    );
  });
}
