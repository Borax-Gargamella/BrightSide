import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'assistant/assistant_access_button.dart';
import 'citizen/campaigns_view.dart';
import 'citizen/citizen_gui.dart';
import 'citizen/home_view.dart';
import 'citizen/my_properties_view.dart';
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
  const HomeShell({
    super.key,
    this.initialTab = HomeTab.home,
    this.userGui,
    this.citizenGui,
    this.onLogout,
  });

  /// Tab selected when the screen opens.
  final HomeTab initialTab;

  /// Reads the citizen's data for the card of the "Profilo" page.
  final UserGUI? userGui;

  /// Changes the ISEE band from the "Profilo" page (RF_GCI_3), lists the
  /// properties of the "Immobili" page (RF_GCI_1) and reads the campaigns of
  /// the "Campagne" page (RF_GCI_4, RF_GCI_5).
  final CitizenGUI? citizenGui;

  /// Logs out and leaves the shell; when given, the citizen's card of the
  /// "Profilo" page has the exit door at the top right (RF_GU_4).
  final Future<void> Function()? onLogout;

  /// Key of the bottom navigation, used by the tests.
  static const Key tabBarKey = ValueKey<String>('bottom-tab-bar');

  /// Key of the logo before the page title in the app bar.
  static const Key appBarLogoKey = ValueKey<String>('app-bar-logo');

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  late HomeTab _tab = widget.initialTab;

  /// Changes each time the citizen comes back to the "Campagne" tab, so that
  /// [CampaignsView], kept alive by the [IndexedStack], reads the list again
  /// (PR #64 review).
  final ValueNotifier<int> _campaignsShown = ValueNotifier<int>(0);

  late final List<Widget> _pages = <Widget>[
    const HomeView(),
    MyPropertiesView(citizenGui: widget.citizenGui, userGui: widget.userGui),
    CampaignsView(
      citizenGui: widget.citizenGui,
      userGui: widget.userGui,
      onOpenMyProperties: () => setState(() => _tab = HomeTab.myProperties),
      shown: _campaignsShown,
    ),
    ProfileView(
      userGui: widget.userGui,
      citizenGui: widget.citizenGui,
      onLogout: widget.onLogout,
    ),
  ];

  void _select(HomeTab tab) {
    if (tab == HomeTab.campaigns && _tab != HomeTab.campaigns) {
      _campaignsShown.value++;
    }
    setState(() => _tab = tab);
  }

  @override
  void dispose() {
    _campaignsShown.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: _AppBarTitle(_tab.title)),
      body: IndexedStack(index: _tab.index, children: _pages),
      floatingActionButton: const AssistantAccessButton(),
      bottomNavigationBar: _BottomTabBar(
        key: HomeShell.tabBarKey,
        selected: _tab,
        onSelected: _select,
      ),
    );
  }
}

/// Title of the app bar: the BrightSide logo, then the page title.
///
/// The logo comes from the theme, with the white ribbon in the dark one.
class _AppBarTitle extends StatelessWidget {
  const _AppBarTitle(this.title);

  final String title;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: <Widget>[
        Image.asset(
          BrightSideColors.of(context).logoAsset,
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
/// The selected tab sits inside an amber rounded rectangle, in both themes.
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
    final BrightSideColors colors = BrightSideColors.of(context);
    final Color icon = selected ? colors.tabSelected : colors.tabUnselected;
    final Color label = selected
        ? colors.tabSelected
        : colors.tabLabelUnselected;

    // One semantics node per tab: label, "button" and "selected" together.
    return MergeSemantics(
      child: Semantics(
        button: true,
        selected: selected,
        child: Center(
          child: Material(
            color: selected ? colors.tabPill : Colors.transparent,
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
                    Icon(tab.icon, size: 20, color: icon),
                    const SizedBox(height: 4),
                    Text(
                      tab.label,
                      style: TextStyle(
                        color: label,
                        fontSize: 11,
                        height: 14 / 11,
                        fontWeight: selected
                            ? FontWeight.w600
                            : FontWeight.w500,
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
