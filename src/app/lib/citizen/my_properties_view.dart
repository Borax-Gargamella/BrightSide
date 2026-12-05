import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import 'citizen_gui.dart';
import 'consumption_view.dart';
import 'empty_state_card.dart';
import 'energy_sheet_generation_view.dart';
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
/// are loaded again. "Genera scheda" on a card starts UC_GCI_15
/// ([MyPropertiesViewState.selectProperty]); incomplete data get
/// [showIncompleteDataWarning] (flow 2.a1). Without [citizenGui] it shows
/// only the empty state, and its button says "In arrivo". With [userGui] an
/// expired session while the energy sheet starts or is generated opens the
/// login page.
class MyPropertiesView extends StatefulWidget {
  const MyPropertiesView({super.key, this.citizenGui, this.userGui});

  /// Reads the properties of the logged-in citizen.
  final CitizenGUI? citizenGui;

  /// Clears the session when the token has expired (401).
  final UserGUI? userGui;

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

  /// Button of a property card that starts the energy sheet (UC_GCI_15).
  static const String generateSheetLabel = 'Genera scheda';

  /// Title of the warning of flow 2.a1.
  static const String incompleteDataTitle = 'Dati dell\'immobile incompleti';

  /// Line before the labels of the missing data.
  static const String missingDataIntro = 'Dati mancanti:';

  /// Button of the warning that opens the property form.
  static const String completePropertyLabel = 'Completa dati immobile';

  /// Button of the warning that opens the consumption screen.
  static const String completeConsumptionLabel = 'Inserisci consumi annui';

  /// Button that closes the warning.
  static const String closeLabel = 'Chiudi';

  /// 2.a1: tells the citizen which data of [property] are missing, as
  /// listed in the `fields` of [error], and offers to complete them: the
  /// property form ([PropertyFormView]) for the data of the property, the
  /// consumption screen for the annual consumption.
  ///
  /// Returns the property as saved there, or null.
  static Future<PropertyData?> showIncompleteDataWarning(
    BuildContext context,
    CitizenGUI gui,
    PropertyData property,
    ApiException error,
  ) async {
    final List<String> missing = error.fields;
    final bool needsConsumption = missing.contains('annualConsumption');
    final bool needsProperty = missing.any(
      (String field) => field != 'annualConsumption',
    );
    final String? choice = await showDialog<String>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text(incompleteDataTitle),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Text(error.message),
            const SizedBox(height: 12),
            const Text(missingDataIntro),
            for (final String field in missing)
              Text(
                '• ${EnergySheetGenerationView.fieldLabels[field] ?? field}',
              ),
          ],
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text(closeLabel),
          ),
          if (needsProperty)
            TextButton(
              onPressed: () => Navigator.of(context).pop(completePropertyLabel),
              child: const Text(completePropertyLabel),
            ),
          if (needsConsumption)
            TextButton(
              onPressed: () =>
                  Navigator.of(context).pop(completeConsumptionLabel),
              child: const Text(completeConsumptionLabel),
            ),
        ],
      ),
    );
    if (!context.mounted) {
      return null;
    }
    if (choice == completePropertyLabel) {
      return Navigator.of(context).push(
        MaterialPageRoute<PropertyData>(
          builder: (BuildContext context) =>
              PropertyFormView(citizenGui: gui, property: property),
        ),
      );
    }
    if (choice == completeConsumptionLabel) {
      return openConsumption(context, gui, property);
    }
    return null;
  }

  /// 1.a3, 3.a2: back to the main screen of the citizen's area, the shell
  /// with "I miei immobili", closing the pages opened on top of it.
  static void redirectToUserArea(BuildContext context) {
    Navigator.of(context).popUntil((Route<dynamic> route) => route.isFirst);
  }

  @override
  State<MyPropertiesView> createState() => MyPropertiesViewState();
}

/// State of [MyPropertiesView], with `selectProperty` of SD_GCI_15.
class MyPropertiesViewState extends State<MyPropertiesView> {
  Future<List<PropertyData>>? _properties;
  List<PropertyData> _loaded = <PropertyData>[];
  int? _starting;

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    final CitizenGUI? gui = widget.citizenGui;
    _properties = gui?.listProperties().then((List<PropertyData> list) {
      _loaded = list;
      return list;
    });
  }

  /// Step 1 of UC_GCI_15: starts the energy sheet of the property
  /// [propertyId] of the list ([openSheetGeneration]). The buttons are
  /// disabled, with a progress indicator on the chosen one, until the
  /// summary arrives; when the flow ends the list is loaded again.
  Future<void> selectProperty(int propertyId) async {
    final CitizenGUI? gui = widget.citizenGui;
    final PropertyData? property = _loaded
        .where((PropertyData item) => item.id == propertyId)
        .firstOrNull;
    if (gui == null || property == null || _starting != null) {
      return;
    }
    void answered() {
      if (mounted) {
        setState(() => _starting = null);
      }
    }

    setState(() => _starting = propertyId);
    try {
      await openSheetGeneration(
        context,
        gui,
        property,
        userGui: widget.userGui,
        onAnswered: answered,
      );
    } finally {
      answered();
    }
    if (mounted) {
      _retry();
    }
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
        builder: (BuildContext context) => PropertyDetailsView(
          citizenGui: gui,
          property: property,
          userGui: widget.userGui,
        ),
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
              onGenerate: (PropertyData property) =>
                  selectProperty(property.id),
              starting: _starting,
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
    required this.onGenerate,
    required this.starting,
  });

  final List<PropertyData> properties;
  final VoidCallback onAdd;
  final ValueChanged<PropertyData> onOpen;

  /// Opens the consumption of a property.
  final ValueChanged<PropertyData> onConsumption;

  /// Opens the calculation of the system of a property.
  final ValueChanged<PropertyData> onPlant;

  /// Starts the energy sheet of a property.
  final ValueChanged<PropertyData> onGenerate;

  /// Id of the property whose energy sheet is starting, or null.
  final int? starting;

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
            onGenerate: starting == null ? () => onGenerate(property) : null,
            generating: starting == property.id,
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
    required this.onGenerate,
    required this.generating,
  });

  final PropertyData property;
  final VoidCallback onTap;
  final VoidCallback onConsumption;
  final VoidCallback onPlant;

  /// Null while the energy sheet of a property is starting.
  final VoidCallback? onGenerate;

  /// Whether the energy sheet of this property is starting.
  final bool generating;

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
                        TextButton.icon(
                          onPressed: onGenerate,
                          icon: generating
                              ? const SizedBox.square(
                                  dimension: 16,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                  ),
                                )
                              : const Icon(Icons.description_outlined),
                          label: const Text(
                            MyPropertiesView.generateSheetLabel,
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
