import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import '../theme.dart';

/// "Profilo" section (UI spec, page 6; dark UI spec, page 8).
///
/// Shows only the "Modifica dati personali" row for now: the user's data,
/// the economic situation and logout (issue #12) arrive later.
class ProfileView extends StatelessWidget {
  const ProfileView({super.key});

  /// Title of the page in the app bar and label of the tab.
  static const String title = 'Profilo';

  /// Title of the row that opens the personal data.
  static const String editPersonalDataLabel = 'Modifica dati personali';

  @override
  Widget build(BuildContext context) {
    final bool dark = isBrightSideDark(context);
    final BrightSideColors colors = BrightSideColors.of(context);
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        Card(
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: () => showComingSoon(context),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              child: Row(
                children: <Widget>[
                  SizedBox.square(
                    dimension: dark ? 38 : 36,
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        color: colors.iconBox,
                        borderRadius: const BorderRadius.all(
                          Radius.circular(10),
                        ),
                      ),
                      child: Icon(
                        Icons.person_outline,
                        size: 18,
                        color: colors.accentIcon,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Text(
                          editPersonalDataLabel,
                          style: TextStyle(
                            color: colors.textPrimary,
                            fontSize: 14,
                            height: 18 / 14,
                            fontWeight: dark
                                ? FontWeight.w600
                                : FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          'Nome, cognome, recapiti...',
                          style: TextStyle(
                            color: colors.textSecondary,
                            fontSize: 12,
                            height: 16 / 12,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Icon(Icons.chevron_right, size: 18, color: colors.muted),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}
