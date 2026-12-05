import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'citizen_gui.dart';
import 'my_properties_view.dart';

/// A saved energy sheet of the citizen (UC_GCI_15, issue #48).
///
/// Opened from the confirmation of [EnergySheetGenerationView] and from the
/// sheets of a property in [PropertyDetailsView]. While the sheet loads it
/// shows [LoadingIndicator], on an error [ErrorMessage] with "Riprova". The
/// date is `GG/MM/AAAA`, the size of the system in kWp, and the data not
/// computed yet (battery, incentives, REC zone) say [notAvailableLabel].
class EnergySheetView extends StatefulWidget {
  const EnergySheetView({
    super.key,
    required this.citizenGui,
    required this.energySheetId,
  });

  /// Reads the sheet.
  final CitizenGUI citizenGui;

  /// Id of the sheet to show.
  final int energySheetId;

  /// Title of the page.
  static const String title = 'Scheda Energetica';

  /// Labels of the data of the sheet.
  static const String generationDateLabel = 'Data di generazione';
  static const String systemSizeLabel = 'Potenza consigliata dell\'impianto';
  static const String batteryBenefitLabel = 'Beneficio della batteria';
  static const String incentivesLabel = 'Incentivi';
  static const String recZoneLabel = 'Zona della comunità energetica';

  /// Shown instead of the data that are empty.
  static const String notAvailableLabel = 'Non disponibile';

  @override
  State<EnergySheetView> createState() => _EnergySheetViewState();
}

class _EnergySheetViewState extends State<EnergySheetView> {
  late Future<EnergySheetDetails> _sheet = _load();

  Future<EnergySheetDetails> _load() =>
      widget.citizenGui.getEnergySheet(widget.energySheetId);

  void _retry() {
    setState(() {
      _sheet = _load();
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text(EnergySheetView.title)),
      floatingActionButton: const AssistantAccessButton(),
      body: FutureBuilder<EnergySheetDetails>(
        future: _sheet,
        builder:
            (BuildContext context, AsyncSnapshot<EnergySheetDetails> state) {
              if (state.connectionState != ConnectionState.done) {
                return const LoadingIndicator();
              }
              final Object? error = state.error;
              if (error != null) {
                return ErrorMessage(
                  message: error is ApiException
                      ? error.message
                      : ApiClient.systemErrorMessage,
                  onRetry: _retry,
                );
              }
              return _SheetDetails(sheet: state.requireData);
            },
      ),
    );
  }
}

class _SheetDetails extends StatelessWidget {
  const _SheetDetails({required this.sheet});

  final EnergySheetDetails sheet;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    String text(String? value) => value ?? EnergySheetView.notAvailableLabel;
    final List<(String, String)> rows = <(String, String)>[
      (EnergySheetView.generationDateLabel, formatDate(sheet.generationDate)),
      (
        EnergySheetView.systemSizeLabel,
        '${formatNumber(sheet.systemSize)} kWp',
      ),
      (EnergySheetView.batteryBenefitLabel, text(sheet.batteryBenefit)),
      (EnergySheetView.incentivesLabel, text(sheet.incentives)),
      (EnergySheetView.recZoneLabel, text(sheet.recZone)),
    ];
    // The bottom padding keeps the data clear of the "Assistente" button.
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        Text(
          sheet.address,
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
}

/// Opens [EnergySheetView] for the sheet [energySheetId].
Future<void> openEnergySheet(
  BuildContext context,
  CitizenGUI gui,
  int energySheetId,
) {
  return Navigator.of(context).push<void>(
    MaterialPageRoute<void>(
      builder: (BuildContext context) =>
          EnergySheetView(citizenGui: gui, energySheetId: energySheetId),
    ),
  );
}
