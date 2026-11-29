/// Outcome of an action shown in a SnackBar (`RNF_US_1`, `RNF_AF_3`).
library;

import 'package:material_ui/material_ui.dart';

/// Shows [message] in a SnackBar of the nearest `ScaffoldMessenger`.
///
/// With [isError] true the SnackBar uses the error colours of the theme, for a
/// failure; otherwise it confirms a success, such as
/// "Campagna creata con successo". A SnackBar already on screen is replaced.
void showOutcome(BuildContext context, String message, {bool isError = false}) {
  final colors = Theme.of(context).colorScheme;
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Text(
          message,
          style: isError ? TextStyle(color: colors.onError) : null,
        ),
        backgroundColor: isError ? colors.error : null,
      ),
    );
}
