import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'citizen_gui.dart';
import 'consumption_view.dart';
import 'energy_sheet_generation_view.dart';
import 'energy_sheet_view.dart';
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
/// "Schede energetiche" lists the energy sheets of the property when opened;
/// a tap on one opens [EnergySheetView].
class PropertyDetailsView extends StatefulWidget {
  const PropertyDetailsView({
    required this.citizenGui,
    required this.property,
    this.userGui,
    super.key,
  });

  /// Changes and deletes the property.
  final CitizenGUI citizenGui;

  /// Clears the session when the token has expired while the energy sheet
  /// starts or is generated (401).
  final UserGUI? userGui;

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

  /// Title of the list of the energy sheets of the property (issue #48).
  static const String sheetsTitle = 'Schede energetiche';

  /// Shown when the property has no energy sheet.
  static const String noSheetsMessage = 'Nessuna scheda energetica generata';

  /// Title of a sheet in the list: "Scheda del 26/11/2026".
  static String sheetLabel(DateTime date) => 'Scheda del ${formatDate(date)}';

  @override
  State<PropertyDetailsView> createState() => _PropertyDetailsViewState();
}

class _PropertyDetailsViewState extends State<PropertyDetailsView> {
  late PropertyData _property = widget.property;
  bool _removing = false;
  bool _generating = false;

  /// The energy sheets of the property, read when the list is opened.
  Future<List<EnergySheetSummary>>? _sheets;

  void _loadSheets() {
    final int propertyId = _property.id;
    final Future<List<EnergySheetSummary>> sheets = widget.citizenGui
        .listEnergySheets()
        .then(
          (List<EnergySheetSummary> all) => all
              .where(
                (EnergySheetSummary sheet) => sheet.propertyId == propertyId,
              )
              .toList(),
        );
    // The list subscribes at the next frame: an error that arrives first is
    // still shown there, not reported as unhandled.
    sheets.ignore();
    setState(() {
      _sheets = sheets;
    });
  }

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
        userGui: widget.userGui,
        onAnswered: answered,
      );
      if (saved != null && mounted) {
        setState(() => _property = saved);
      }
    } finally {
      answered();
    }
    // A sheet may have been saved before the citizen came back here.
    if (mounted && _sheets != null) {
      _loadSheets();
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

  Widget _sheetList() {
    final Future<List<EnergySheetSummary>>? sheets = _sheets;
    if (sheets == null) {
      return const SizedBox.shrink();
    }
    return FutureBuilder<List<EnergySheetSummary>>(
      future: sheets,
      builder:
          (
            BuildContext context,
            AsyncSnapshot<List<EnergySheetSummary>> state,
          ) {
            if (state.connectionState != ConnectionState.done) {
              return const Padding(
                padding: EdgeInsets.all(16),
                child: LoadingIndicator(),
              );
            }
            final Object? error = state.error;
            if (error != null) {
              return ErrorMessage(
                message: error is ApiException
                    ? error.message
                    : ApiClient.systemErrorMessage,
                onRetry: _loadSheets,
              );
            }
            final List<EnergySheetSummary> list = state.requireData;
            if (list.isEmpty) {
              return const ListTile(
                title: Text(PropertyDetailsView.noSheetsMessage),
              );
            }
            return Column(
              children: <Widget>[
                for (final EnergySheetSummary sheet in list)
                  ListTile(
                    title: Text(
                      PropertyDetailsView.sheetLabel(sheet.generationDate),
                    ),
                    subtitle: Text('${formatNumber(sheet.systemSize)} kWp'),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () =>
                        openEnergySheet(context, widget.citizenGui, sheet.id),
                  ),
              ],
            );
          },
    );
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
          const SizedBox(height: 16),
          Card(
            clipBehavior: Clip.antiAlias,
            child: ExpansionTile(
              leading: const Icon(Icons.description_outlined),
              title: const Text(PropertyDetailsView.sheetsTitle),
              onExpansionChanged: (bool open) {
                if (open && _sheets == null) {
                  _loadSheets();
                }
              },
              children: <Widget>[_sheetList()],
            ),
          ),
        ],
      ),
    );
  }
}
