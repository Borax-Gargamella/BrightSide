import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/app.dart';
import 'package:brightside_webapp/shell/app_shell.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Every menu item of the web app, of all roles.
const allItems = [
  'Dashboard',
  'Nuova campagna',
  'Gestione Comuni',
  'Gestione Installatori',
  'Campagne',
  'Regione',
];

Future<void> pumpWebApp(WidgetTester tester, String? role) async {
  await tester.pumpWidget(
    WebApp(
      session: Session(token: 'test-token', role: role),
    ),
  );
  await tester.pumpAndSettle();
}

/// Checks that the menu shows exactly [expected], and no item of other roles.
void expectMenu(List<String> expected) {
  final menu = find.byType(ListTile);
  expect(menu, findsNWidgets(expected.length));
  for (final item in allItems) {
    expect(
      find.descendant(of: menu, matching: find.text(item)),
      expected.contains(item) ? findsOneWidget : findsNothing,
      reason: item,
    );
  }
}

void main() {
  testWidgets('municipality menu shows Dashboard and Nuova campagna', (
    tester,
  ) async {
    await pumpWebApp(tester, 'municipality');
    expectMenu(['Dashboard', 'Nuova campagna']);
  });

  testWidgets('region menu shows Gestione Comuni and Gestione Installatori', (
    tester,
  ) async {
    await pumpWebApp(tester, 'region');
    expectMenu(['Gestione Comuni', 'Gestione Installatori']);
  });

  testWidgets('installer menu shows Campagne', (tester) async {
    await pumpWebApp(tester, 'installer');
    expectMenu(['Campagne']);
  });

  testWidgets('admin menu shows Regione', (tester) async {
    await pumpWebApp(tester, 'admin');
    expectMenu(['Regione']);
  });

  testWidgets('the first page of the role opens at start', (tester) async {
    await pumpWebApp(tester, 'municipality');
    // Title in the menu and on the page.
    expect(find.text('Dashboard'), findsNWidgets(2));
    expect(find.byType(AppShell, skipOffstage: false), findsOneWidget);
  });

  testWidgets('tapping a menu item opens an empty page with its title', (
    tester,
  ) async {
    await pumpWebApp(tester, 'municipality');
    await tester.tap(find.widgetWithText(ListTile, 'Nuova campagna'));
    await tester.pumpAndSettle();

    expect(find.text('Nuova campagna'), findsNWidgets(2));
    expect(find.text('Dashboard'), findsOneWidget);
    // The page replaces the previous one: no stack of shells.
    expect(find.byType(AppShell, skipOffstage: false), findsOneWidget);
  });

  testWidgets('no role shows an empty menu', (tester) async {
    await pumpWebApp(tester, null);
    expectMenu([]);
    expect(find.text(AppShell.noPagesMessage), findsOneWidget);
  });

  testWidgets('citizen role has no web app pages', (tester) async {
    await pumpWebApp(tester, 'citizen');
    expectMenu([]);
    expect(find.text(AppShell.noPagesMessage), findsOneWidget);
  });
}
