import 'package:material_ui/material_ui.dart';

import 'assistant/assistant_access_button.dart';
import 'citizen/campaigns_view.dart';
import 'citizen/home_view.dart';
import 'citizen/my_properties_view.dart';
import 'theme.dart';
import 'user/profile_view.dart';

/// Tabs of the bottom navigation, in display order (UI spec, pages 4-8).
enum HomeTab {
  home(HomeView.title, HomeView.title, Icons.grid_view_outlined),
  myProperties(
    MyPropertiesView.tabLabel,
    MyPropertiesView.title,
    Icons.home_outlined,
  ),
  campaigns(CampaignsView.title, CampaignsView.title, Icons.wb_sunny_outlined),
  profile(ProfileView.title, ProfileView.title, Icons.person_outline);

  const HomeTab(this.label, this.title, this.icon);

  /// Label of the tab.
  final String label;

  /// Title of the tab's page in the app bar.
  final String title;

  /// Outline icon of the tab, the same in the light and the dark theme.
  final IconData icon;
}

/// Main screen of the citizen app: one page per tab, the bottom navigation
/// and the "Assistente" button.
///
/// Screens pushed on top of this one must show [AssistantAccessButton] too
/// (UC_AI_1: the button is on every screen).
class HomeShell extends StatefulWidget {
  const HomeShell({super.key, this.initialTab = HomeTab.home});

  /// Tab selected when the screen opens.
  final HomeTab initialTab;

  /// Key of the bottom navigation, used by the tests.
  static const Key tabBarKey = ValueKey<String>('bottom-tab-bar');

  /// Key of the small logo in the app bar of the dark theme.
  static const Key appBarLogoKey = ValueKey<String>('app-bar-logo');

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  late HomeTab _tab = widget.initialTab;

  static const List<Widget> _pages = <Widget>[
    HomeView(),
    MyPropertiesView(),
    CampaignsView(),
    ProfileView(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: _AppBarTitle(_tab.title)),
      body: IndexedStack(index: _tab.index, children: _pages),
      floatingActionButton: const AssistantAccessButton(),
      bottomNavigationBar: _BottomTabBar(
        key: HomeShell.tabBarKey,
        selected: _tab,
        onSelected: (HomeTab tab) => setState(() => _tab = tab),
      ),
    );
  }
}

/// Title of the app bar. The dark UI spec puts the logo before it.
class _AppBarTitle extends StatelessWidget {
  const _AppBarTitle(this.title);

  final String title;

  @override
  Widget build(BuildContext context) {
    if (!isBrightSideDark(context)) {
      return Text(title);
    }
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: <Widget>[
        Image.asset(
          brightSideLogoDarkAsset,
          key: HomeShell.appBarLogoKey,
          width: 28,
          height: 28,
          excludeFromSemantics: true,
        ),
        const SizedBox(width: 10),
        Flexible(child: Text(title, overflow: TextOverflow.ellipsis)),
      ],
    );
  }
}

/// Bottom navigation of the UI spec ("bottom-tab-bar"): four equal tabs.
///
/// Light theme: the selected tab sits inside an amber rounded rectangle.
/// Dark theme: the selected tab has an amber icon and label.
class _BottomTabBar extends StatelessWidget {
  const _BottomTabBar({
    super.key,
    required this.selected,
    required this.onSelected,
  });

  final HomeTab selected;
  final ValueChanged<HomeTab> onSelected;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return DecoratedBox(
      decoration: BoxDecoration(
        color: colors.navBackground,
        border: Border(top: BorderSide(color: colors.navBorder)),
      ),
      child: SafeArea(
        top: false,
        child: SizedBox(
          height: 68,
          child: Row(
            children: <Widget>[
              for (final HomeTab tab in HomeTab.values)
                Expanded(
                  child: _TabButton(
                    tab: tab,
                    selected: tab == selected,
                    onTap: () => onSelected(tab),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _TabButton extends StatelessWidget {
  const _TabButton({
    required this.tab,
    required this.selected,
    required this.onTap,
  });

  final HomeTab tab;
  final bool selected;
  final VoidCallback onTap;

  static const BorderRadius _radius = BorderRadius.all(Radius.circular(14));

  @override
  Widget build(BuildContext context) {
    final bool dark = isBrightSideDark(context);
    final BrightSideColors colors = BrightSideColors.of(context);
    final Color foreground = selected
        ? colors.tabSelected
        : colors.tabUnselected;
    final Color pill = selected && !dark ? brightSideAmber : Colors.transparent;
    final FontWeight weight = selected
        ? FontWeight.w600
        : (dark ? FontWeight.w400 : FontWeight.w500);

    // One semantics node per tab: label, "button" and "selected" together.
    return MergeSemantics(
      child: Semantics(
        button: true,
        selected: selected,
        child: Center(
          child: Material(
            color: pill,
            borderRadius: _radius,
            child: InkWell(
              borderRadius: _radius,
              onTap: onTap,
              child: SizedBox(
                width: 74,
                height: 54,
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: <Widget>[
                    Icon(tab.icon, size: 20, color: foreground),
                    const SizedBox(height: 4),
                    Text(
                      tab.label,
                      style: TextStyle(
                        // The light spec keeps every label black.
                        color: dark ? foreground : brightSideBlack,
                        fontSize: 11,
                        height: 14 / 11,
                        fontWeight: weight,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
