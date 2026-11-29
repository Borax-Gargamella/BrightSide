import 'package:material_ui/material_ui.dart';

import '../theme.dart';

/// "Home" tab of the home shell (UI spec, page 5).
///
/// Shows only the welcome banner for now: the summary of the main property
/// and of the user's enrolment need the login and the properties issues.
class HomeView extends StatelessWidget {
  const HomeView({super.key});

  /// Title of the page in the app bar and label of the tab.
  static const String title = 'Home';

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        Text(
          'Benvenuto in',
          style: TextStyle(
            color: colors.textSecondary,
            fontSize: 15,
            height: 20 / 15,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          'BrightSide',
          style: TextStyle(
            color: colors.textPrimary,
            fontSize: 24,
            height: 30 / 24,
            fontWeight: FontWeight.w700,
          ),
        ),
      ],
    );
  }
}
