import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import 'citizen_gui.dart';
import 'consumption_view.dart';
import 'empty_state_card.dart';
import 'plant_calculation_view.dart';
import 'property_details_view.dart';
import 'property_form_view.dart';

/// "I miei immobili" section (UC_GCI_15, RAD 3.4.3.2; RF_GCI_1, issue #15).
///
/// With [citizenGui] it loads the citizen's properties and lists them; while
/// they load it shows [LoadingIndicator], on an error [ErrorMessage] with
/// "Riprova", and without properties the empty state of the UI spec
/// (page 7). "Aggiungi immobile" opens [PropertyFormView], a tap on a
/// property opens [PropertyDetailsView]; back on the list, the properties
/// are loaded again. Without [citizenGui] it shows only the empty state, and
/// its button says "In arrivo".
class MyPropertiesView extends StatefulWidget {
  const MyPropertiesView({super.key, this.citizenGui});

  /// Reads the properties of the logged-in citizen.
  final CitizenGUI? citizenGui;

  /// Title of the page in the app bar.
  static const String title = 'Gestione Immobile';

  /// Label of the tab.
  static const String tabLabel = 'Immobili';

  /// Label of the button that adds the first property.
  static const String addFirstPropertyLabel =
      '+ Aggiungi il tuo primo immobile';

  /// Label of the button that adds another property.
  static const String addPropertyLabel = '+ Aggiungi immobile';

  /// Shown instead of the consumption until the citizen fills it in.
  static const String missingConsumptionLabel = 'Consumi da inserire';

  /// Button of a property card without consumption (issue #16).
  static const String insertConsumptionLabel = 'Inserisci consumi';

  /// Button of a property card with its consumption (issue #16).
  static const String editConsumptionLabel = 'Modifica consumi';

  /// Button of a property card that opens the calculation (issue #51).
  static const String calculatePlantLabel = 'Calcola impianto';

  /// Shown instead of the area until the citizen fills it in.
  static const String missingAreaLabel = 'Superficie da inserire';

  @override
  State<MyPropertiesView> createState() => _MyPropertiesViewState();
}

class _MyPropertiesViewState extends State<MyPropertiesView> {
  Future<List<PropertyData>>? _properties;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final CitizenGUI? gui = widget.citizenGui;
    _properties = gui?.listProperties();
  }

  void _retry() => setState(_load);

  Future<void> _add() async {
    final CitizenGUI? gui = widget.citizenGui;
    if (gui == null) {
      showComingSoon(context);
      return;
    }
    final PropertyData? saved = await Navigator.of(context).push(
      MaterialPageRoute<PropertyData>(
        builder: (BuildContext context) => PropertyFormView(citizenGui: gui),
      ),
    );
    if (saved != null && mounted) {
      _retry();
    }
  }

  /// Opens the consumption of [property] and reloads the list when it was
  /// saved, so that the card shows the new value.
  Future<void> _openConsumption(PropertyData property) async {
    final CitizenGUI? gui = widget.citizenGui;
    if (gui == null) {
      return;
    }
    final PropertyData? saved = await openConsumption(context, gui, property);
    if (saved != null && mounted) {
      _retry();
    }
  }

  Future<void> _open(PropertyData property) async {
    final CitizenGUI? gui = widget.citizenGui;
    if (gui == null) {
      return;
    }
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (BuildContext context) =>
            PropertyDetailsView(citizenGui: gui, property: property),
      ),
    );
    // The property may have been changed or removed.
    if (mounted) {
      _retry();
    }
  }

  @override
  Widget build(BuildContext context) {
    final Future<List<PropertyData>>? properties = _properties;
    if (properties == null) {
      return _empty(context);
    }
    return FutureBuilder<List<PropertyData>>(
      future: properties,
      builder:
          (BuildContext context, AsyncSnapshot<List<PropertyData>> snapshot) {
            if (snapshot.connectionState != ConnectionState.done) {
              return const LoadingIndicator();
            }
            if (snapshot.hasError) {
              final Object? error = snapshot.error;
              return ErrorMessage(
                message: error is ApiException
                    ? error.message
                    : ApiClient.systemErrorMessage,
                onRetry: _retry,
              );
            }
            final List<PropertyData> list = snapshot.data ?? <PropertyData>[];
            if (list.isEmpty) {
              return _empty(context);
            }
            return _PropertyList(
              properties: list,
              onAdd: _add,
              onOpen: _open,
              onConsumption: _openConsumption,
              onPlant: (PropertyData property) {
                final CitizenGUI? gui = widget.citizenGui;
                if (gui != null) {
                  openPlantCalculation(context, gui, property);
                }
              },
            );
          },
    );
  }

  Widget _empty(BuildContext context) {
    return EmptyStateCard(
      icon: Icons.home_outlined,
      eyebrow: 'Nessun immobile registrato',
      heading: 'Non hai ancora aggiunto immobili',
      description:
          'Inserisci i dati tecnici della tua abitazione (tetto, superficie '
          'e consumi annui) per calcolare il tuo impianto fotovoltaico.',
      actionLabel: MyPropertiesView.addFirstPropertyLabel,
      onAction: _add,
    );
  }
}

/// The citizen's properties, one card each, and the button that adds one.
class _PropertyList extends StatelessWidget {
  const _PropertyList({
    required this.properties,
    required this.onAdd,
    required this.onOpen,
    required this.onConsumption,
    required this.onPlant,
  });

  final List<PropertyData> properties;
  final VoidCallback onAdd;
  final ValueChanged<PropertyData> onOpen;

  /// Opens the consumption of a property.
  final ValueChanged<PropertyData> onConsumption;

  /// Opens the calculation of the system of a property.
  final ValueChanged<PropertyData> onPlant;

  @override
  Widget build(BuildContext context) {
    // The bottom padding keeps the button clear of the "Assistente" button.
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        for (final PropertyData property in properties) ...<Widget>[
          _PropertyCard(
            property: property,
            onTap: () => onOpen(property),
            onConsumption: () => onConsumption(property),
            onPlant: () => onPlant(property),
          ),
          const SizedBox(height: 12),
        ],
        const SizedBox(height: 8),
        FilledButton(
          onPressed: onAdd,
          child: const Text(MyPropertiesView.addPropertyLabel),
        ),
      ],
    );
  }
}

class _PropertyCard extends StatelessWidget {
  const _PropertyCard({
    required this.property,
    required this.onTap,
    required this.onConsumption,
    required this.onPlant,
  });

  final PropertyData property;
  final VoidCallback onTap;
  final VoidCallback onConsumption;
  final VoidCallback onPlant;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final double? area = property.availableArea;
    final double? consumption = property.annualConsumption;
    final TextStyle detail = TextStyle(
      color: colors.textSecondary,
      fontSize: 13,
      height: 19 / 13,
    );
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(
            children: <Widget>[
              Icon(Icons.home_outlined, color: colors.emptyIcon),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      property.address,
                      style: TextStyle(
                        color: colors.textPrimary,
                        fontSize: 15,
                        height: 20 / 15,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      area == null
                          ? MyPropertiesView.missingAreaLabel
                          : '${formatNumber(area)} m²',
                      style: detail,
                    ),
                    Text(
                      consumption == null
                          ? MyPropertiesView.missingConsumptionLabel
                          : '${formatNumber(consumption)} kWh/anno',
                      style: detail,
                    ),
                    Wrap(
                      spacing: 8,
                      children: <Widget>[
                        TextButton(
                          onPressed: onConsumption,
                          child: Text(consumptionButtonLabel(property)),
                        ),
                        TextButton(
                          onPressed: onPlant,
                          child: const Text(
                            MyPropertiesView.calculatePlantLabel,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              Icon(Icons.chevron_right, color: colors.textSecondary),
            ],
          ),
        ),
      ),
    );
  }
}

/// Writes [value] the Italian way: no decimals when it is whole, otherwise
/// up to two with a comma ("30", "25,5"); thousands with a dot ("3.200").
String formatNumber(double value) {
  final String fixed = value == value.roundToDouble()
      ? value.toStringAsFixed(0)
      : value.toStringAsFixed(2).replaceFirst(RegExp(r'0$'), '');
  final List<String> parts = fixed.split('.');
  final String digits = parts[0].replaceFirst('-', '');
  final StringBuffer whole = StringBuffer(parts[0].startsWith('-') ? '-' : '');
  for (int i = 0; i < digits.length; i++) {
    if (i > 0 && (digits.length - i) % 3 == 0) {
      whole.write('.');
    }
    whole.write(digits[i]);
  }
  return parts.length == 1 ? whole.toString() : '$whole,${parts[1]}';
}
