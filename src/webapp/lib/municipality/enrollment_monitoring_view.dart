/// "Monitoraggio Adesioni": counters, list and map of the enrollments of a
/// campaign (RF_GCO_4).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'municipality_gui.dart';

/// Monitoring of the enrollments of [campaign].
class EnrollmentMonitoringView extends StatefulWidget {
  /// Creates the monitoring of [campaign] on [gui].
  ///
  /// [campaign] is null when the page is opened from the menu: the page then
  /// asks to choose a campaign and sends no request.
  /// [onSessionExpired] gets the message of a 401 and opens the login page.
  const EnrollmentMonitoringView({
    required this.gui,
    required this.campaign,
    required this.onSessionExpired,
    super.key,
  });

  /// Calls of the Municipality Management subsystem.
  final MunicipalityGUI gui;

  /// The campaign to monitor, or null when opened from the menu.
  final CampaignSummary? campaign;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Title of the content.
  static const String title = 'MONITORAGGIO ADESIONI';

  /// Text shown when no campaign was chosen.
  static const String noCampaignMessage =
      'Seleziona una campagna da Gestione Campagne';

  /// Text shown instead of the list when the campaign has no enrollments.
  static const String emptyMessage = 'Nessuna adesione per questa campagna';

  /// Active enrollments [n] against the minimum [m].
  static String thresholdLabel(int n, int m) => 'Adesioni $n / soglia $m';

  /// Text next to the green dot.
  static const String thresholdReachedText = 'Soglia raggiunta';

  /// Text next to the orange dot.
  static const String thresholdNotReachedText = 'Soglia non raggiunta';

  /// Share [p] (a percentage) of enrollments with a low ISEE band.
  static String lowIseeLabel(int p) => 'Quota ISEE basso: $p%';

  /// Title of the counters by status.
  static const String byStatusTitle = 'Per stato';

  /// Title of the counters by package.
  static const String byPackageTitle = 'Per pacchetto';

  /// Text under the map when [n] enrollments have no position.
  static String withoutLocationText(int n) => n == 1
      ? '1 adesione senza posizione sulla mappa'
      : '$n adesioni senza posizione sulla mappa';

  /// Headers of the list.
  static const List<String> headers = <String>[
    'Data adesione',
    'Stato',
    'Pacchetto',
    'Indirizzo',
    'Fascia ISEE',
  ];

  /// Key of the threshold indicator.
  static const Key thresholdIndicatorKey = ValueKey<String>(
    'threshold-indicator',
  );

  /// Key of the area of the map.
  static const Key mapAreaKey = ValueKey<String>('enrollment-map');

  /// Narrowest page with the table; below it each enrollment is a card (the
  /// breakpoint of the dashboard).
  static const double tableWidth = 640;

  @override
  State<EnrollmentMonitoringView> createState() =>
      EnrollmentMonitoringViewState();
}

/// State of [EnrollmentMonitoringView].
class EnrollmentMonitoringViewState extends State<EnrollmentMonitoringView> {
  static const Color _green = Color(0xFF2E7D32);
  static const Color _orange = Color(0xFFE65100);

  /// Enrollments and statistics; null without a campaign.
  Future<(List<CampaignEnrollment>, EnrollmentStatistics)>? _data;

  /// Points of the map; null without a campaign.
  Future<EnrollmentMap>? _map;

  /// Whether a 401 was already reported, so the login page opens once.
  bool _sessionExpired = false;

  @override
  void initState() {
    super.initState();
    final CampaignSummary? campaign = widget.campaign;
    if (campaign != null) {
      _data = _loadData(campaign.id);
      _map = _loadMap(campaign.id);
    }
  }

  Future<(List<CampaignEnrollment>, EnrollmentStatistics)> _loadData(
    int id,
  ) async {
    try {
      final List<Object> results = await Future.wait<Object>(<Future<Object>>[
        widget.gui.listEnrollments(id),
        widget.gui.getEnrollmentStatistics(id),
      ]);
      return (
        results[0] as List<CampaignEnrollment>,
        results[1] as EnrollmentStatistics,
      );
    } on ApiException catch (error) {
      _checkSession(error);
      rethrow;
    }
  }

  Future<EnrollmentMap> _loadMap(int id) async {
    try {
      return await widget.gui.getEnrollmentMap(id);
    } on ApiException catch (error) {
      _checkSession(error);
      rethrow;
    }
  }

  /// A 401 sends the user back to the login page.
  void _checkSession(ApiException error) {
    if (error.code == ApiClient.unauthorizedCode && !_sessionExpired) {
      _sessionExpired = true;
      widget.onSessionExpired(error.message);
    }
  }

  void _reloadData() {
    setState(() {
      _data = _loadData(widget.campaign!.id);
    });
  }

  void _reloadMap() {
    setState(() {
      _map = _loadMap(widget.campaign!.id);
    });
  }

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return LayoutBuilder(
      builder: (context, constraints) =>
          _content(context, colors, constraints.maxWidth),
    );
  }

  Widget _content(BuildContext context, BrightSideColors colors, double width) {
    final bool narrow = width < EnrollmentMonitoringView.tableWidth;
    final CampaignSummary? campaign = widget.campaign;
    final TextStyle text = TextStyle(color: colors.textPrimary, fontSize: 15);
    return SingleChildScrollView(
      padding: narrow
          ? const EdgeInsets.fromLTRB(16, 20, 16, 16)
          : const EdgeInsets.fromLTRB(60, 27, 24, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            EnrollmentMonitoringView.title,
            style: TextStyle(
              color: brightSideAmber,
              fontSize: narrow ? 24 : 38,
              fontWeight: FontWeight.w700,
            ),
          ),
          if (campaign == null)
            Text(EnrollmentMonitoringView.noCampaignMessage, style: text)
          else ...[
            Text(
              campaign.name,
              style: text.copyWith(fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 24),
            _dataSection(colors, narrow),
            const SizedBox(height: 24),
            _mapSection(colors),
          ],
        ],
      ),
    );
  }

  Widget _dataSection(BrightSideColors colors, bool narrow) {
    return FutureBuilder<(List<CampaignEnrollment>, EnrollmentStatistics)>(
      future: _data,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const SizedBox(height: 200, child: LoadingIndicator());
        }
        if (snapshot.hasError) {
          return _error(snapshot.error, _reloadData);
        }
        final (
          List<CampaignEnrollment> enrollments,
          EnrollmentStatistics statistics,
        ) = snapshot.data!;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _Counters(statistics: statistics, green: _green, orange: _orange),
            const SizedBox(height: 24),
            if (enrollments.isEmpty)
              Text(
                EnrollmentMonitoringView.emptyMessage,
                style: TextStyle(color: colors.textPrimary),
              )
            else if (narrow)
              _EnrollmentCards(enrollments: enrollments)
            else
              _EnrollmentTable(enrollments: enrollments),
          ],
        );
      },
    );
  }

  Widget _mapSection(BrightSideColors colors) {
    return FutureBuilder<EnrollmentMap>(
      future: _map,
      builder: (context, snapshot) {
        final bool done = snapshot.connectionState == ConnectionState.done;
        final EnrollmentMap? map = done && !snapshot.hasError
            ? snapshot.data
            : null;
        final Widget content;
        if (!done) {
          content = const LoadingIndicator();
        } else if (snapshot.hasError) {
          content = _error(snapshot.error, _reloadMap);
        } else {
          content = MapWidget(
            points: <MapPoint>[
              for (final EnrollmentMapPoint point in map!.points)
                MapPoint(
                  point.latitude,
                  point.longitude,
                  '${point.package} · '
                  '${EnrollmentStatuses.labelOf(point.status)}',
                ),
            ],
          );
        }
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SizedBox(
              key: EnrollmentMonitoringView.mapAreaKey,
              height: 360,
              child: content,
            ),
            if (map != null && map.withoutLocation > 0)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Row(
                  children: [
                    Icon(Icons.info_outline, color: colors.textSecondary),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        EnrollmentMonitoringView.withoutLocationText(
                          map.withoutLocation,
                        ),
                        style: TextStyle(color: colors.textSecondary),
                      ),
                    ),
                  ],
                ),
              ),
          ],
        );
      },
    );
  }

  /// The message of [error]; "Riprova" runs [retry], except after a 401.
  Widget _error(Object? error, VoidCallback retry) {
    final bool unauthorized =
        error is ApiException && error.code == ApiClient.unauthorizedCode;
    return ErrorMessage(
      message: error is ApiException
          ? error.message
          : ApiClient.systemErrorMessage,
      onRetry: unauthorized ? null : retry,
    );
  }
}

/// Threshold, low ISEE share and counters by status and package.
class _Counters extends StatelessWidget {
  const _Counters({
    required this.statistics,
    required this.green,
    required this.orange,
  });

  final EnrollmentStatistics statistics;
  final Color green;
  final Color orange;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle title = TextStyle(
      color: colors.textPrimary,
      fontSize: 16,
      fontWeight: FontWeight.w700,
    );
    final TextStyle value = TextStyle(
      color: colors.textPrimary,
      fontSize: 14,
      fontWeight: FontWeight.w600,
    );
    final bool reached = statistics.thresholdReached;
    final Color dot = reached ? green : orange;
    return Wrap(
      spacing: 48,
      runSpacing: 16,
      children: [
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              EnrollmentMonitoringView.thresholdLabel(
                statistics.activeEnrollments,
                statistics.minEnrollments,
              ),
              style: title,
            ),
            const SizedBox(height: 6),
            Row(
              key: EnrollmentMonitoringView.thresholdIndicatorKey,
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 12,
                  height: 12,
                  decoration: BoxDecoration(color: dot, shape: BoxShape.circle),
                ),
                const SizedBox(width: 6),
                Text(
                  reached
                      ? EnrollmentMonitoringView.thresholdReachedText
                      : EnrollmentMonitoringView.thresholdNotReachedText,
                  style: value,
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              EnrollmentMonitoringView.lowIseeLabel(statistics.lowIseePercent),
              style: value,
            ),
          ],
        ),
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(EnrollmentMonitoringView.byStatusTitle, style: title),
            for (final MapEntry<String, int> entry
                in statistics.byStatus.entries)
              Text(
                '${EnrollmentStatuses.labelOf(entry.key)}: ${entry.value}',
                style: value,
              ),
          ],
        ),
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(EnrollmentMonitoringView.byPackageTitle, style: title),
            for (final MapEntry<String, int> entry
                in statistics.byPackage.entries)
              Text('${entry.key}: ${entry.value}', style: value),
          ],
        ),
      ],
    );
  }
}

/// The values of the columns of [enrollment], in the order of the headers.
List<String> _fields(CampaignEnrollment enrollment) => <String>[
  italianDate(enrollment.enrollmentDate),
  EnrollmentStatuses.labelOf(enrollment.status),
  enrollment.package,
  enrollment.address,
  IseeBands.labelOf(enrollment.iseeBand),
];

/// Table of the enrollments.
class _EnrollmentTable extends StatelessWidget {
  const _EnrollmentTable({required this.enrollments});

  final List<CampaignEnrollment> enrollments;

  static const List<double> _widths = <double>[120, 100, 160, 280, 160];

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    final Color divider = dark ? brightSideDarkDivider : brightSideDivider;
    final Color border = dark ? brightSideDarkCardBorder : brightSideCardBorder;
    final TextStyle header = TextStyle(
      color: colors.textPrimary,
      fontSize: 14,
      fontWeight: FontWeight.w600,
    );
    final TextStyle cell = TextStyle(
      color: colors.textPrimary,
      fontSize: 12,
      fontWeight: FontWeight.w600,
    );
    Widget box(Widget child, {double height = 44}) => Container(
      constraints: BoxConstraints(minHeight: height),
      alignment: Alignment.centerLeft,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      child: child,
    );
    return Container(
      decoration: BoxDecoration(
        border: Border.all(color: border),
        borderRadius: const BorderRadius.all(Radius.circular(20)),
      ),
      clipBehavior: Clip.antiAlias,
      child: Table(
        columnWidths: <int, TableColumnWidth>{
          for (int i = 0; i < _widths.length; i++)
            i: FlexColumnWidth(_widths[i]),
        },
        defaultVerticalAlignment: TableCellVerticalAlignment.middle,
        border: TableBorder(
          verticalInside: BorderSide(color: divider),
          horizontalInside: BorderSide(color: divider),
        ),
        children: [
          TableRow(
            children: [
              for (final String title in EnrollmentMonitoringView.headers)
                box(Text(title, style: header), height: 52),
            ],
          ),
          for (final CampaignEnrollment enrollment in enrollments)
            TableRow(
              children: [
                for (final String value in _fields(enrollment))
                  box(Text(value, style: cell)),
              ],
            ),
        ],
      ),
    );
  }
}

/// The enrollments as cards, for a narrow page.
class _EnrollmentCards extends StatelessWidget {
  const _EnrollmentCards({required this.enrollments});

  final List<CampaignEnrollment> enrollments;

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
    return Column(
      children: [
        for (final CampaignEnrollment enrollment in enrollments)
          Container(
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
                for (final (int i, String text) in _fields(enrollment).indexed)
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        SizedBox(
                          width: 110,
                          child: Text(
                            EnrollmentMonitoringView.headers[i],
                            style: label,
                          ),
                        ),
                        Expanded(child: Text(text, style: value)),
                      ],
                    ),
                  ),
              ],
            ),
          ),
      ],
    );
  }
}
