/// Outcome of an action shown in a SnackBar (`RNF_US_1`, `RNF_AF_3`).
library;

import 'package:material_ui/material_ui.dart';

/// Shows [messaggio] in a SnackBar of the nearest `ScaffoldMessenger`.
///
/// With [errore] true the SnackBar uses the error colours of the theme, for a
/// failure; otherwise it confirms a success, such as
/// "Campagna creata con successo". A SnackBar already on screen is replaced.
void mostraEsito(
  BuildContext context,
  String messaggio, {
  bool errore = false,
}) {
  final colori = Theme.of(context).colorScheme;
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Text(
          messaggio,
          style: errore ? TextStyle(color: colori.onError) : null,
        ),
        backgroundColor: errore ? colori.error : null,
      ),
    );
}
