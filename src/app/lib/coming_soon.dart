import 'package:material_ui/material_ui.dart';

/// Message shown by the buttons whose feature is not available yet.
const String comingSoonMessage = 'In arrivo';

/// Shows [comingSoonMessage], so that every button gives feedback (RNF_US_1).
void showComingSoon(BuildContext context) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(const SnackBar(content: Text(comingSoonMessage)));
}
