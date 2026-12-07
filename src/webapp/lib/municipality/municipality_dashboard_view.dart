/// "Gestione Campagne": the campaigns of the municipality (UC_GCO_1, web UI
/// spec page 2), with "Modifica" for those that can still change (RF_GCO_2).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'municipality_gui.dart';

/// Dashboard of the municipality: its campaigns and "+Nuova Campagna".
class MunicipalityDashboardView extends StatefulWidget {
  /// Creates the dashboard on [gui]; [onNewCampaign] opens the creation form.
  ///
  /// When [confirmation] is given, it is shown once the page opens: the
  /// message of a campaign just created (SD_GCO_1, step 5.7).
  /// [onSessionExpired] gets the message of a 401 and opens the login page.
  /// [onOpenCampaign], when given, opens the monitoring of the campaign whose
  /// name (table) or card is tapped (RF_GCO_4). [onManageLots], when given,
  /// adds the "Lotti" column, or a button on each card, with "Gestisci lotti"
  /// (RF_GCO_6). [onEditCampaign], when given, adds the "Azioni" column, or a
  /// button on each card, with "Modifica" for the scheduled and open
  /// campaigns (RF_GCO_2).
  const MunicipalityDashboardView({
    required this.gui,
    required this.onNewCampaign,
    required this.onSessionExpired,
    this.confirmation,
    this.onOpenCampaign,
    this.onManageLots,
    this.onEditCampaign,
    super.key,
  });

  /// Calls of the Municipality Management subsystem.
  final MunicipalityGUI gui;

  /// Opens `CampaignCreationFormView`.
  final VoidCallback onNewCampaign;

  /// Clears the session and opens the login page with the message of a 401:
  /// an expired or logged out token, which "Riprova" could never fix.
  final ValueChanged<String> onSessionExpired;

  /// Message to show when the page opens, e.g. "Campagna creata con
  /// successo".
  final String? confirmation;

  /// Opens `EnrollmentMonitoringView` for a campaign; the campaigns are not
  /// tappable when null.
  final ValueChanged<CampaignSummary>? onOpenCampaign;

  /// Opens `LotManagementView` for a campaign; no "Gestisci lotti" when
  /// null.
  final ValueChanged<CampaignSummary>? onManageLots;

  /// Opens `CampaignCreationFormView` in edit mode for a campaign; no
  /// "Modifica" when null (RF_GCO_2).
  final ValueChanged<CampaignSummary>? onEditCampaign;

  /// Header of the column with "Modifica" (RF_GCO_2).
  static const String actionsHeader = 'Azioni';

  /// Label of the button that edits a campaign (RF_GCO_2).
  static const String editLabel = 'Modifica';

  /// Key of "Modifica" of the campaign [id].
  static Key editCampaignKey(int id) => ValueKey<String>('edit-campaign-$id');

  /// Header of the column with "Gestisci lotti" (RF_GCO_6).
  static const String lotsHeader = 'Lotti';

  /// Label of the button that opens the lots of a campaign (RF_GCO_6).
  static const String manageLotsLabel = 'Gestisci lotti';

  /// Key of "Gestisci lotti" of the campaign [id].
  static Key manageLotsKey(int id) => ValueKey<String>('manage-lots-$id');

  /// Title of the content (web UI spec, page 2).
  static const String title = 'CAMPAGNE DI ACQUISTO DI GRUPPO';

  /// Subtitle, shown in the light theme only (web UI spec, page 2).
  static const String subtitle =
      'Panoramica iniziative sul territorio comunale.';

  /// Label of the button that opens the form; a "+" icon comes before it,
  /// centred on the text (web UI spec, page 2: "+Nuova Campagna").
  static const String newCampaignLabel = 'Nuova Campagna';

  /// Text shown when the municipality has no campaigns yet.
  static const String emptyMessage = 'Nessuna campagna creata';

  /// Headers of the table.
  static const List<String> headers = <String>[
    'Nome\nCampagna',
    'Stato',
    'Apertura',
    'Chiusura',
    'Soglia Min.',
    'Pacchetti',
  ];

  /// Key of the "+Nuova Campagna" button.
  static const Key newCampaignKey = ValueKey<String>('new-campaign');

  /// Narrowest page with the table; below it each campaign is a card.
  static const double tableWidth = 640;

  @override
  State<MunicipalityDashboardView> createState() =>
      MunicipalityDashboardViewState();
}

/// State of [MunicipalityDashboardView].
class MunicipalityDashboardViewState extends State<MunicipalityDashboardView> {
  late Future<List<CampaignSummary>> _campaigns;

  @override
  void initState() {
    super.initState();
    _campaigns = _load();
    if (widget.confirmation != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) => showConfirmation());
    }
  }

  /// Opens the creation form (SD_GCO_1, step 1).
  void selectNewCampaign() => widget.onNewCampaign();

  /// Shows the message of the campaign just created (SD_GCO_1, step 5.7).
  void showConfirmation() {
    if (mounted && widget.confirmation != null) {
      showOutcome(context, widget.confirmation!);
    }
  }

  /// Reads the campaigns; a 401 sends the user back to the login page.
  Future<List<CampaignSummary>> _load() async {
    try {
      return await widget.gui.listCampaigns();
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      }
      rethrow;
    }
  }

  void _reload() {
    setState(() {
      _campaigns = _load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    return LayoutBuilder(
      builder: (context, constraints) =>
          _content(context, colors, dark, constraints.maxWidth),
    );
  }

  Widget _content(
    BuildContext context,
    BrightSideColors colors,
    bool dark,
    double width,
  ) {
    final bool narrow = width < MunicipalityDashboardView.tableWidth;
    return SingleChildScrollView(
      padding: narrow
          ? const EdgeInsets.fromLTRB(16, 20, 16, 16)
          : const EdgeInsets.fromLTRB(60, 27, 24, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Wrap(
            spacing: 16,
            runSpacing: 12,
            alignment: WrapAlignment.spaceBetween,
            children: [
              ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 700),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      MunicipalityDashboardView.title,
                      style: TextStyle(
                        color: brightSideAmber,
                        fontSize: narrow ? 24 : 38,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    if (!dark)
                      Text(
                        MunicipalityDashboardView.subtitle,
                        style: TextStyle(
                          color: colors.textPrimary,
                          fontSize: 15,
                        ),
                      ),
                  ],
                ),
              ),
              Padding(
                padding: EdgeInsets.only(top: narrow ? 0 : 19),
                child: NewCampaignButton(
                  key: MunicipalityDashboardView.newCampaignKey,
                  onPressed: selectNewCampaign,
                ),
              ),
            ],
          ),
          const SizedBox(height: 24),
          FutureBuilder<List<CampaignSummary>>(
            future: _campaigns,
            builder: (context, snapshot) {
              if (snapshot.connectionState != ConnectionState.done) {
                return const SizedBox(height: 200, child: LoadingIndicator());
              }
              if (snapshot.hasError) {
                final Object? error = snapshot.error;
                final bool unauthorized =
                    error is ApiException &&
                    error.code == ApiClient.unauthorizedCode;
                return ErrorMessage(
                  message: error is ApiException
                      ? error.message
                      : ApiClient.systemErrorMessage,
                  onRetry: unauthorized ? null : _reload,
                );
              }
              final List<CampaignSummary> campaigns = snapshot.data!;
              if (campaigns.isEmpty) {
                return Align(
                  alignment: Alignment.topLeft,
                  child: Text(
                    MunicipalityDashboardView.emptyMessage,
                    style: TextStyle(color: colors.textPrimary),
                  ),
                );
              }
              return narrow
                  ? _CampaignCards(
                      campaigns: campaigns,
                      onOpenCampaign: widget.onOpenCampaign,
                      onManageLots: widget.onManageLots,
                      onEditCampaign: widget.onEditCampaign,
                    )
                  : _CampaignTable(
                      campaigns: campaigns,
                      onOpenCampaign: widget.onOpenCampaign,
                      onManageLots: widget.onManageLots,
                      onEditCampaign: widget.onEditCampaign,
                    );
            },
          ),
        ],
      ),
    );
  }
}

/// "+Nuova Campagna": gold button of the page header (web UI spec, pages 2
/// and 3).
class NewCampaignButton extends StatelessWidget {
  /// Creates the button.
  const NewCampaignButton({required this.onPressed, super.key});

  /// Opens the creation form.
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return FilledButton(
      onPressed: onPressed,
      style: FilledButton.styleFrom(
        backgroundColor: brightSideAmber,
        foregroundColor: brightSideBlack,
        minimumSize: const Size(197, 37),
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(12)),
        ),
        padding: const EdgeInsets.symmetric(horizontal: 18),
        textStyle: const TextStyle(fontSize: 20, fontWeight: FontWeight.w600),
      ),
      child: const Row(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          Icon(Icons.add, size: 24),
          SizedBox(width: 6),
          // In a very narrow page the text goes on two lines instead of
          // overflowing the button.
          Flexible(child: Text(MunicipalityDashboardView.newCampaignLabel)),
        ],
      ),
    );
  }
}

/// Table of the campaigns (web UI spec, page 2).
class _CampaignTable extends StatelessWidget {
  const _CampaignTable({
    required this.campaigns,
    this.onOpenCampaign,
    this.onManageLots,
    this.onEditCampaign,
  });

  final List<CampaignSummary> campaigns;

  /// Opens the monitoring of a campaign; null when not tappable.
  final ValueChanged<CampaignSummary>? onOpenCampaign;

  /// Opens the lots of a campaign; no "Lotti" column when null.
  final ValueChanged<CampaignSummary>? onManageLots;

  /// Edits a campaign; no "Azioni" column when null.
  final ValueChanged<CampaignSummary>? onEditCampaign;

  /// Widths of the web UI spec. When the page is wider than their sum, the
  /// columns grow in the same proportions and the table fills the page;
  /// when it is narrower, the table keeps them and scrolls sideways.
  static const List<double> _specWidths = <double>[
    160,
    112,
    112,
    143,
    143,
    282,
  ];

  /// Width of the "Lotti" column (RF_GCO_6, issue #46).
  static const double _lotsWidth = 120;

  /// Width of the "Azioni" column (RF_GCO_2, issue #75).
  static const double _actionsWidth = 200;

  List<double> get _widths => <double>[
    ..._specWidths,
    if (onManageLots != null) _lotsWidth,
    if (onEditCampaign != null) _actionsWidth,
  ];

  double get _minWidth => _widths.reduce((a, b) => a + b);

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    final Color divider = dark ? brightSideDarkDivider : brightSideDivider;
    final Color border = dark ? brightSideDarkCardBorder : brightSideCardBorder;
    final TextStyle header = TextStyle(
      color: colors.textPrimary,
      fontSize: 16,
      fontWeight: FontWeight.w600,
    );
    final TextStyle cell = TextStyle(
      color: colors.textPrimary,
      fontSize: 12,
      fontWeight: FontWeight.w600,
    );
    return LayoutBuilder(
      builder: (context, constraints) {
        final bool fill = constraints.maxWidth >= _minWidth;
        final Widget table = _table(header, cell, divider, border, fill: fill);
        if (fill) {
          return SizedBox(width: constraints.maxWidth, child: table);
        }
        return Align(
          alignment: Alignment.topLeft,
          child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: table,
          ),
        );
      },
    );
  }

  Widget _table(
    TextStyle header,
    TextStyle cell,
    Color divider,
    Color border, {
    required bool fill,
  }) {
    final List<double> widths = _widths;
    final ValueChanged<CampaignSummary>? manageLots = onManageLots;
    final ValueChanged<CampaignSummary>? editCampaign = onEditCampaign;
    return Container(
      decoration: BoxDecoration(
        border: Border.all(color: border),
        borderRadius: const BorderRadius.all(Radius.circular(28)),
      ),
      clipBehavior: Clip.antiAlias,
      child: Table(
        columnWidths: <int, TableColumnWidth>{
          for (int i = 0; i < widths.length; i++)
            i: fill ? FlexColumnWidth(widths[i]) : FixedColumnWidth(widths[i]),
        },
        defaultVerticalAlignment: TableCellVerticalAlignment.middle,
        border: TableBorder(
          verticalInside: BorderSide(color: divider),
          horizontalInside: BorderSide(color: divider),
        ),
        children: [
          TableRow(
            decoration: BoxDecoration(
              border: Border(
                bottom: BorderSide(color: header.color!, width: 3),
              ),
            ),
            children: [
              for (int i = 0; i < MunicipalityDashboardView.headers.length; i++)
                _cell(
                  Text(MunicipalityDashboardView.headers[i], style: header),
                  first: i == 0,
                  height: 86,
                ),
              if (manageLots != null)
                _cell(
                  Text(MunicipalityDashboardView.lotsHeader, style: header),
                  height: 86,
                ),
              if (editCampaign != null)
                _cell(
                  Text(MunicipalityDashboardView.actionsHeader, style: header),
                  height: 86,
                ),
            ],
          ),
          for (final CampaignSummary campaign in campaigns)
            TableRow(
              key: ValueKey<int>(campaign.id),
              children: [
                _nameCell(campaign, cell),
                _cell(StatusBadge(label: campaign.statusLabel)),
                _cell(Text(italianDate(campaign.openingDate), style: cell)),
                _cell(Text(italianDate(campaign.closingDate), style: cell)),
                _cell(Text('${campaign.minEnrollments}', style: cell)),
                _cell(Text(campaign.packages.join(', '), style: cell)),
                if (manageLots != null)
                  _cell(
                    _ManageLotsButton(
                      key: MunicipalityDashboardView.manageLotsKey(campaign.id),
                      onPressed: () => manageLots(campaign),
                    ),
                  ),
                if (editCampaign != null)
                  _cell(_CampaignActions(campaign, onEdit: editCampaign)),
              ],
            ),
        ],
      ),
    );
  }

  /// Name of [campaign]; tapping it opens its monitoring when
  /// [onOpenCampaign] is given.
  Widget _nameCell(CampaignSummary campaign, TextStyle style) {
    final Widget cell = _cell(Text(campaign.name, style: style), first: true);
    final ValueChanged<CampaignSummary>? open = onOpenCampaign;
    if (open == null) {
      return cell;
    }
    return Semantics(
      button: true,
      child: InkWell(onTap: () => open(campaign), child: cell),
    );
  }

  Widget _cell(Widget child, {bool first = false, double height = 54}) {
    return Container(
      constraints: BoxConstraints(minHeight: height),
      alignment: Alignment.centerLeft,
      padding: EdgeInsets.fromLTRB(first ? 14 : 6, 6, 6, 6),
      child: child,
    );
  }
}

/// The campaigns as cards, one under the other, for a narrow page: the
/// same fields as the columns of the table.
class _CampaignCards extends StatelessWidget {
  const _CampaignCards({
    required this.campaigns,
    this.onOpenCampaign,
    this.onManageLots,
    this.onEditCampaign,
  });

  final List<CampaignSummary> campaigns;

  /// Opens the monitoring of a campaign; null when not tappable.
  final ValueChanged<CampaignSummary>? onOpenCampaign;

  /// Opens the lots of a campaign; no button when null.
  final ValueChanged<CampaignSummary>? onManageLots;

  /// Edits a campaign; no "Modifica" when null.
  final ValueChanged<CampaignSummary>? onEditCampaign;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    final Color border = dark ? brightSideDarkCardBorder : brightSideCardBorder;
    final TextStyle label = TextStyle(
      color: colors.textSecondary,
      fontSize: 12,
      fontWeight: FontWeight.w600,
    );
    final TextStyle value = TextStyle(
      color: colors.textPrimary,
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    // Labels of the table headers, on one line.
    String header(int i) =>
        MunicipalityDashboardView.headers[i].replaceAll('\n', ' ');
    Widget field(int i, String text) => Padding(
      padding: const EdgeInsets.only(top: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(width: 96, child: Text(header(i), style: label)),
          Expanded(child: Text(text, style: value)),
        ],
      ),
    );
    // The whole card opens the monitoring when [onOpenCampaign] is given.
    Widget tappable(CampaignSummary campaign, Widget card) {
      final ValueChanged<CampaignSummary>? open = onOpenCampaign;
      if (open == null) {
        return card;
      }
      return Semantics(
        button: true,
        child: InkWell(
          onTap: () => open(campaign),
          borderRadius: const BorderRadius.all(Radius.circular(20)),
          child: card,
        ),
      );
    }

    return Column(
      children: [
        for (final CampaignSummary campaign in campaigns)
          tappable(
            campaign,
            Container(
              key: ValueKey<int>(campaign.id),
              width: double.infinity,
              margin: const EdgeInsets.only(bottom: 12),
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                border: Border.all(color: border),
                borderRadius: const BorderRadius.all(Radius.circular(20)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          campaign.name,
                          style: value.copyWith(fontSize: 16),
                        ),
                      ),
                      const SizedBox(width: 8),
                      StatusBadge(label: campaign.statusLabel),
                    ],
                  ),
                  field(2, italianDate(campaign.openingDate)),
                  field(3, italianDate(campaign.closingDate)),
                  field(4, '${campaign.minEnrollments}'),
                  field(5, campaign.packages.join(', ')),
                  if (onManageLots != null || onEditCampaign != null) ...[
                    const SizedBox(height: 10),
                    Align(
                      alignment: Alignment.bottomRight,
                      child: Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        alignment: WrapAlignment.end,
                        children: [
                          if (onEditCampaign case final editCampaign?)
                            _CampaignActions(campaign, onEdit: editCampaign),
                          if (onManageLots case final manageLots?)
                            _ManageLotsButton(
                              key: MunicipalityDashboardView.manageLotsKey(
                                campaign.id,
                              ),
                              onPressed: () => manageLots(campaign),
                            ),
                        ],
                      ),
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

/// The actions of a campaign (RF_GCO_2): "Modifica" while it is scheduled
/// or open, nothing once it is cancelled or closed.
class _CampaignActions extends StatelessWidget {
  const _CampaignActions(this.campaign, {required this.onEdit});

  final CampaignSummary campaign;

  /// Opens the form in edit mode.
  final ValueChanged<CampaignSummary> onEdit;

  /// Statuses of the campaigns that can still change (SCD_GCO_1).
  static const Set<String> _editable = <String>{'SCHEDULED', 'OPEN'};

  @override
  Widget build(BuildContext context) {
    if (!_editable.contains(campaign.status)) {
      return const SizedBox.shrink();
    }
    return _ManageLotsButton(
      key: MunicipalityDashboardView.editCampaignKey(campaign.id),
      label: MunicipalityDashboardView.editLabel,
      onPressed: () => onEdit(campaign),
    );
  }
}

/// "Gestisci lotti": amber outlined button that opens the lots of a
/// campaign (RF_GCO_6); with [label], the same button for another action of
/// the campaign, e.g. "Modifica" (RF_GCO_2).
class _ManageLotsButton extends StatelessWidget {
  /// Creates the button.
  const _ManageLotsButton({
    required this.onPressed,
    this.label = MunicipalityDashboardView.manageLotsLabel,
    super.key,
  });

  /// Opens `LotManagementView`, or does the action of [label].
  final VoidCallback onPressed;

  /// Text of the button.
  final String label;

  @override
  Widget build(BuildContext context) {
    return OutlinedButton(
      onPressed: onPressed,
      style: OutlinedButton.styleFrom(
        foregroundColor: brightSideAmber,
        side: const BorderSide(color: brightSideAmber, width: 2),
        minimumSize: const Size(0, 32),
        padding: const EdgeInsets.symmetric(horizontal: 10),
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(12)),
        ),
        textStyle: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
      ),
      child: Text(label),
    );
  }
}

/// Status of a campaign: the same gold outline badge for every status (web
/// UI spec, page 2).
class StatusBadge extends StatelessWidget {
  /// Creates the badge with [label], e.g. "Programmata".
  const StatusBadge({required this.label, super.key});

  /// Italian label of the `CampaignStatus`.
  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 97,
      height: 18,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        border: Border.all(color: brightSideAmber, width: 2),
        borderRadius: const BorderRadius.all(Radius.circular(999)),
      ),
      child: Text(
        label,
        style: const TextStyle(
          color: brightSideAmber,
          fontSize: 10,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}
