/// Routes of the web app and the menu items of each role.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'shell/app_shell.dart';

/// A page of the web app: its path and the title shown in the menu.
class AppRoute {
  /// Creates a route with [path] and [title].
  const AppRoute(this.path, this.title);

  /// Path used by the navigator, e.g. `/municipality/dashboard`.
  final String path;

  /// Title of the page and of its menu item, in Italian.
  final String title;
}

/// All routes of the web app, grouped by role.
abstract final class Routes {
  /// Municipality: list of its campaigns.
  static const municipalityDashboard = AppRoute(
    '/municipality/dashboard',
    'Dashboard',
  );

  /// Municipality: campaign creation form.
  static const newCampaign = AppRoute(
    '/municipality/new-campaign',
    'Nuova campagna',
  );

  /// Region: management of the municipalities.
  static const municipalities = AppRoute(
    '/region/municipalities',
    'Gestione Comuni',
  );

  /// Region: management of the installers.
  static const installers = AppRoute(
    '/region/installers',
    'Gestione Installatori',
  );

  /// Installer: campaigns of its operating area.
  static const installerCampaigns = AppRoute(
    '/installer/campaigns',
    'Campagne',
  );

  /// Admin: the Region.
  static const region = AppRoute('/admin/region', 'Regione');

  /// Menu items of each role, keyed by the value of [Session.role]: the
  /// names of the `Role` enum in docs/conventions.md (SDD 3.2.2).
  static const Map<String, List<AppRoute>> _byRole = {
    'MUNICIPALITY': [municipalityDashboard, newCampaign],
    'REGION': [municipalities, installers],
    'INSTALLER': [installerCampaigns],
    'ADMIN': [region],
  };

  /// Menu items for [role]; empty when the role has no web app pages.
  static List<AppRoute> forRole(String? role) => _byRole[role] ?? const [];

  /// Builds the page for [settings]: the shell showing the requested route,
  /// or the role's first page when the route is not one of the role's.
  static Route<void> onGenerateRoute(RouteSettings settings, Session session) {
    final items = forRole(session.role);
    final current = items
        .where((item) => item.path == settings.name)
        .firstOrNull;
    return MaterialPageRoute<void>(
      settings: settings,
      builder: (_) =>
          AppShell(session: session, current: current ?? items.firstOrNull),
    );
  }
}
