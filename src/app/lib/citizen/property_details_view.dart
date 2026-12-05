import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'citizen_gui.dart';
import 'consumption_view.dart';
import 'energy_sheet_generation_view.dart';
import 'my_properties_view.dart';
import 'property_form_view.dart';

/// Details of a property, opened from "I miei immobili" (RF_GCI_1,
/// issue #15).
///
/// "Modifica" opens [PropertyFormView] and shows the saved data; "Inserisci
/// consumi" / "Modifica consumi" opens [ConsumptionView] and shows the new
/// value (RF_GCI_2, issue #16); "Rimuovi" asks for confirmation, deletes the
/// property and goes back to the list.
/// "Genera scheda" starts the energy sheet of the property (UC_GCI_15,
/// [openSheetGeneration], issue #48), as the same button of its card does.
class PropertyDetailsView extends StatefulWidget {
  const PropertyDetailsView({
    required this.citizenGui,
    required this.property,
    super.key,
  });

  /// Changes and deletes the property.
  final CitizenGUI citizenGui;

  /// The property to show.
  final PropertyData property;

  /// Title of the page.
  static const String title = 'Dettagli immobile';

  /// Labels of the data.
  static const String roofTypeLabel = 'Tipologia del tetto';
  static const String roofOrientationLabel = 'Orientamento del tetto';
  static const String availableAreaLabel = 'Superficie disponibile';
  static const String contractedPowerLabel = 'Potenza impegnata';
  static const String annualConsumptionLabel = 'Consumi annui';

  /// Shown instead of the data not filled in.
  static const String missingLabel = 'Da inserire';

  /// Labels of the buttons.
  static const String editLabel = 'Modifica';
  static const String removeLabel = 'Rimuovi';
  static const String generateSheetLabel = 'Genera scheda';

  /// Confirmation dialog of "Rimuovi".
  static const String confirmTitle = 'Rimuovere l\'immobile?';
  static const String confirmText =
      'L\'immobile e i suoi dati verranno eliminati.';
  static const String cancelLabel = 'Annulla';

  /// Message after the removal.
  static const String removedMessage = 'Immobile rimosso';

  @override
  State<PropertyDetailsView> createState() => _PropertyDetailsViewState();
}

class _PropertyDetailsViewState extends State<PropertyDetailsView> {
  late PropertyData _property = widget.property;
  bool _removing = false;
  bool _generating = false;

  /// Starts UC_GCI_15 for the property; the button is disabled, with a
  /// progress bar, until the summary arrives. Data completed from the
  /// warning of flow 2.a1 are shown.
  Future<void> _generateSheet() async {
    void answered() {
      if (mounted) {
        setState(() => _generating = false);
      }
    }

    setState(() => _generating = true);
    try {
      final PropertyData? saved = await openSheetGeneration(
        context,
        widget.citizenGui,
        _property,
        onAnswered: answered,
      );
      if (saved != null && mounted) {
        setState(() => _property = saved);
      }
    } finally {
      answered();
    }
  }

  Future<void> _edit() async {
    final PropertyData? saved = await Navigator.of(context).push(
      MaterialPageRoute<PropertyData>(
        builder: (BuildContext context) => PropertyFormView(
          citizenGui: widget.citizenGui,
          property: _property,
        ),
      ),
    );
    if (saved != null && mounted) {
      setState(() => _property = saved);
    }
  }

  Future<void> _editConsumption() async {
    final PropertyData? saved = await openConsumption(
      context,
      widget.citizenGui,
      _property,
    );
    if (saved != null && mounted) {
      setState(() => _property = saved);
    }
  }

  Future<void> _remove() async {
    final bool confirmed =
        await showDialog<bool>(
          context: context,
          builder: (BuildContext context) => AlertDialog(
            title: const Text(PropertyDetailsView.confirmTitle),
            content: const Text(PropertyDetailsView.confirmText),
            actions: <Widget>[
              TextButton(
                onPressed: () => Navigator.of(context).pop(false),
                child: const Text(PropertyDetailsView.cancelLabel),
              ),
              TextButton(
                onPressed: () => Navigator.of(context).pop(true),
                child: const Text(PropertyDetailsView.removeLabel),
              ),
            ],
          ),
        ) ??
        false;
    if (!confirmed || !mounted) {
      return;
    }
    setState(() => _removing = true);
    try {
      await widget.citizenGui.removeProperty(_property.id);
      if (!mounted) {
        return;
      }
      showOutcome(context, PropertyDetailsView.removedMessage);
      Navigator.of(context).pop();
    } on ApiException catch (error) {
      if (mounted) {
        showOutcome(context, error.message, isError: true);
      }
    } finally {
      if (mounted) {
        setState(() => _removing = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final PropertyData property = _property;
    String value(double? number, String unit) => number == null
        ? PropertyDetailsView.missingLabel
        : '${formatNumber(number)} $unit';
    String choice(String? text) =>
        text == null ? PropertyDetailsView.missingLabel : capitalize(text);

    // The bottom padding keeps the buttons clear of the "Assistente" button.
    return Scaffold(
      appBar: AppBar(title: const Text(PropertyDetailsView.title)),
      floatingActionButton: const AssistantAccessButton(),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
        children: <Widget>[
          Text(
            property.address,
            style: TextStyle(
              color: colors.textPrimary,
              fontSize: 18,
              height: 24 / 18,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Column(
                children: <Widget>[
                  for (final (String label, String text) in <(String, String)>[
                    (
                      PropertyDetailsView.roofTypeLabel,
                      choice(property.roofType),
                    ),
                    (
                      PropertyDetailsView.roofOrientationLabel,
                      choice(property.roofOrientation),
                    ),
                    (
                      PropertyDetailsView.availableAreaLabel,
                      value(property.availableArea, 'm²'),
                    ),
                    (
                      PropertyDetailsView.contractedPowerLabel,
                      value(property.contractedPower, 'kW'),
                    ),
                    (
                      PropertyDetailsView.annualConsumptionLabel,
                      value(property.annualConsumption, 'kWh/anno'),
                    ),
                  ])
                    ListTile(
                      dense: true,
                      title: Text(label),
                      trailing: Text(text),
                    ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 24),
          OutlinedButton.icon(
            onPressed: _removing ? null : _edit,
            icon: const Icon(Icons.edit_outlined),
            label: const Text(PropertyDetailsView.editLabel),
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _removing ? null : _editConsumption,
            icon: const Icon(Icons.bolt_outlined),
            label: Text(consumptionButtonLabel(property)),
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _removing ? null : _remove,
            icon: const Icon(Icons.delete_outline),
            label: const Text(PropertyDetailsView.removeLabel),
          ),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: _removing || _generating ? null : _generateSheet,
            child: const Text(PropertyDetailsView.generateSheetLabel),
          ),
          if (_generating) ...<Widget>[
            const SizedBox(height: 8),
            const LinearProgressIndicator(),
          ],
        ],
      ),
    );
  }
}
