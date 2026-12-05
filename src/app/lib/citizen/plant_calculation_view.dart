import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'citizen_gui.dart';
import 'my_properties_view.dart';

/// Photovoltaic system suggested for a property (RF_GCI_7, issue #51).
///
/// Opened from the property card with "Calcola impianto". While PVGIS
/// answers it shows [LoadingIndicator] with [waitingMessage]; then the size
/// in kWp, the yearly production, what limited the size and the note. Data
/// missing in the property are listed in plain words; any other error is
/// shown with "Riprova".
class PlantCalculationView extends StatefulWidget {
  const PlantCalculationView({
    super.key,
    required this.citizenGui,
    required this.property,
  });

  /// Asks the backend for the calculation.
  final CitizenGUI citizenGui;

  /// The property the system is for.
  final PropertyData property;

  /// Title of the page.
  static const String title = 'Calcolo impianto';

  /// Shown while PVGIS answers.
  static const String waitingMessage =
      'Calcolo in corso, può richiedere qualche secondo';

  /// Explains a size decided by the consumption.
  static const String limitedByConsumption =
      'Dimensionato sui tuoi consumi annui';

  /// Explains a size decided by the roof.
  static const String limitedByRoof =
      'Limitato dalla superficie disponibile del tetto';

  /// First line of the missing data message.
  static const String missingDataMessage =
      'Per il calcolo mancano alcuni dati dell\'immobile:';

  /// Label of each property field the calculation needs.
  static const Map<String, String> fieldLabels = <String, String>{
    'roofType': 'tipologia del tetto',
    'roofOrientation': 'orientamento del tetto',
    'availableArea': 'superficie disponibile',
    'annualConsumption': 'consumi annui',
    'latitude': 'posizione dell\'immobile',
    'longitude': 'posizione dell\'immobile',
  };

  @override
  State<PlantCalculationView> createState() => _PlantCalculationViewState();
}

class _PlantCalculationViewState extends State<PlantCalculationView> {
  late Future<PlantResult> _result = _calculate();

  Future<PlantResult> _calculate() =>
      widget.citizenGui.calculatePlant(widget.property.id);

  void _retry() {
    setState(() {
      _result = _calculate();
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text(PlantCalculationView.title)),
      floatingActionButton: const AssistantAccessButton(),
      body: FutureBuilder<PlantResult>(
        future: _result,
        builder: (BuildContext context, AsyncSnapshot<PlantResult> snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: <Widget>[
                LoadingIndicator(),
                SizedBox(height: 16),
                Text(
                  PlantCalculationView.waitingMessage,
                  textAlign: TextAlign.center,
                ),
              ],
            );
          }
          final Object? error = snapshot.error;
          if (error != null) {
            return _error(error);
          }
          return _ResultCard(
            address: widget.property.address,
            result: snapshot.requireData,
          );
        },
      ),
    );
  }

  Widget _error(Object error) {
    if (error is ApiException && error.fields.isNotEmpty) {
      final List<String> missing = <String>{
        for (final String field in error.fields)
          PlantCalculationView.fieldLabels[field] ?? field,
      }.toList();
      return ErrorMessage(
        message:
            '${PlantCalculationView.missingDataMessage} ${missing.join(', ')}',
      );
    }
    return ErrorMessage(
      message: error is ApiException
          ? error.message
          : ApiClient.systemErrorMessage,
      onRetry: _retry,
    );
  }
}

class _ResultCard extends StatelessWidget {
  const _ResultCard({required this.address, required this.result});

  final String address;
  final PlantResult result;

  @override
  Widget build(BuildContext context) {
    final String? note = result.note;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 24, 16, 96),
      children: <Widget>[
        Text(address, style: const TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                const Text('Impianto consigliato'),
                const SizedBox(height: 4),
                Text(
                  '${formatNumber(result.systemSize)} kWp',
                  style: const TextStyle(
                    fontSize: 32,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 12),
                Text(
                  'Produzione stimata: '
                  '${formatNumber(result.estimatedProduction.roundToDouble())} '
                  'kWh/anno',
                ),
                const SizedBox(height: 4),
                Text(
                  result.limitedBy == 'roof'
                      ? PlantCalculationView.limitedByRoof
                      : PlantCalculationView.limitedByConsumption,
                ),
                if (note != null) ...<Widget>[
                  const SizedBox(height: 12),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      const Icon(Icons.info_outline, size: 20),
                      const SizedBox(width: 8),
                      Expanded(child: Text(note)),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// Opens [PlantCalculationView] for [property].
Future<void> openPlantCalculation(
  BuildContext context,
  CitizenGUI gui,
  PropertyData property,
) {
  return Navigator.of(context).push<void>(
    MaterialPageRoute<void>(
      builder: (BuildContext context) =>
          PlantCalculationView(citizenGui: gui, property: property),
    ),
  );
}
