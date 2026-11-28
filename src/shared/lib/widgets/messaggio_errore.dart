/// Error message that replaces the content of a screen when a request fails
/// (`RNF_US_1`, `RNF_AF_3`).
library;

import 'package:material_ui/material_ui.dart';

/// Shows [messaggio] with an error icon and, when [riprova] is given, a button
/// to repeat the action.
class MessaggioErrore extends StatelessWidget {
  /// Creates the error message.
  const MessaggioErrore({super.key, required this.messaggio, this.riprova});

  /// Label of the retry button.
  static const etichettaRiprova = 'Riprova';

  /// Italian text shown to the user, usually `ApiException.message`.
  final String messaggio;

  /// Called when the user presses the retry button; no button when null.
  final VoidCallback? riprova;

  @override
  Widget build(BuildContext context) {
    final colori = Theme.of(context).colorScheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.error_outline, color: colori.error, size: 48),
            const SizedBox(height: 12),
            Text(messaggio, textAlign: TextAlign.center),
            if (riprova != null) ...[
              const SizedBox(height: 12),
              FilledButton.icon(
                onPressed: riprova,
                icon: const Icon(Icons.refresh),
                label: const Text(etichettaRiprova),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
