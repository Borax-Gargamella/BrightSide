/// Placeholder page used until the real views exist.
library;

import 'package:material_ui/material_ui.dart';

/// Page that shows only its [title].
class EmptyPage extends StatelessWidget {
  /// Creates a page with [title].
  const EmptyPage({required this.title, super.key});

  /// Title of the page.
  final String title;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Text(title, style: Theme.of(context).textTheme.headlineMedium),
    );
  }
}
