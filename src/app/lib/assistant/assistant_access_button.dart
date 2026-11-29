import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import '../theme.dart';

/// "Assistente" button shown on every screen (UC_AI_1, RAD 3.4.3.2).
///
/// A circle with a ring and the BrightSide logo (UI spec, "fab-assistant"):
/// white with a black ring in the light theme, the page colour with a white
/// ring and the white-ribbon logo in the dark one. For now it only tells the
/// user that the assistant is coming: the conversation view arrives with the
/// assistant issues.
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
        BrightSideColors.of(context).logoAsset,
        width: 42,
        height: 42,
        excludeFromSemantics: true,
      ),
    );
  }
}
