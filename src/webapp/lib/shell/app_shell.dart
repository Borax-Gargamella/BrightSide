/// Layout of the web app: top bar, then a rounded card with the side menu on
/// the left and the page on the right (web UI spec, shared rules).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../routes.dart';
import 'empty_page.dart';

/// Shell of the web app, with the menu items of the logged-in user's role.
///
/// The geometry of the web UI spec (1440 x 810) is kept where the window is
/// wide enough; below it the menu narrows, so that nothing overflows.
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

  /// Key of the logo at the top left.
  static const Key logoKey = ValueKey<String>('app-shell-logo');

  /// Key of the rounded card around the menu and the page.
  static const Key cardKey = ValueKey<String>('app-shell-card');

  /// Height of the top zone (web UI spec: 0-96 px).
  static const double topBarHeight = 96;

  /// Width of the menu column when the window is wide enough.
  static const double menuWidth = 343;

  /// Narrowest menu column, for small windows.
  static const double minMenuWidth = 200;

  /// Corner radius of the card.
  static const double cardRadius = 32;

  @override
  Widget build(BuildContext context) {
    final ThemeData theme = Theme.of(context);
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = theme.brightness == Brightness.dark;
    final Color cardBorder = dark
        ? brightSideDarkCardBorder
        : brightSideCardBorder;
    final Color divider = dark ? brightSideDarkDivider : brightSideDivider;
    final items = Routes.forRole(session.role);
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        toolbarHeight: topBarHeight,
        // The top zone of the web UI spec has no line under it.
        shape: const Border(),
        titleSpacing: 40,
        title: Row(
          children: [
            Image.asset(
              colors.logoAsset,
              key: logoKey,
              width: 54,
              height: 56,
              fit: BoxFit.contain,
            ),
            const SizedBox(width: 27),
            if (current != null)
              Flexible(
                child: Text(
                  current!.title,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    color: colors.textPrimary,
                    fontSize: 26,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
          ],
        ),
        actions: [
          if (onLogout != null)
            Padding(
              padding: const EdgeInsets.only(right: 32),
              child: LogoutButton(onLogout: onLogout!),
            ),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.fromLTRB(28, 0, 32, 40),
        child: Container(
          key: cardKey,
          // No fill: the card has the page colour (--surface-card = --bg),
          // and a fill would hide the menu items, painted on the Scaffold.
          decoration: BoxDecoration(
            border: Border.all(color: cardBorder),
            borderRadius: const BorderRadius.all(Radius.circular(cardRadius)),
          ),
          clipBehavior: Clip.antiAlias,
          child: LayoutBuilder(
            builder: (context, constraints) {
              final double width = (constraints.maxWidth * 0.25).clamp(
                minMenuWidth,
                menuWidth,
              );
              return Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  SizedBox(
                    width: width,
                    child: _Menu(
                      items: items,
                      current: current,
                      wide: width >= menuWidth,
                    ),
                  ),
                  VerticalDivider(width: 1, thickness: 1, color: divider),
                  Expanded(
                    child: current == null
                        ? Center(
                            child: Text(
                              noPagesMessage,
                              textAlign: TextAlign.center,
                              style: TextStyle(color: colors.textPrimary),
                            ),
                          )
                        : const EmptyPage(),
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}

/// Side menu: the active item filled with the gold, the others outlined
/// (web UI spec, shared rules).
class _Menu extends StatelessWidget {
  const _Menu({required this.items, required this.current, required this.wide});

  final List<AppRoute> items;
  final AppRoute? current;

  /// Whether the column has the width of the web UI spec.
  final bool wide;

  @override
  Widget build(BuildContext context) {
    final ColorScheme scheme = Theme.of(context).colorScheme;
    return ListView.separated(
      padding: wide
          ? const EdgeInsets.fromLTRB(28, 66, 27, 24)
          : const EdgeInsets.fromLTRB(16, 32, 16, 24),
      itemCount: items.length,
      separatorBuilder: (context, index) => const SizedBox(height: 13),
      itemBuilder: (context, index) {
        final AppRoute item = items[index];
        final bool selected = item.path == current?.path;
        return ListTile(
          key: ValueKey<String>('menu-${item.path}'),
          title: Text(item.title, maxLines: 1, overflow: TextOverflow.ellipsis),
          titleTextStyle: TextStyle(
            fontSize: wide ? 24 : 18,
            fontWeight: FontWeight.w600,
          ),
          selected: selected,
          selectedTileColor: scheme.primary,
          selectedColor: scheme.onPrimary,
          textColor: scheme.primary,
          minTileHeight: 37,
          minVerticalPadding: 0,
          contentPadding: const EdgeInsets.symmetric(horizontal: 11),
          shape: RoundedRectangleBorder(
            borderRadius: const BorderRadius.all(Radius.circular(12)),
            side: selected
                ? BorderSide.none
                : BorderSide(color: scheme.primary, width: 2),
          ),
          onTap: () => Navigator.of(context).pushReplacementNamed(item.path),
        );
      },
    );
  }
}
