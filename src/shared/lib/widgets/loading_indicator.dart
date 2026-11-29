/// Loading indicator shown while a request is in progress (`RNF_US_1`).
library;

import 'package:material_ui/material_ui.dart';

/// Centred progress indicator that tells the user an action is running.
class LoadingIndicator extends StatelessWidget {
  /// Creates the loading indicator.
  const LoadingIndicator({super.key});

  /// Label read by screen readers.
  static const semanticsLabel = 'Caricamento in corso';

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: CircularProgressIndicator(semanticsLabel: semanticsLabel),
    );
  }
}
