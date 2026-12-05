/// Root widget of the web app.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'admin/admin_gui.dart';
import 'installer/installer_gui.dart';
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
  /// the API at [apiBaseUrl] when not given, and [municipalityGui],
  /// [regionGui], [installerGui] and [adminGui] use the same client, with the
  /// token of the session.
  ///
  /// A 403 of another role on any call is shown once, by
  /// [Routes.onApiError] (RNF_AF_2): the web app takes over `api.onError` of
  /// [userGui] and of every other GUI, which may have a client of its own,
  /// so any listener set before is replaced.
  WebApp({
    required this.session,
    UserGUI? userGui,
    MunicipalityGUI? municipalityGui,
    RegionGUI? regionGui,
    InstallerGUI? installerGui,
    AdminGUI? adminGui,
    super.key,
  }) : userGui = userGui ?? UserGUI(ApiClient(baseUrl: apiBaseUrl), session) {
    this.municipalityGui = municipalityGui ?? MunicipalityGUI(this.userGui.api);
    this.regionGui = regionGui ?? RegionGUI(this.userGui.api);
    this.installerGui = installerGui ?? InstallerGUI(this.userGui.api);
    this.adminGui = adminGui ?? AdminGUI(this.userGui.api);
    void showError(ApiException error) =>
        Routes.onApiError(session, navigatorKey, error);
    // One listener on every client: the GUIs given from outside may not share
    // userGui.api.
    for (final ApiClient api in {
      this.userGui.api,
      this.municipalityGui.api,
      this.regionGui.api,
      this.installerGui.api,
      this.adminGui.api,
    }) {
      api.onError = showError;
    }
  }

  /// Navigator of the web app, whose context shows the errors of
  /// [Routes.onApiError].
  final GlobalKey<NavigatorState> navigatorKey = GlobalKey<NavigatorState>();

  /// Session of the logged-in user.
  final Session session;

  /// Login and logout of the user (RF_GU_1, RF_GU_4).
  final UserGUI userGui;

  /// Calls of the Municipality Management subsystem (UC_GCO_1).
  late final MunicipalityGUI municipalityGui;

  /// Calls of the Region Management subsystem (UC_GR_4).
  late final RegionGUI regionGui;

  /// Calls of the Installer Management subsystem (UC_GI_1).
  late final InstallerGUI installerGui;

  /// Calls of the Admin Management subsystem (RF_GA_1).
  late final AdminGUI adminGui;

  @override
  Widget build(BuildContext context) {
    final first = Routes.forRole(session.role).firstOrNull;
    return MaterialApp(
      navigatorKey: navigatorKey,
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
          installerGui,
          adminGui,
        ),
      ],
      onGenerateRoute: (settings) => Routes.onGenerateRoute(
        settings,
        session,
        userGui,
        municipalityGui,
        regionGui,
        installerGui,
        adminGui,
      ),
    );
  }
}
