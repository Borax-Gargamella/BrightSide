/// Root widget of the web app.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'routes.dart';

/// The BrightSide web app for municipalities, installers, regions and admins.
class WebApp extends StatelessWidget {
  /// Creates the web app for [session].
  const WebApp({required this.session, super.key});

  /// Session of the logged-in user.
  final Session session;

  @override
  Widget build(BuildContext context) {
    final first = Routes.forRole(session.role).firstOrNull;
    return MaterialApp(
      title: 'BrightSide',
      initialRoute: first?.path ?? '/',
      // One initial route only: the default would also push '/' and
      // '/municipality' before '/municipality/dashboard'.
      onGenerateInitialRoutes: (name) => [
        Routes.onGenerateRoute(RouteSettings(name: name), session),
      ],
      onGenerateRoute: (settings) => Routes.onGenerateRoute(settings, session),
    );
  }
}
