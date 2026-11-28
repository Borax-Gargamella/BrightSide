import 'package:material_ui/material_ui.dart';

/// "Assistente" button shown on every screen (UC_AI_1, RAD 3.4.3.2).
///
/// For now it only tells the user that the assistant is coming: the
/// conversation view arrives with the assistant issues.
class AssistantAccessButton extends StatelessWidget {
  const AssistantAccessButton({super.key});

  /// Message shown while the assistant is not available yet.
  static const String comingSoonMessage = 'In arrivo';

  @override
  Widget build(BuildContext context) {
    return FloatingActionButton.extended(
      heroTag: null,
      onPressed: () {
        ScaffoldMessenger.of(context)
          ..hideCurrentSnackBar()
          ..showSnackBar(const SnackBar(content: Text(comingSoonMessage)));
      },
      icon: const Icon(Icons.support_agent),
      label: const Text('Assistente'),
    );
  }
}
