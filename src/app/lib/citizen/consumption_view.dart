import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'citizen_gui.dart';
import 'my_properties_view.dart';
import 'property_details_view.dart';

/// Yearly consumption of a property (RF_GCI_2, issue #16).
///
/// Opened from the property details ([PropertyDetailsView]) and from the
/// property card with "Inserisci consumi" or "Modifica consumi". On success it
/// closes and returns the property with the new value; the errors of the API
/// go under the field or in a message.
class ConsumptionView extends StatefulWidget {
  const ConsumptionView({
    super.key,
    required this.citizenGui,
    required this.property,
  });

  /// Saves the consumption.
  final CitizenGUI citizenGui;

  /// The property whose consumption is changed.
  final PropertyData property;

  /// Title of the page.
  static const String title = 'Consumi annui';

  /// Label of the field.
  static const String fieldLabel = 'Consumi annui (kWh)';

  /// Hint under the field.
  static const String hint = 'Lo trovi nella bolletta, alla voce consumo annuo';

  /// Label of the save button.
  static const String saveLabel = 'Salva';

  /// Shown when the field is empty or is not a number.
  static const String notANumberMessage =
      'Inserisci un numero, ad esempio 3200';

  /// Shown after the consumption is saved (SC_GCI_1).
  static const String successMessage =
      'Dati dell\'immobile aggiornati con successo';

  /// Key of the field, used by the tests.
  static const Key fieldKey = ValueKey<String>('consumption-field');

  @override
  State<ConsumptionView> createState() => _ConsumptionViewState();
}

class _ConsumptionViewState extends State<ConsumptionView> {
  late final TextEditingController _value = TextEditingController(
    text: _initialText(widget.property.annualConsumption),
  );
  String? _error;
  bool _saving = false;

  static String _initialText(double? value) {
    if (value == null) {
      return '';
    }
    return value == value.roundToDouble()
        ? value.toStringAsFixed(0)
        : value.toString().replaceAll('.', ',');
  }

  @override
  void dispose() {
    _value.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final double? value = double.tryParse(
      _value.text.trim().replaceAll(' ', '').replaceAll(',', '.'),
    );
    if (value == null || !value.isFinite) {
      setState(() => _error = ConsumptionView.notANumberMessage);
      return;
    }
    setState(() {
      _error = null;
      _saving = true;
    });
    try {
      final PropertyData saved = await widget.citizenGui.updateConsumption(
        widget.property.id,
        value,
      );
      if (!mounted) {
        return;
      }
      showOutcome(context, ConsumptionView.successMessage);
      Navigator.of(context).pop(saved);
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      final String? fieldError = fieldErrors(error)['annualConsumption'];
      setState(() => _error = fieldError);
      if (fieldError == null) {
        showOutcome(context, error.message, isError: true);
      }
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text(ConsumptionView.title)),
      floatingActionButton: const AssistantAccessButton(),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 24, 16, 96),
        children: <Widget>[
          Text(
            widget.property.address,
            style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 16),
          TextField(
            key: ConsumptionView.fieldKey,
            controller: _value,
            enabled: !_saving,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: ConsumptionView.fieldLabel,
              helperText: ConsumptionView.hint,
              helperMaxLines: 2,
              errorText: _error,
              errorMaxLines: 2,
              border: const OutlineInputBorder(),
            ),
            onSubmitted: (_) => _save(),
          ),
          const SizedBox(height: 24),
          if (_saving)
            const LoadingIndicator()
          else
            FilledButton(
              onPressed: _save,
              child: const Text(ConsumptionView.saveLabel),
            ),
        ],
      ),
    );
  }
}

/// Opens [ConsumptionView] for [property] and returns the saved property, or
/// null when the citizen goes back without saving.
Future<PropertyData?> openConsumption(
  BuildContext context,
  CitizenGUI gui,
  PropertyData property,
) {
  return Navigator.of(context).push<PropertyData>(
    MaterialPageRoute<PropertyData>(
      builder: (BuildContext context) =>
          ConsumptionView(citizenGui: gui, property: property),
    ),
  );
}

/// Label of the button that opens [ConsumptionView] from the details or the
/// card of a property.
String consumptionButtonLabel(PropertyData property) =>
    property.annualConsumption == null
    ? MyPropertiesView.insertConsumptionLabel
    : MyPropertiesView.editConsumptionLabel;
