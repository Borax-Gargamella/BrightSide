/// "Esci" button of the app's profile page and of the web app bar (RF_GU_4).
library;

import 'package:material_ui/material_ui.dart';

import '../theme/brightside_theme.dart';

/// Outline pill "Esci" in the amber of the app (web UI spec, shared rules).
///
/// While [onLogout] runs, the label is replaced by a progress indicator and
/// the button is disabled (`RNF_US_1`).
class LogoutButton extends StatefulWidget {
  /// Creates the button; [onLogout] logs out and opens the next page.
  const LogoutButton({required this.onLogout, super.key});

  /// Label of the button.
  static const label = 'Esci';

  /// Logs out and leaves the page.
  final Future<void> Function() onLogout;

  @override
  State<LogoutButton> createState() => _LogoutButtonState();
}

class _LogoutButtonState extends State<LogoutButton> {
  bool _running = false;

  Future<void> _logout() async {
    setState(() => _running = true);
    try {
      await widget.onLogout();
    } finally {
      if (mounted) {
        setState(() => _running = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    // The amber of the theme's brightness, also when the button is shown
    // outside a BrightSide theme (the tests pump it in a bare MaterialApp).
    final Color accent = Theme.of(context).brightness == Brightness.dark
        ? brightSideDarkAmber
        : brightSideAmber;
    return OutlinedButton(
      onPressed: _running ? null : _logout,
      style: OutlinedButton.styleFrom(
        foregroundColor: accent,
        disabledForegroundColor: accent,
        side: BorderSide(color: accent, width: 2),
        shape: const StadiumBorder(),
        minimumSize: const Size(84, 36),
        padding: const EdgeInsets.symmetric(horizontal: 16),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
      ),
      child: _running
          ? SizedBox.square(
              dimension: 18,
              child: CircularProgressIndicator(strokeWidth: 2, color: accent),
            )
          : const Text(LogoutButton.label),
    );
  }
}
