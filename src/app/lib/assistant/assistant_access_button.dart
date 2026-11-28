import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import '../theme.dart';

/// "Assistente" button shown on every screen (UC_AI_1, RAD 3.4.3.2).
///
/// Light theme: a white circle with a black ring and the BrightSide logo
/// (UI spec, "fab-assistant"). Dark theme: the same button with inverted
/// contrast, a white ring around the page colour and the logo with the
/// white ribbon. For now it only tells the user that the assistant is
/// coming: the conversation view arrives with the assistant issues.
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
        isBrightSideDark(context)
            ? brightSideLogoDarkAsset
            : brightSideLogoAsset,
        width: 42,
        height: 42,
        excludeFromSemantics: true,
      ),
    );
  }
}
