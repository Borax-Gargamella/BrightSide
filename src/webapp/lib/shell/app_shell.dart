/// Layout of the web app: side menu on the left, page on the right.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../routes.dart';
import 'empty_page.dart';

/// Shell of the web app, with the menu items of the logged-in user's role.
class AppShell extends StatelessWidget {
  /// Creates the shell for [session], showing the page of [current].
  const AppShell({
    required this.session,
    required this.current,
    this.onLogout,
    super.key,
  });

  /// Session of the logged-in user; its role decides the menu items.
  final Session session;

  /// Page shown on the right; null when the role has no pages.
  final AppRoute? current;

  /// Logs out and leaves the shell; when given, "Esci" is shown at the top
  /// right (web UI spec, shared rules; RF_GU_4).
  final Future<void> Function()? onLogout;

  /// Text shown when the role has no pages in the web app.
  static const noPagesMessage = 'Accesso non disponibile per questo profilo';

  @override
  Widget build(BuildContext context) {
    final items = Routes.forRole(session.role);
    return Scaffold(
      appBar: AppBar(
        title: const Text('BrightSide'),
        automaticallyImplyLeading: false,
        actions: [
          if (onLogout != null)
            Padding(
              padding: const EdgeInsets.only(right: 32),
              child: LogoutButton(onLogout: onLogout!),
            ),
        ],
      ),
      body: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SizedBox(
            width: 240,
            child: Material(
              color: Theme.of(context).colorScheme.surfaceContainer,
              child: ListView(
                children: [
                  for (final item in items)
                    ListTile(
                      title: Text(item.title),
                      selected: item.path == current?.path,
                      onTap: () =>
                          Navigator.of(context).pushReplacementNamed(item.path),
                    ),
                ],
              ),
            ),
          ),
          Expanded(
            child: current == null
                ? const Center(child: Text(noPagesMessage))
                : EmptyPage(title: current!.title),
          ),
        ],
      ),
    );
  }
}
