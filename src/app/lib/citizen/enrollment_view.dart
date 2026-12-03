import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'campaign_details_view.dart';
import 'campaigns_view.dart';
import 'citizen_gui.dart';
import 'empty_state_card.dart';
import 'my_properties_view.dart' show formatNumber;

/// Joining a campaign: the package and the energy sheet of one property in
/// the municipality of the campaign, then "Aderisci" (RF_GCI_5; UI spec,
/// pages 15 and 16).
///
/// With only one package or one energy sheet, it is already selected.
/// Without an energy sheet of a property in that municipality the page says
/// "Genera prima la scheda energetica di un immobile" and links to the
/// "Immobili" tab. An error of the API is shown under "ATTENZIONE!" and the
/// sections named in its `fields` get a red border; the choices stay. After
/// the enrollment the outcome replaces the form, with "Torna alle Campagne".
class EnrollmentView extends StatefulWidget {
  const EnrollmentView({
    super.key,
    required this.citizenGui,
    required this.campaign,
    this.userGui,
    this.onOpenMyProperties,
  });

  /// Label of the link back to the details.
  static const String backLabel = 'Dettaglio Campagna';

  /// Title of the package section.
  static const String packageTitle = '1. Scegli il Pacchetto di Adesione:';

  /// Title of the energy sheet section.
  static const String sheetTitle = '2. Scheda Energetica Allegata:';

  /// Label of the button that joins the campaign.
  static const String joinLabel = 'Aderisci';

  /// Hint under the button while a choice is missing.
  static const String chooseHint =
      'Scegli un pacchetto e una scheda energetica per aderire.';

  /// Title above an error of the API.
  static const String warningTitle = 'ATTENZIONE!';

  /// Heading when no energy sheet can be sent (issue #39).
  static const String noSheetHeading =
      'Genera prima la scheda energetica di un immobile';

  /// Label of the link to the "Immobili" tab.
  static const String openPropertiesLabel = 'Vai ai miei immobili';

  /// Heading of the outcome (UI spec, page 16).
  static const String outcomeTitle = 'ADESIONE REGISTRATA';

  /// Label of the button of the outcome.
  static const String backToCampaignsLabel = 'Torna alle Campagne';

  /// Key of the package section.
  static const Key packageSectionKey = ValueKey<String>('enrollment-packages');

  /// Key of the energy sheet section.
  static const Key sheetSectionKey = ValueKey<String>('enrollment-sheets');

  /// Joins the campaign and reads the energy sheets.
  final CitizenGUI citizenGui;

  /// The campaign to join.
  final CitizenCampaign campaign;

  /// Clears the session when the token has expired (401).
  final UserGUI? userGui;

  /// Opens the "Immobili" tab.
  final VoidCallback? onOpenMyProperties;

  @override
  State<EnrollmentView> createState() => _EnrollmentViewState();
}

class _EnrollmentViewState extends State<EnrollmentView> {
  List<EnergySheetSummary>? _sheets;
  String? _loadError;
  int? _packageId;
  int? _sheetId;
  bool _sending = false;
  String? _error;
  Set<String> _errorFields = <String>{};
  EnrollmentOutcome? _outcome;

  CitizenCampaign get _campaign => widget.campaign;

  @override
  void initState() {
    super.initState();
    if (_campaign.packages.length == 1) {
      _packageId = _campaign.packages.single.id;
    }
    _loadSheets();
  }

  Future<void> _loadSheets() async {
    setState(() {
      _sheets = null;
      _loadError = null;
    });
    try {
      final List<EnergySheetSummary> sheets =
          (await widget.citizenGui.listEnergySheets())
              .where(
                (EnergySheetSummary sheet) =>
                    sheet.municipalityId == _campaign.municipalityId,
              )
              .toList();
      if (!mounted) {
        return;
      }
      setState(() {
        _sheets = sheets;
        if (sheets.length == 1) {
          _sheetId = sheets.single.id;
        }
      });
    } on ApiException catch (error) {
      await _onSessionExpired(error);
      if (mounted) {
        setState(() => _loadError = error.message);
      }
    }
  }

  Future<void> _onSessionExpired(ApiException error) async {
    if (error.code == ApiClient.unauthorizedCode && mounted) {
      await openLoginAfterExpiry(context, widget.userGui, error.message);
    }
  }

  Future<void> _join() async {
    final int? packageId = _packageId;
    final int? sheetId = _sheetId;
    if (packageId == null || sheetId == null || _sending) {
      return;
    }
    setState(() {
      _sending = true;
      _error = null;
      _errorFields = <String>{};
    });
    try {
      final EnrollmentOutcome outcome = await widget.citizenGui.joinCampaign(
        campaignId: _campaign.id,
        packageId: packageId,
        energySheetId: sheetId,
      );
      if (mounted) {
        setState(() {
          _outcome = outcome;
          _sending = false;
        });
      }
    } on ApiException catch (error) {
      await _onSessionExpired(error);
      if (mounted) {
        setState(() {
          _sending = false;
          _error = error.message;
          _errorFields = error.fields.toSet();
        });
      }
    }
  }

  void _openProperties() {
    Navigator.of(context).popUntil((Route<dynamic> route) => route.isFirst);
    widget.onOpenMyProperties?.call();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text(CampaignsView.detailsTitle),
      ),
      floatingActionButton: const AssistantAccessButton(),
      body: _body(context),
    );
  }

  Widget _body(BuildContext context) {
    final EnrollmentOutcome? outcome = _outcome;
    if (outcome != null) {
      return _Outcome(
        campaign: _campaign,
        package: _campaign.packages.firstWhere(
          (CampaignPackage package) => package.id == _packageId,
        ),
        outcome: outcome,
      );
    }
    final Widget back = Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
      child: BackLink(
        label: EnrollmentView.backLabel,
        onTap: () => Navigator.of(context).pop(),
      ),
    );
    final String? loadError = _loadError;
    final List<EnergySheetSummary>? sheets = _sheets;
    if (loadError != null) {
      return Column(
        children: <Widget>[
          back,
          Expanded(
            child: ErrorMessage(message: loadError, onRetry: _loadSheets),
          ),
        ],
      );
    }
    if (sheets == null) {
      return Column(
        children: <Widget>[
          back,
          const Expanded(child: LoadingIndicator()),
        ],
      );
    }
    if (sheets.isEmpty) {
      return Column(
        children: <Widget>[
          back,
          Expanded(
            child: EmptyStateCard(
              icon: Icons.description_outlined,
              eyebrow: 'Nessuna scheda energetica',
              heading: EnrollmentView.noSheetHeading,
              description:
                  'Per aderire serve la scheda energetica di un tuo immobile '
                  'nel ${_campaign.municipalityLabel}.',
              actionLabel: EnrollmentView.openPropertiesLabel,
              onAction: _openProperties,
            ),
          ),
        ],
      );
    }
    return _form(context, back, sheets);
  }

  Widget _form(
    BuildContext context,
    Widget back,
    List<EnergySheetSummary> sheets,
  ) {
    final String? error = _error;
    final bool ready = _packageId != null && _sheetId != null;
    return ListView(
      padding: const EdgeInsets.only(bottom: 96),
      children: <Widget>[
        back,
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: <Widget>[
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Text(
                        _campaign.name,
                        style: TextStyle(
                          color: BrightSideColors.of(context).textPrimary,
                          fontSize: 20,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(height: 4),
                      LabelledValues(
                        values: <(String, String)>[
                          ('Scadenza', formatDate(_campaign.closingDate)),
                          ('Adesioni', _campaign.enrollmentsLabel),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
              if (error != null) ...<Widget>[
                const SizedBox(height: 12),
                _Warning(message: error),
              ],
              const SizedBox(height: 12),
              _Section(
                key: EnrollmentView.packageSectionKey,
                title: EnrollmentView.packageTitle,
                invalid: _errorFields.contains('packageId'),
                children: <Widget>[
                  for (final CampaignPackage package in _campaign.packages)
                    _Choice(
                      label: package.name,
                      detail: package.description,
                      selected: package.id == _packageId,
                      onTap: _sending
                          ? null
                          : () => setState(() => _packageId = package.id),
                    ),
                ],
              ),
              const SizedBox(height: 12),
              _Section(
                key: EnrollmentView.sheetSectionKey,
                title: EnrollmentView.sheetTitle,
                invalid: _errorFields.contains('energySheetId'),
                children: <Widget>[
                  for (final EnergySheetSummary sheet in sheets)
                    _Choice(
                      label: 'Immobile: ${sheet.address}',
                      detail: _sheetDetail(sheet),
                      selected: sheet.id == _sheetId,
                      onTap: _sending
                          ? null
                          : () => setState(() => _sheetId = sheet.id),
                    ),
                ],
              ),
              const SizedBox(height: 20),
              Center(
                child: FilledButton(
                  onPressed: ready && !_sending ? _join : null,
                  child: _sending
                      ? const SizedBox.square(
                          dimension: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text(EnrollmentView.joinLabel),
                ),
              ),
              if (!ready) ...<Widget>[
                const SizedBox(height: 8),
                Text(
                  EnrollmentView.chooseHint,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: BrightSideColors.of(context).textSecondary,
                    fontSize: 13,
                  ),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }

  /// "Impianto: 2,5 kWp (Consumi: 3.200 kWh) · generata il 20/11/2026".
  static String _sheetDetail(EnergySheetSummary sheet) {
    final double? consumption = sheet.annualConsumption;
    final String consumptionText = consumption == null
        ? ''
        : ' (Consumi: ${formatNumber(consumption)} kWh)';
    return 'Impianto: ${formatNumber(sheet.systemSize)} kWp$consumptionText'
        ' · generata il ${formatDate(sheet.generationDate)}';
  }
}

/// Card of one step of the form, with a red border when the API names it.
class _Section extends StatelessWidget {
  const _Section({
    super.key,
    required this.title,
    required this.invalid,
    required this.children,
  });

  final String title;
  final bool invalid;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final ColorScheme scheme = Theme.of(context).colorScheme;
    return Card(
      shape: invalid
          ? RoundedRectangleBorder(
              borderRadius: const BorderRadius.all(Radius.circular(16)),
              side: BorderSide(color: scheme.error, width: 2),
            )
          : null,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: <Widget>[
            Text(
              title,
              style: TextStyle(
                color: BrightSideColors.of(context).textPrimary,
                fontSize: 15,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 4),
            ...children,
          ],
        ),
      ),
    );
  }
}

/// One choice of a section: a radio mark, the label and a detail line.
class _Choice extends StatelessWidget {
  const _Choice({
    required this.label,
    required this.detail,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final String detail;
  final bool selected;
  final VoidCallback? onTap;

  static const BorderRadius _radius = BorderRadius.all(Radius.circular(12));

  @override
  Widget build(BuildContext context) {
    final ColorScheme scheme = Theme.of(context).colorScheme;
    final BrightSideColors colors = BrightSideColors.of(context);
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: Semantics(
        inMutuallyExclusiveGroup: true,
        checked: selected,
        child: Material(
          color: selected
              ? scheme.primary.withValues(alpha: 0.15)
              : Colors.transparent,
          shape: RoundedRectangleBorder(
            borderRadius: _radius,
            side: BorderSide(
              color: selected ? scheme.primary : colors.textSecondary,
            ),
          ),
          child: InkWell(
            borderRadius: _radius,
            onTap: onTap,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              child: Row(
                children: <Widget>[
                  Icon(
                    selected
                        ? Icons.radio_button_checked
                        : Icons.radio_button_unchecked,
                    size: 20,
                    color: selected ? scheme.primary : colors.textSecondary,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Text(
                          label,
                          style: TextStyle(
                            color: colors.textPrimary,
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        Text(
                          detail,
                          style: TextStyle(
                            color: colors.textSecondary,
                            fontSize: 13,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// "ATTENZIONE!" and the message of the API, in red.
class _Warning extends StatelessWidget {
  const _Warning({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    final ColorScheme scheme = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: scheme.errorContainer,
        borderRadius: const BorderRadius.all(Radius.circular(12)),
        border: Border.all(color: scheme.error),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(
            EnrollmentView.warningTitle,
            style: TextStyle(
              color: scheme.onErrorContainer,
              fontWeight: FontWeight.w800,
            ),
          ),
          const SizedBox(height: 4),
          Text(message, style: TextStyle(color: scheme.onErrorContainer)),
        ],
      ),
    );
  }
}

/// Outcome of the enrollment (UI spec, page 16).
class _Outcome extends StatelessWidget {
  const _Outcome({
    required this.campaign,
    required this.package,
    required this.outcome,
  });

  final CitizenCampaign campaign;
  final CampaignPackage package;
  final EnrollmentOutcome outcome;

  @override
  Widget build(BuildContext context) {
    final ColorScheme scheme = Theme.of(context).colorScheme;
    final BrightSideColors colors = BrightSideColors.of(context);
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 32, 16, 96),
      children: <Widget>[
        Card(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              children: <Widget>[
                Container(
                  width: 72,
                  height: 72,
                  decoration: BoxDecoration(
                    color: scheme.primary,
                    borderRadius: const BorderRadius.all(Radius.circular(18)),
                  ),
                  child: Icon(Icons.check, size: 44, color: scheme.onPrimary),
                ),
                const SizedBox(height: 16),
                Text(
                  EnrollmentView.outcomeTitle,
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    color: colors.textPrimary,
                    fontSize: 18,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  outcome.message,
                  textAlign: TextAlign.center,
                  style: TextStyle(color: colors.textSecondary, fontSize: 13),
                ),
                const SizedBox(height: 12),
                Text(
                  'Scheda energetica inviata alla campagna '
                  '“${campaign.name}”.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: colors.textPrimary, fontSize: 15),
                ),
                const SizedBox(height: 16),
                LabelledValues(
                  values: <(String, String)>[('Pacchetto', package.name)],
                ),
                const SizedBox(height: 4),
                LabelledValues(
                  values: <(String, String)>[
                    (
                      'Adesioni aggiornate',
                      '${outcome.enrollmentCount}/${campaign.minEnrollments}',
                    ),
                  ],
                ),
                const SizedBox(height: 24),
                FilledButton(
                  onPressed: () =>
                      Navigator.of(context)
                          .popUntil((Route<dynamic> route) => route.isFirst),
                  child: const Text(EnrollmentView.backToCampaignsLabel),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
