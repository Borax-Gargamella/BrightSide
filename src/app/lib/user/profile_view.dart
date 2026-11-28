import 'package:material_ui/material_ui.dart';

/// "Profilo" section.
///
/// Empty for now: logout (issue #12) and the profile data arrive later.
class ProfileView extends StatelessWidget {
  const ProfileView({super.key});

  /// Title of the section.
  static const String title = 'Profilo';

  @override
  Widget build(BuildContext context) {
    return const Center(child: Text(title));
  }
}
