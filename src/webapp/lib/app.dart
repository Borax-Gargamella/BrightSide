/// Root widget of the web app.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'municipality/municipality_gui.dart';
import 'region/region_gui.dart';
import 'routes.dart';

/// Address of the REST API. Change it with
/// `--dart-define=API_BASE_URL=http://localhost:5000` to use a backend running
/// on this computer.
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'https://brightside-backend-km4k.onrender.com',
);

/// The BrightSide web app for municipalities, installers, regions and admins.
class WebApp extends StatelessWidget {
  /// Creates the web app for [session]; [userGui] logs in and out through
  /// the API at [apiBaseUrl] when not given, and [municipalityGui] and
  /// [regionGui] use the same client, with the token of the session.
  WebApp({
    required this.session,
    UserGUI? userGui,
    MunicipalityGUI? municipalityGui,
    RegionGUI? regionGui,
    super.key,
  }) : userGui = userGui ?? UserGUI(ApiClient(baseUrl: apiBaseUrl), session) {
    this.municipalityGui = municipalityGui ?? MunicipalityGUI(this.userGui.api);
    this.regionGui = regionGui ?? RegionGUI(this.userGui.api);
  }

  /// Session of the logged-in user.
  final Session session;

  /// Login and logout of the user (RF_GU_1, RF_GU_4).
  final UserGUI userGui;

  /// Calls of the Municipality Management subsystem (UC_GCO_1).
  late final MunicipalityGUI municipalityGui;

  /// Calls of the Region Management subsystem (UC_GR_4).
  late final RegionGUI regionGui;

  @override
  Widget build(BuildContext context) {
    final first = Routes.forRole(session.role).firstOrNull;
    return MaterialApp(
      title: 'BrightSide',
      // Colours of the UI specs, as in the app; the web app follows the
      // system setting too.
      theme: buildBrightSideTheme(),
      darkTheme: buildBrightSideDarkTheme(),
      themeMode: ThemeMode.system,
      // Italian texts of the Material widgets, such as the date picker
      // (RNF_US_3); the delegates come with material_ui.
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      supportedLocales: const [Locale('it', 'IT')],
      locale: const Locale('it', 'IT'),
      initialRoute: session.isLoggedIn ? first?.path ?? '/' : Routes.loginPath,
      // One initial route only: the default would also push '/' and
      // '/municipality' before '/municipality/dashboard'.
      onGenerateInitialRoutes: (name) => [
        Routes.onGenerateRoute(
          RouteSettings(name: name),
          session,
          userGui,
          municipalityGui,
          regionGui,
        ),
      ],
      onGenerateRoute: (settings) => Routes.onGenerateRoute(
        settings,
        session,
        userGui,
        municipalityGui,
        regionGui,
      ),
    );
  }
}
