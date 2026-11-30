import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'home_shell.dart';
import 'routes.dart';

/// Address of the REST API. Change it with
/// `--dart-define=API_BASE_URL=http://10.0.2.2:5000` to use a backend running
/// on this computer from the Android emulator.
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'https://brightside-backend-km4k.onrender.com',
);

/// Loads the saved session and starts the app.
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final Session session = Session();
  await session.load();
  runApp(
    BrightSideApp(userGui: UserGUI(ApiClient(baseUrl: apiBaseUrl), session)),
  );
}

/// Root widget of the citizen app.
class BrightSideApp extends StatelessWidget {
  /// Creates the app.
  ///
  /// With [userGui] the app opens the login page when nobody is logged in and
  /// shows the citizen's card, with its exit door, in the profile; without it, it opens the home shell directly
  /// (the widget tests of the shell).
  const BrightSideApp({super.key, this.userGui});

  /// Login and logout of the user (RF_GU_1, RF_GU_4).
  final UserGUI? userGui;

  /// Roles that may use the app.
  static const Set<String> allowedRoles = <String>{'CITIZEN'};

  @override
  Widget build(BuildContext context) {
    final UserGUI? gui = userGui;
    final Map<String, WidgetBuilder> routes = <String, WidgetBuilder>{
      Routes.home: (BuildContext context) =>
          HomeShell(userGui: gui, onLogout: _logout(context)),
      Routes.myProperties: (BuildContext context) => HomeShell(
        initialTab: HomeTab.myProperties,
        userGui: gui,
        onLogout: _logout(context),
      ),
      Routes.campaigns: (BuildContext context) => HomeShell(
        initialTab: HomeTab.campaigns,
        userGui: gui,
        onLogout: _logout(context),
      ),
      Routes.profile: (BuildContext context) => HomeShell(
        initialTab: HomeTab.profile,
        userGui: gui,
        onLogout: _logout(context),
      ),
      if (gui != null) ...<String, WidgetBuilder>{
        Routes.login: (BuildContext context) => LoginView(
          allowedRoles: allowedRoles,
          userGui: gui,
          onLogin: () => _openOnly(context, Routes.home),
        ),
        Routes.goodbye: (BuildContext context) =>
            GoodbyeView(onLogin: () => _openOnly(context, Routes.login)),
      },
    };
    return MaterialApp(
      title: 'BrightSide',
      theme: buildBrightSideTheme(),
      // Dark UI spec; the app follows the system setting.
      darkTheme: buildBrightSideDarkTheme(),
      themeMode: ThemeMode.system,
      // A saved session of another role, such as one left by a login that was
      // stopped before its role check, opens the login page too.
      initialRoute:
          gui == null ||
              (gui.session.isLoggedIn &&
                  allowedRoles.contains(gui.session.role))
          ? Routes.home
          : Routes.login,
      routes: routes,
      // Only the initial page: by default '/login' would also put the home
      // shell ('/') under the login page, and "back" would open it without a
      // login.
      onGenerateInitialRoutes: (String name) => <Route<dynamic>>[
        MaterialPageRoute<void>(
          settings: RouteSettings(name: name),
          builder: routes[name] ?? routes[Routes.home]!,
        ),
      ],
    );
  }

  /// Logs out and opens the "Arrivederci!" page; null without [userGui].
  Future<void> Function()? _logout(BuildContext context) {
    final UserGUI? gui = userGui;
    if (gui == null) {
      return null;
    }
    return () async {
      await gui.logout();
      if (context.mounted) {
        _openOnly(context, Routes.goodbye);
      }
    };
  }

  /// Opens [route] and removes every page below it, so that "back" does not
  /// return to a page of the previous session.
  static void _openOnly(BuildContext context, String route) {
    Navigator.of(context).pushNamedAndRemoveUntil(route, (_) => false);
  }
}
