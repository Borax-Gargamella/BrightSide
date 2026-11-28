import 'package:material_ui/material_ui.dart';

/// "I miei immobili" section (UC_GCI_15, RAD 3.4.3.2).
///
/// Empty for now: the list of properties arrives with issue #15.
class MyPropertiesView extends StatelessWidget {
  const MyPropertiesView({super.key});

  /// Title of the section.
  static const String title = 'I miei immobili';

  @override
  Widget build(BuildContext context) {
    return const Center(child: Text(title));
  }
}
