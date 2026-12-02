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
/// wide enough; below it the menu narrows, so that nothing overflows. Below
/// [compactWidth] (a phone, or a narrow window) the menu leaves the card and
/// opens from the "☰" button of the top bar, and the margins get smaller.
class AppShell extends StatelessWidget {
  /// Creates the shell for [session], showing the page of [current].
  const AppShell({
    required this.session,
    required this.current,
    this.highlighted,
    this.menuTitle,
    this.page,
    this.onLogout,
    super.key,
  });

  /// Session of the logged-in user; its role decides the menu items.
  final Session session;

  /// Page shown on the right; null when the role has no pages.
  final AppRoute? current;

  /// Menu item filled with the gold; [current] when null. A page that is not
  /// a menu item highlights the item that opens it.
  final AppRoute? highlighted;

  /// Title above the menu items, e.g. "MENU COMUNE"; none when null.
  final String? menuTitle;

  /// Content of [current]; "In arrivo" ([EmptyPage]) when null.
  final Widget? page;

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

  /// Narrowest window with the side menu inside the card.
  static const double compactWidth = 720;

  /// Key of the "☰" button that opens the menu in a narrow window.
  static const Key menuButtonKey = ValueKey<String>('app-shell-menu-button');

  /// Tooltip of the "☰" button.
  static const String menuTooltip = 'Menu';

  /// Key of the page inside the card, the same in both layouts.
  static const Key _pageKey = ValueKey<String>('app-shell-page');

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
    final bool compact = MediaQuery.sizeOf(context).width < compactWidth;
    final bool hasMenu = items.isNotEmpty;
    final Widget content = current == null
        ? Center(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Text(
                noPagesMessage,
                textAlign: TextAlign.center,
                style: TextStyle(color: colors.textPrimary),
              ),
            ),
          )
        : page ?? const EmptyPage();
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        toolbarHeight: compact ? 72 : topBarHeight,
        // The top zone of the web UI spec has no line under it.
        shape: const Border(),
        titleSpacing: compact ? 4 : 40,
        leading: compact && hasMenu
            ? Builder(
                builder: (context) => IconButton(
                  key: menuButtonKey,
                  tooltip: menuTooltip,
                  icon: const Icon(Icons.menu, color: brightSideAmber),
                  onPressed: () => Scaffold.of(context).openDrawer(),
                ),
              )
            : null,
        title: Row(
          children: [
            Image.asset(
              colors.logoAsset,
              key: logoKey,
              width: compact ? 36 : 54,
              height: compact ? 38 : 56,
              fit: BoxFit.contain,
            ),
            SizedBox(width: compact ? 12 : 27),
            if (current != null)
              Flexible(
                child: Text(
                  current!.title,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    color: colors.textPrimary,
                    fontSize: compact ? 18 : 26,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
          ],
        ),
        actions: [
          if (onLogout != null)
            Padding(
              padding: EdgeInsets.only(right: compact ? 12 : 32),
              child: LogoutButton(onLogout: onLogout!),
            ),
        ],
      ),
      drawer: compact && hasMenu
          ? Drawer(
              child: SafeArea(
                child: _Menu(
                  items: items,
                  current: highlighted ?? current,
                  title: menuTitle,
                  wide: false,
                ),
              ),
            )
          : null,
      body: _body(context, items, cardBorder, divider, content, compact),
    );
  }

  /// The card of the web UI spec: the side menu, a line, the page. When
  /// [compact], the card holds only the page, with smaller margins.
  ///
  /// Both layouts build the same widgets around [content], and the page is
  /// matched by [_pageKey], so that crossing [compactWidth] (a resized window,
  /// a rotated tablet) keeps the state of the page, such as a half-filled form.
  Widget _body(
    BuildContext context,
    List<AppRoute> items,
    Color cardBorder,
    Color divider,
    Widget content,
    bool compact,
  ) {
    return Padding(
      padding: compact
          ? const EdgeInsets.fromLTRB(12, 0, 12, 12)
          : const EdgeInsets.fromLTRB(28, 0, 32, 40),
      child: Container(
        key: cardKey,
        // No fill: the card has the page colour (--surface-card = --bg),
        // and a fill would hide the menu items, painted on the Scaffold.
        decoration: BoxDecoration(
          border: Border.all(color: cardBorder),
          borderRadius: BorderRadius.all(
            Radius.circular(compact ? 20 : cardRadius),
          ),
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
                if (!compact) ...[
                  SizedBox(
                    width: width,
                    child: _Menu(
                      items: items,
                      current: highlighted ?? current,
                      title: menuTitle,
                      wide: width >= menuWidth,
                    ),
                  ),
                  VerticalDivider(width: 1, thickness: 1, color: divider),
                ],
                Expanded(key: _pageKey, child: content),
              ],
            );
          },
        ),
      ),
    );
  }
}

/// Side menu: the active item filled with the gold, the others outlined
/// (web UI spec, shared rules).
class _Menu extends StatelessWidget {
  const _Menu({
    required this.items,
    required this.current,
    required this.title,
    required this.wide,
  });

  final List<AppRoute> items;
  final AppRoute? current;

  /// Title above the items, or null.
  final String? title;

  /// Whether the column has the width of the web UI spec.
  final bool wide;

  @override
  Widget build(BuildContext context) {
    final ColorScheme scheme = Theme.of(context).colorScheme;
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    final int offset = title == null ? 0 : 1;
    return ListView.separated(
      padding: wide
          ? EdgeInsets.fromLTRB(28, title == null ? 66 : 28, 27, 24)
          : const EdgeInsets.fromLTRB(16, 32, 16, 24),
      itemCount: items.length + offset,
      separatorBuilder: (context, index) => const SizedBox(height: 13),
      itemBuilder: (context, index) {
        if (index < offset) {
          // "MENU COMUNE": gold in the dark theme, ink in the light one.
          return Padding(
            padding: const EdgeInsets.only(left: 11),
            child: Text(
              title!,
              style: TextStyle(
                color: dark ? scheme.primary : colors.textPrimary,
                fontSize: wide ? 24 : 18,
                fontWeight: FontWeight.w600,
              ),
            ),
          );
        }
        final AppRoute item = items[index - offset];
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
          // In a narrow window the menu is a drawer: the new page replaces
          // the whole route, drawer included.
          onTap: () => Navigator.of(context).pushReplacementNamed(item.path),
        );
      },
    );
  }
}
