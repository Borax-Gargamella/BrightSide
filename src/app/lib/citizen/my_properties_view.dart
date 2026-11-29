import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import 'empty_state_card.dart';

/// "I miei immobili" section (UC_GCI_15, RAD 3.4.3.2).
///
/// Shows the empty state of the UI spec (page 7): the list of properties
/// and the "Nuovo immobile" form arrive with issue #15.
class MyPropertiesView extends StatelessWidget {
  const MyPropertiesView({super.key});

  /// Title of the page in the app bar.
  static const String title = 'Gestione Immobile';

  /// Label of the tab.
  static const String tabLabel = 'Immobili';

  /// Label of the button that adds the first property.
  static const String addFirstPropertyLabel =
      '+ Aggiungi il tuo primo immobile';

  @override
  Widget build(BuildContext context) {
    return EmptyStateCard(
      icon: Icons.home_outlined,
      eyebrow: 'Nessun immobile registrato',
      heading: 'Non hai ancora aggiunto immobili',
      description:
          'Inserisci i dati tecnici della tua abitazione (tetto, superficie '
          'e consumi annui) per calcolare il tuo impianto fotovoltaico.',
      actionLabel: addFirstPropertyLabel,
      onAction: () => showComingSoon(context),
    );
  }
}
