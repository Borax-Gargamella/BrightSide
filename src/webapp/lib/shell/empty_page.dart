/// Page shown until the real views exist.
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

/// Empty page with only "In arrivo": the page's title is in the top bar.
///
/// It has no button, because the features behind it have no backend yet.
class EmptyPage extends StatelessWidget {
  /// Creates the empty page.
  const EmptyPage({super.key});

  /// Text of the page.
  static const message = LoginView.comingSoonMessage;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Text(
        message,
        style: TextStyle(
          color: BrightSideColors.of(context).textSecondary,
          fontSize: 20,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}
