import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import '../theme.dart';

/// "Assistente" button shown on every screen (UC_AI_1, RAD 3.4.3.2).
///
/// A white circle with the BrightSide logo (UI spec, "fab-assistant").
/// For now it only tells the user that the assistant is coming: the
/// conversation view arrives with the assistant issues.
class AssistantAccessButton extends StatelessWidget {
  const AssistantAccessButton({super.key});

  /// Tooltip and accessibility label of the button.
  static const String label = 'Assistente';

  @override
  Widget build(BuildContext context) {
    return FloatingActionButton(
      heroTag: null,
      tooltip: label,
      onPressed: () => showComingSoon(context),
      child: Image.asset(
        brightSideLogoAsset,
        width: 42,
        height: 42,
        excludeFromSemantics: true,
      ),
    );
  }
}
