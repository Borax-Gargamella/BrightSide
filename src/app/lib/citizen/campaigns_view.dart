import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import 'empty_state_card.dart';

/// "Campagne" section (RAD 3.4.1, scenario of the municipal campaigns).
///
/// Shows the empty state of the UI spec (page 8): the list of open
/// campaigns arrives with a later issue.
class CampaignsView extends StatelessWidget {
  const CampaignsView({super.key});

  /// Title of the page in the app bar and label of the tab.
  static const String title = 'Campagne';

  /// Label of the button that opens the energy sheet.
  static const String prepareEnergySheetLabel =
      'Prepara la tua scheda energetica';

  @override
  Widget build(BuildContext context) {
    // The UI spec names the user's municipality ("il comune di Cicciano"):
    // the text stays generic until the app knows the logged-in user.
    return EmptyStateCard(
      icon: Icons.wb_sunny_outlined,
      eyebrow: 'Nessuna campagna registrata',
      heading: 'Nessuna campagna aperta nel tuo Comune',
      description:
          'Al momento il tuo Comune non ha campagne di acquisto di gruppo '
          'aperte. Prepara intanto la tua scheda energetica.',
      actionLabel: prepareEnergySheetLabel,
      onAction: () => showComingSoon(context),
    );
  }
}
