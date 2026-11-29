import 'package:material_ui/material_ui.dart';

import 'home_shell.dart';
import 'routes.dart';
import 'theme.dart';

void main() {
  runApp(const BrightSideApp());
}

/// Root widget of the citizen app.
class BrightSideApp extends StatelessWidget {
  const BrightSideApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'BrightSide',
      theme: buildBrightSideTheme(),
      // Dark UI spec; the app follows the system setting.
      darkTheme: buildBrightSideDarkTheme(),
      themeMode: ThemeMode.system,
      initialRoute: Routes.home,
      routes: <String, WidgetBuilder>{
        Routes.home: (_) => const HomeShell(),
        Routes.myProperties: (_) =>
            const HomeShell(initialTab: HomeTab.myProperties),
        Routes.campaigns: (_) => const HomeShell(initialTab: HomeTab.campaigns),
        Routes.profile: (_) => const HomeShell(initialTab: HomeTab.profile),
      },
    );
  }
}
