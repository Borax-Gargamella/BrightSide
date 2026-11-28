import 'dart:ui' as ui;

import 'package:material_ui/material_ui.dart';

import '../theme.dart';

/// Card shown by a citizen page while it has nothing to list
/// (UI spec, pages 7 and 8: "empty-state-card"; dark UI spec, pages 9
/// and 10: "EmptyStateDashedCard").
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

  /// Outline icon at the top of the card, the same in both themes.
  final IconData icon;

  /// Short line above the heading (light) or above the card (dark).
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
    return isBrightSideDark(context) ? _buildDark(context) : _buildLight();
  }

  Widget _buildLight() {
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
                  decoration: const BoxDecoration(
                    color: brightSideIconBox,
                    borderRadius: BorderRadius.all(Radius.circular(14)),
                  ),
                  child: Icon(icon, size: 24, color: brightSideIcon),
                ),
                const SizedBox(height: 16),
                Text(
                  eyebrow,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    color: brightSideTextSecondary,
                    fontSize: 12,
                    height: 16 / 12,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  heading,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    color: brightSideBlack,
                    fontSize: 17,
                    height: 22 / 17,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 10),
                Text(
                  description,
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    color: brightSideTextSecondary,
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

  Widget _buildDark(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        Text(
          eyebrow,
          style: TextStyle(
            color: colors.textSecondary,
            fontSize: 13,
            height: 18 / 13,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 14),
        CustomPaint(
          foregroundPainter: const _DashedBorderPainter(
            color: brightSideDarkDashedBorder,
            radius: 16,
          ),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 32),
            decoration: const BoxDecoration(
              color: brightSideDarkSurface,
              borderRadius: BorderRadius.all(Radius.circular(16)),
            ),
            child: Column(
              children: <Widget>[
                Container(
                  width: 64,
                  height: 64,
                  decoration: BoxDecoration(
                    color: colors.emptyIconBox,
                    shape: BoxShape.circle,
                  ),
                  child: Icon(icon, size: 28, color: colors.emptyIcon),
                ),
                const SizedBox(height: 16),
                Text(
                  heading,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: colors.textPrimary,
                    fontSize: 17,
                    height: 23 / 17,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 8),
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 280),
                  child: Text(
                    description,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: colors.textSecondary,
                      fontSize: 13,
                      height: 19 / 13,
                    ),
                  ),
                ),
                const SizedBox(height: 22),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: onAction,
                    child: Text(actionLabel, textAlign: TextAlign.center),
                  ),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// 1 px dashed rounded border of the dark empty-state card.
class _DashedBorderPainter extends CustomPainter {
  const _DashedBorderPainter({required this.color, required this.radius});

  final Color color;
  final double radius;

  static const double _dash = 5;
  static const double _gap = 4;

  @override
  void paint(Canvas canvas, Size size) {
    final Paint paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1;
    final Path outline = Path()
      ..addRRect(
        RRect.fromRectAndRadius(
          (Offset.zero & size).deflate(0.5),
          Radius.circular(radius),
        ),
      );
    for (final ui.PathMetric metric in outline.computeMetrics()) {
      for (double start = 0; start < metric.length; start += _dash + _gap) {
        canvas.drawPath(metric.extractPath(start, start + _dash), paint);
      }
    }
  }

  @override
  bool shouldRepaint(_DashedBorderPainter oldDelegate) =>
      oldDelegate.color != color || oldDelegate.radius != radius;
}
