import 'package:material_ui/material_ui.dart';

/// "Campagne" section (RAD 3.4.1, scenario of the municipal campaigns).
///
/// Empty for now: the list of open campaigns arrives with a later issue.
class CampaignsView extends StatelessWidget {
  const CampaignsView({super.key});

  /// Title of the section.
  static const String title = 'Campagne';

  @override
  Widget build(BuildContext context) {
    return const Center(child: Text(title));
  }
}
