import 'package:material_ui/material_ui.dart';

import '../theme.dart';

/// Card shown by a citizen page while it has nothing to list
/// (UI spec, pages 7 and 8: "empty-state-card"). The dark theme changes
/// only its colours.
class EmptyStateCard extends StatelessWidget {
  const EmptyStateCard({
    super.key,
    required this.icon,
    required this.eyebrow,
    required this.heading,
    required this.description,
    required this.actionLabel,
    required this.onAction,
  });

  /// Outline icon at the top of the card.
  final IconData icon;

  /// Short line above the heading.
  final String eyebrow;

  /// Heading of the card.
  final String heading;

  /// Text under the heading.
  final String description;

  /// Label of the amber button.
  final String actionLabel;

  /// Called when the button is tapped.
  final VoidCallback onAction;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    // The bottom padding keeps the button clear of the "Assistente" button.
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 32, 16, 96),
      children: <Widget>[
        Card(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 28),
            child: Column(
              children: <Widget>[
                Container(
                  width: 52,
                  height: 52,
                  decoration: BoxDecoration(
                    color: colors.emptyIconBox,
                    borderRadius: const BorderRadius.all(Radius.circular(14)),
                  ),
                  child: Icon(icon, size: 24, color: colors.emptyIcon),
                ),
                const SizedBox(height: 16),
                Text(
                  eyebrow,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: colors.textSecondary,
                    fontSize: 12,
                    height: 16 / 12,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  heading,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: colors.textPrimary,
                    fontSize: 17,
                    height: 22 / 17,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  description,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: colors.textSecondary,
                    fontSize: 13,
                    height: 19 / 13,
                  ),
                ),
                const SizedBox(height: 22),
                FilledButton(onPressed: onAction, child: Text(actionLabel)),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
