/// Error message that replaces the content of a screen when a request fails
/// (`RNF_US_1`, `RNF_AF_3`).
library;

import 'package:material_ui/material_ui.dart';

/// Shows [message] with an error icon and, when [onRetry] is given, a button
/// to repeat the action.
class ErrorMessage extends StatelessWidget {
  /// Creates the error message.
  const ErrorMessage({super.key, required this.message, this.onRetry});

  /// Label of the retry button.
  static const retryLabel = 'Riprova';

  /// Italian text shown to the user, usually `ApiException.message`.
  final String message;

  /// Called when the user presses the retry button; no button when null.
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.error_outline, color: colors.error, size: 48),
            const SizedBox(height: 12),
            Text(message, textAlign: TextAlign.center),
            if (onRetry != null) ...[
              const SizedBox(height: 12),
              FilledButton.icon(
                onPressed: onRetry,
                icon: const Icon(Icons.refresh),
                label: const Text(retryLabel),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
