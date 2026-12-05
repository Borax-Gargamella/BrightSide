import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'citizen_gui.dart';
import 'energy_sheet_view.dart';
import 'my_properties_view.dart';
import 'property_details_view.dart';
import 'property_form_view.dart';

/// Summary of the data of a property and generation of its energy sheet
/// (UC_GCI_15, steps 2-4; SD_GCI_15).
///
/// Opened by [openSheetGeneration] when the data are complete. "Genera
/// scheda" ([confirmGeneration]) saves the sheet: while the request runs it
/// shows [LoadingIndicator] and both buttons are disabled; then the success
/// message and the confirmation (4.6-4.7), or the error with "Riprova" (flow
/// 4.b1, or PVGIS that does not answer). "Annulla" ([selectCancel]) goes back
/// to "I miei immobili" without calling the server (flow 3.a1-3.a2).
class EnergySheetGenerationView extends StatefulWidget {
  const EnergySheetGenerationView({
    super.key,
    required this.citizenGui,
    required this.property,
  });

  /// Saves the energy sheet.
  final CitizenGUI citizenGui;

  /// The data of the summary (`SheetGenerationSummary.propertyData`).
  final PropertyData property;

  /// Title of the page.
  static const String title = 'Scheda Energetica';

  /// Heading of the summary.
  static const String summaryHeading = 'RIEPILOGO DATI REGISTRATI';

  /// Label of the address in the summary.
  static const String addressLabel = 'Indirizzo';

  /// Labels of the data of the property, by the JSON key of the API (also the
  /// names in `fields` of an `INVALID_DATA` error).
  static const Map<String, String> fieldLabels = <String, String>{
    'address': addressLabel,
    'roofType': PropertyDetailsView.roofTypeLabel,
    'roofOrientation': PropertyDetailsView.roofOrientationLabel,
    'availableArea': PropertyDetailsView.availableAreaLabel,
    'contractedPower': PropertyDetailsView.contractedPowerLabel,
    'annualConsumption': PropertyDetailsView.annualConsumptionLabel,
  };

  /// Button that saves the sheet.
  static const String generateLabel = 'Genera scheda';

  /// Button that cancels the generation.
  static const String cancelLabel = 'Annulla';

  /// Shown while the sheet is saved.
  static const String savingMessage = 'Generazione della scheda in corso…';

  /// Heading of the confirmation (mockup, page 3).
  static const String doneHeading = 'OPERAZIONE COMPLETATA';

  /// Button of the confirmation that goes back to the list.
  static const String backToListLabel = 'Torna a I miei immobili';

  /// Button of the confirmation that opens the saved sheet.
  static const String showSheetLabel = 'Vedi la scheda';

  /// Line of the confirmation under the message.
  static String linkedTo(String address) =>
      'Associata all\'immobile $address e al tuo profilo.';

  @override
  State<EnergySheetGenerationView> createState() =>
      EnergySheetGenerationViewState();
}

/// What [EnergySheetGenerationView] shows.
enum _Phase { summary, saving, saved, failed }

/// State of [EnergySheetGenerationView], with the methods of SD_GCI_15.
class EnergySheetGenerationViewState extends State<EnergySheetGenerationView> {
  _Phase _phase = _Phase.summary;
  String _message = '';
  String _address = '';
  int? _savedId;

  /// Step 3: saves the sheet and shows the outcome (3.1-4.7, 4.b1-4.b2).
  Future<void> confirmGeneration() async {
    if (_phase == _Phase.saving) {
      return;
    }
    setState(() => _phase = _Phase.saving);
    try {
      final EnergySheetSaved saved = await widget.citizenGui
          .generateEnergySheet(widget.property.id);
      if (mounted) {
        _address = widget.property.address;
        _savedId = saved.energySheetId;
        showMessage(saved.message);
      }
    } on ApiException catch (error) {
      if (mounted) {
        showError(_errorText(error));
      }
    }
  }

  /// 4.b2: shows [message] with "Riprova" in place of the summary.
  void showError(String message) {
    setState(() {
      _phase = _Phase.failed;
      _message = message;
    });
  }

  /// 4.6: shows [message] in a SnackBar and the confirmation in the page.
  void showMessage(String message) {
    setState(() {
      _phase = _Phase.saved;
      _message = message;
    });
    showOutcome(context, message);
  }

  /// 3.a1: goes back to "I miei immobili", saving nothing.
  void selectCancel() => MyPropertiesView.redirectToUserArea(context);

  static String _errorText(ApiException error) {
    if (error.fields.isEmpty) {
      return error.message;
    }
    final String labels = error.fields
        .map((String field) => EnergySheetGenerationView.fieldLabels[field])
        .whereType<String>()
        .join(', ');
    return labels.isEmpty
        ? error.message
        : '${error.message}\n${MyPropertiesView.missingDataIntro} $labels';
  }

  @override
  Widget build(BuildContext context) {
    final Widget body = switch (_phase) {
      _Phase.summary || _Phase.saving => _summaryPage(),
      _Phase.saved => showConfirmation(),
      _Phase.failed => _errorPage(),
    };
    return Scaffold(
      appBar: AppBar(title: const Text(EnergySheetGenerationView.title)),
      floatingActionButton: const AssistantAccessButton(),
      body: body,
    );
  }

  Widget _summaryPage() {
    final bool saving = _phase == _Phase.saving;
    // The bottom padding keeps the buttons clear of the "Assistente" button.
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        showDataSummary(widget.property),
        const SizedBox(height: 24),
        if (saving) ...<Widget>[
          const LoadingIndicator(),
          const SizedBox(height: 8),
          const Text(
            EnergySheetGenerationView.savingMessage,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 16),
        ],
        FilledButton(
          onPressed: saving ? null : confirmGeneration,
          child: const Text(EnergySheetGenerationView.generateLabel),
        ),
        const SizedBox(height: 12),
        OutlinedButton(
          onPressed: saving ? null : selectCancel,
          child: const Text(EnergySheetGenerationView.cancelLabel),
        ),
      ],
    );
  }

  /// 2.3: the summary of the data of the property (step 2).
  Widget showDataSummary(PropertyData propertyData) {
    final BrightSideColors colors = BrightSideColors.of(context);
    String number(double? value, String unit) =>
        value == null ? '' : '${formatNumber(value)} $unit';
    final List<(String, String)> rows = <(String, String)>[
      (EnergySheetGenerationView.addressLabel, propertyData.address),
      (
        PropertyDetailsView.roofTypeLabel,
        capitalize(propertyData.roofType ?? ''),
      ),
      (
        PropertyDetailsView.roofOrientationLabel,
        capitalize(propertyData.roofOrientation ?? ''),
      ),
      (
        PropertyDetailsView.availableAreaLabel,
        number(propertyData.availableArea, 'm²'),
      ),
      (
        PropertyDetailsView.contractedPowerLabel,
        number(propertyData.contractedPower, 'kW'),
      ),
      (
        PropertyDetailsView.annualConsumptionLabel,
        number(propertyData.annualConsumption, 'kWh/anno'),
      ),
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: <Widget>[
        Text(
          EnergySheetGenerationView.summaryHeading,
          style: TextStyle(
            color: colors.textPrimary,
            fontSize: 14,
            fontWeight: FontWeight.w700,
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: Column(
              children: <Widget>[
                for (final (String label, String value) in rows)
                  ListTile(
                    dense: true,
                    title: Text(label),
                    subtitle: Text(
                      value,
                      style: TextStyle(
                        color: colors.textPrimary,
                        fontSize: 15,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }

  /// 4.7: the confirmation that the sheet was saved (mockup, page 3).
  Widget showConfirmation() {
    final BrightSideColors colors = BrightSideColors.of(context);
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 32, 16, 96),
      children: <Widget>[
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              children: <Widget>[
                Icon(Icons.check_circle_outline, color: colors.textPrimary),
                const SizedBox(height: 8),
                Text(
                  EnergySheetGenerationView.doneHeading,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: colors.textPrimary,
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  _message,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: colors.textPrimary,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  EnergySheetGenerationView.linkedTo(_address),
                  textAlign: TextAlign.center,
                  style: TextStyle(color: colors.textSecondary),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        FilledButton(
          onPressed: selectCancel,
          child: const Text(EnergySheetGenerationView.backToListLabel),
        ),
        if (_savedId case final int id) ...<Widget>[
          const SizedBox(height: 12),
          OutlinedButton(
            onPressed: () => openEnergySheet(context, widget.citizenGui, id),
            child: const Text(EnergySheetGenerationView.showSheetLabel),
          ),
        ],
      ],
    );
  }

  Widget _errorPage() {
    return Column(
      mainAxisAlignment: MainAxisAlignment.center,
      children: <Widget>[
        ErrorMessage(message: _message, onRetry: confirmGeneration),
        TextButton(
          onPressed: selectCancel,
          child: const Text(EnergySheetGenerationView.cancelLabel),
        ),
      ],
    );
  }
}

/// Starts UC_GCI_15 for [property] (steps 1-2, `selectProperty`): asks the
/// summary and opens [EnergySheetGenerationView] with it. Incomplete data
/// show [MyPropertiesView.showIncompleteDataWarning] (flow 2.a1); any other
/// error is shown in a SnackBar. [onAnswered] is called when the summary
/// request ends, so that the caller can stop its progress indicator.
///
/// Returns the property as saved from the warning, when the citizen
/// completed its data there; null otherwise.
Future<PropertyData?> openSheetGeneration(
  BuildContext context,
  CitizenGUI gui,
  PropertyData property, {
  VoidCallback? onAnswered,
}) async {
  final SheetGenerationSummary summary;
  try {
    summary = await gui.startSheetGeneration(property.id);
  } on ApiException catch (error) {
    onAnswered?.call();
    if (!context.mounted) {
      return null;
    }
    if (error.fields.isNotEmpty) {
      return MyPropertiesView.showIncompleteDataWarning(
        context,
        gui,
        property,
        error,
      );
    }
    showOutcome(context, error.message, isError: true);
    return null;
  }
  onAnswered?.call();
  if (context.mounted) {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (BuildContext context) => EnergySheetGenerationView(
          citizenGui: gui,
          property: summary.propertyData,
        ),
      ),
    );
  }
  return null;
}
