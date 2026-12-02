import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'citizen_gui.dart';

/// Form that adds a property or changes one (RF_GCI_1, issue #15).
///
/// Address and municipality are required; roof type and orientation, area
/// and contracted power may be filled in later (UC_GCI_15 2.a1). The
/// "Comune" list comes from [CitizenGUI.listMunicipalities]. Saving pops the
/// page with the saved [PropertyData]; the errors of the API go under their
/// fields.
class PropertyFormView extends StatefulWidget {
  /// Creates the form; with [property] it changes that property, otherwise it
  /// adds a new one.
  const PropertyFormView({required this.citizenGui, this.property, super.key});

  /// Reads the municipalities and saves the property.
  final CitizenGUI citizenGui;

  /// The property to change, or null for a new one.
  final PropertyData? property;

  /// Titles of the page.
  static const String addTitle = 'Nuovo immobile';
  static const String editTitle = 'Modifica immobile';

  /// Labels of the fields; the asterisk marks the required ones.
  static const String addressLabel = 'Indirizzo *';
  static const String municipalityLabel = 'Comune *';
  static const String roofTypeLabel = 'Tipologia del tetto';
  static const String roofOrientationLabel = 'Orientamento del tetto';
  static const String availableAreaLabel = 'Superficie disponibile (m²)';
  static const String contractedPowerLabel = 'Potenza impegnata (kW)';

  /// Label of the save button.
  static const String saveLabel = 'Salva';

  /// Item of the roof lists for "not filled in".
  static const String notFilledInLabel = 'Da inserire';

  /// Messages.
  static const String savedMessage = 'Immobile salvato';
  static const String requiredFieldMessage = 'Campo obbligatorio';
  static const String positiveNumberMessage =
      'Inserire un numero maggiore di zero';

  /// Keys of the fields and of the button, used by the tests.
  static const Key addressFieldKey = ValueKey<String>('property-address');
  static const Key municipalityFieldKey = ValueKey<String>(
    'property-municipality',
  );
  static const Key roofTypeFieldKey = ValueKey<String>('property-roof-type');
  static const Key roofOrientationFieldKey = ValueKey<String>(
    'property-roof-orientation',
  );
  static const Key availableAreaFieldKey = ValueKey<String>('property-area');
  static const Key contractedPowerFieldKey = ValueKey<String>('property-power');
  static const Key saveKey = ValueKey<String>('property-save');

  @override
  State<PropertyFormView> createState() => _PropertyFormViewState();
}

class _PropertyFormViewState extends State<PropertyFormView> {
  late final TextEditingController _address = TextEditingController(
    text: widget.property?.address ?? '',
  );
  late final TextEditingController _area = TextEditingController(
    text: _editable(widget.property?.availableArea),
  );
  late final TextEditingController _power = TextEditingController(
    text: _editable(widget.property?.contractedPower),
  );
  late int? _municipalityId = widget.property?.municipalityId;
  late String? _roofType = widget.property?.roofType;
  late String? _roofOrientation = widget.property?.roofOrientation;
  late Future<List<MunicipalityData>> _municipalities;
  bool _saving = false;

  /// Errors under the fields, by JSON key of the API (`address`, ...).
  Map<String, String> _errors = <String, String>{};

  @override
  void initState() {
    super.initState();
    _loadMunicipalities();
  }

  @override
  void dispose() {
    _address.dispose();
    _area.dispose();
    _power.dispose();
    super.dispose();
  }

  void _loadMunicipalities() {
    _municipalities = widget.citizenGui.listMunicipalities();
  }

  Future<void> _save() async {
    final Map<String, String> errors = <String, String>{};
    final String address = _address.text.trim();
    if (address.isEmpty) {
      errors['address'] = PropertyFormView.requiredFieldMessage;
    }
    final int? municipalityId = _municipalityId;
    if (municipalityId == null) {
      errors['municipalityId'] = PropertyFormView.requiredFieldMessage;
    }
    final (bool areaValid, double? area) = _number(_area.text);
    if (!areaValid) {
      errors['availableArea'] = PropertyFormView.positiveNumberMessage;
    }
    final (bool powerValid, double? power) = _number(_power.text);
    if (!powerValid) {
      errors['contractedPower'] = PropertyFormView.positiveNumberMessage;
    }
    setState(() => _errors = errors);
    if (errors.isNotEmpty || municipalityId == null) {
      return;
    }

    final PropertyInput data = PropertyInput(
      address: address,
      municipalityId: municipalityId,
      roofType: _roofType,
      roofOrientation: _roofOrientation,
      availableArea: area,
      contractedPower: power,
    );
    final PropertyData? property = widget.property;
    setState(() => _saving = true);
    try {
      final PropertyData saved = property == null
          ? await widget.citizenGui.addProperty(data)
          : await widget.citizenGui.updateProperty(property.id, data);
      if (!mounted) {
        return;
      }
      showOutcome(context, PropertyFormView.savedMessage);
      Navigator.of(context).pop(saved);
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      final Map<String, String> fields = fieldErrors(error);
      setState(() => _errors = fields);
      if (fields.isEmpty) {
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
      appBar: AppBar(
        title: Text(
          widget.property == null
              ? PropertyFormView.addTitle
              : PropertyFormView.editTitle,
        ),
      ),
      floatingActionButton: const AssistantAccessButton(),
      body: FutureBuilder<List<MunicipalityData>>(
        future: _municipalities,
        builder:
            (
              BuildContext context,
              AsyncSnapshot<List<MunicipalityData>> snapshot,
            ) {
              if (snapshot.connectionState != ConnectionState.done) {
                return const LoadingIndicator();
              }
              if (snapshot.hasError) {
                final Object? error = snapshot.error;
                return ErrorMessage(
                  message: error is ApiException
                      ? error.message
                      : ApiClient.systemErrorMessage,
                  onRetry: () => setState(_loadMunicipalities),
                );
              }
              return _form(snapshot.data ?? <MunicipalityData>[]);
            },
      ),
    );
  }

  Widget _form(List<MunicipalityData> municipalities) {
    InputDecoration decoration(String label, String key) => InputDecoration(
      labelText: label,
      errorText: _errors[key],
      errorMaxLines: 2,
      border: const OutlineInputBorder(),
    );
    // A municipality that is not in the list any more is not preselected.
    final int? municipalityId =
        municipalities.any((MunicipalityData m) => m.id == _municipalityId)
        ? _municipalityId
        : null;
    const SizedBox gap = SizedBox(height: 16);
    const TextInputType decimal = TextInputType.numberWithOptions(
      decimal: true,
    );

    // The bottom padding keeps the button clear of the "Assistente" button.
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        TextField(
          key: PropertyFormView.addressFieldKey,
          controller: _address,
          enabled: !_saving,
          textInputAction: TextInputAction.next,
          decoration: decoration(PropertyFormView.addressLabel, 'address'),
        ),
        gap,
        DropdownButtonFormField<int>(
          key: PropertyFormView.municipalityFieldKey,
          initialValue: municipalityId,
          isExpanded: true,
          decoration: decoration(
            PropertyFormView.municipalityLabel,
            'municipalityId',
          ),
          onChanged: _saving
              ? null
              : (int? id) => setState(() => _municipalityId = id),
          items: <DropdownMenuItem<int>>[
            for (final MunicipalityData municipality in municipalities)
              DropdownMenuItem<int>(
                value: municipality.id,
                child: Text(municipality.label),
              ),
          ],
        ),
        gap,
        _choice(
          PropertyFormView.roofTypeFieldKey,
          decoration(PropertyFormView.roofTypeLabel, 'roofType'),
          RoofValues.types,
          _roofType,
          (String? value) => setState(() => _roofType = value),
        ),
        gap,
        _choice(
          PropertyFormView.roofOrientationFieldKey,
          decoration(PropertyFormView.roofOrientationLabel, 'roofOrientation'),
          RoofValues.orientations,
          _roofOrientation,
          (String? value) => setState(() => _roofOrientation = value),
        ),
        gap,
        TextField(
          key: PropertyFormView.availableAreaFieldKey,
          controller: _area,
          enabled: !_saving,
          keyboardType: decimal,
          decoration: decoration(
            PropertyFormView.availableAreaLabel,
            'availableArea',
          ),
        ),
        gap,
        TextField(
          key: PropertyFormView.contractedPowerFieldKey,
          controller: _power,
          enabled: !_saving,
          keyboardType: decimal,
          decoration: decoration(
            PropertyFormView.contractedPowerLabel,
            'contractedPower',
          ),
        ),
        const SizedBox(height: 24),
        FilledButton(
          key: PropertyFormView.saveKey,
          onPressed: _saving ? null : _save,
          child: _saving
              ? const SizedBox.square(
                  dimension: 22,
                  child: CircularProgressIndicator(strokeWidth: 2.5),
                )
              : const Text(PropertyFormView.saveLabel),
        ),
      ],
    );
  }

  /// A list of [values] plus "Da inserire" (null).
  Widget _choice(
    Key key,
    InputDecoration decoration,
    List<String> values,
    String? value,
    ValueChanged<String?> onChanged,
  ) {
    return DropdownButtonFormField<String?>(
      key: key,
      initialValue: values.contains(value) ? value : null,
      isExpanded: true,
      decoration: decoration,
      onChanged: _saving ? null : onChanged,
      items: <DropdownMenuItem<String?>>[
        const DropdownMenuItem<String?>(
          child: Text(PropertyFormView.notFilledInLabel),
        ),
        for (final String option in values)
          DropdownMenuItem<String?>(
            value: option,
            child: Text(capitalize(option)),
          ),
      ],
    );
  }
}

/// "A falda", "Sud-est": the value with a capital first letter.
String capitalize(String value) =>
    value.isEmpty ? value : value[0].toUpperCase() + value.substring(1);

/// The number as the citizen edits it: "30", "25,5"; empty when null.
String _editable(double? value) {
  if (value == null) {
    return '';
  }
  return value == value.roundToDouble()
      ? value.toStringAsFixed(0)
      : value.toString().replaceFirst('.', ',');
}

/// Reads an optional number > 0 written with a comma or a dot: `(true, null)`
/// when empty, `(false, null)` when it is not a number > 0.
(bool, double?) _number(String text) {
  final String trimmed = text.trim();
  if (trimmed.isEmpty) {
    return (true, null);
  }
  final double? value = double.tryParse(trimmed.replaceFirst(',', '.'));
  if (value == null || !value.isFinite || value <= 0) {
    return (false, null);
  }
  return (true, value);
}
