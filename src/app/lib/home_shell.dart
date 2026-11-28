import 'package:material_ui/material_ui.dart';

import 'assistant/assistant_access_button.dart';
import 'citizen/campaigns_view.dart';
import 'citizen/my_properties_view.dart';
import 'user/profile_view.dart';

/// Tabs of the bottom navigation, in display order.
enum HomeTab {
  myProperties(MyPropertiesView.title, Icons.home_outlined, Icons.home),
  campaigns(CampaignsView.title, Icons.campaign_outlined, Icons.campaign),
  profile(ProfileView.title, Icons.person_outline, Icons.person);

  const HomeTab(this.label, this.icon, this.selectedIcon);

  /// Label of the tab and title of its page.
  final String label;

  /// Icon when the tab is not selected.
  final IconData icon;

  /// Icon when the tab is selected.
  final IconData selectedIcon;
}

/// Main screen of the citizen app: one page per tab, the bottom navigation
/// and the "Assistente" button.
///
/// Screens pushed on top of this one must show [AssistantAccessButton] too
/// (UC_AI_1: the button is on every screen).
class HomeShell extends StatefulWidget {
  const HomeShell({super.key, this.initialTab = HomeTab.myProperties});

  /// Tab selected when the screen opens.
  final HomeTab initialTab;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  late HomeTab _tab = widget.initialTab;

  static const List<Widget> _pages = <Widget>[
    MyPropertiesView(),
    CampaignsView(),
    ProfileView(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(_tab.label)),
      body: IndexedStack(index: _tab.index, children: _pages),
      floatingActionButton: const AssistantAccessButton(),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab.index,
        onDestinationSelected: (int index) {
          setState(() => _tab = HomeTab.values[index]);
        },
        destinations: <Widget>[
          for (final HomeTab tab in HomeTab.values)
            NavigationDestination(
              icon: Icon(tab.icon),
              selectedIcon: Icon(tab.selectedIcon),
              label: tab.label,
            ),
        ],
      ),
    );
  }
}
