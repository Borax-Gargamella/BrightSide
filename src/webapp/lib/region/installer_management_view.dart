/// "Gestione Installatori": the installers registered by the region
/// (UC_GR_4, entry condition and step 1).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'region_gui.dart';

/// Page of the region with its installers and "Registra installatore".
class InstallerManagementView extends StatefulWidget {
  /// Creates the page on [gui]; [onRegisterInstaller] opens the form.
  ///
  /// [onSessionExpired] gets the message of a 401 and opens the login page.
  const InstallerManagementView({
    required this.gui,
    required this.onRegisterInstaller,
    required this.onSessionExpired,
    super.key,
  });

  /// Calls of the Region Management subsystem.
  final RegionGUI gui;

  /// Opens `InstallerRegistrationFormView` (UC_GR_4, step 1).
  final VoidCallback onRegisterInstaller;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Title of the content.
  static const String title = 'ALBO INSTALLATORI ABILITATI';

  /// Subtitle, shown in the light theme only, as on the municipality's
  /// dashboard.
  static const String subtitle = 'Aziende accreditate sulla piattaforma.';

  /// Label of the button that opens the form; a "+" icon comes before it.
  static const String registerLabel = 'Registra installatore';

  /// Text shown when the region has no installers yet.
  static const String emptyMessage = 'Nessun installatore registrato';

  /// Headers of the table.
  static const List<String> headers = <String>[
    'Nome Azienda',
    'Partita IVA',
    'PEC Aziendale',
    'Referente',
    'Area Operativa',
  ];

  /// Key of the "+ Registra installatore" button.
  static const Key registerKey = ValueKey<String>('register-installer');

  /// Narrowest page with the table; below it each installer is a card.
  static const double tableWidth = 640;

  @override
  State<InstallerManagementView> createState() =>
      InstallerManagementViewState();
}

/// State of [InstallerManagementView].
class InstallerManagementViewState extends State<InstallerManagementView> {
  late Future<List<InstallerSummary>> _installers;

  @override
  void initState() {
    super.initState();
    _installers = _load();
  }

  /// Opens the registration form (UC_GR_4, step 1).
  void selectRegisterInstaller() => widget.onRegisterInstaller();

  /// Reads the installers; a 401 sends the user back to the login page.
  Future<List<InstallerSummary>> _load() async {
    try {
      return await widget.gui.listInstallers();
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      }
      rethrow;
    }
  }

  void _reload() {
    setState(() {
      _installers = _load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    return LayoutBuilder(
      builder: (context, constraints) {
        final bool narrow =
            constraints.maxWidth < InstallerManagementView.tableWidth;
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
                          InstallerManagementView.title,
                          style: TextStyle(
                            color: brightSideAmber,
                            fontSize: narrow ? 24 : 38,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        if (!dark)
                          Text(
                            InstallerManagementView.subtitle,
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
                    child: _RegisterButton(onPressed: selectRegisterInstaller),
                  ),
                ],
              ),
              const SizedBox(height: 24),
              FutureBuilder<List<InstallerSummary>>(
                future: _installers,
                builder: (context, snapshot) {
                  if (snapshot.connectionState != ConnectionState.done) {
                    return const SizedBox(
                      height: 200,
                      child: LoadingIndicator(),
                    );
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
                  final List<InstallerSummary> installers = snapshot.data!;
                  if (installers.isEmpty) {
                    return Align(
                      alignment: Alignment.topLeft,
                      child: Text(
                        InstallerManagementView.emptyMessage,
                        style: TextStyle(color: colors.textPrimary),
                      ),
                    );
                  }
                  return narrow
                      ? _InstallerCards(installers: installers)
                      : _InstallerTable(installers: installers);
                },
              ),
            ],
          ),
        );
      },
    );
  }
}

/// "+ Registra installatore": gold button of the page header, like
/// "+Nuova Campagna" of the municipality.
class _RegisterButton extends StatelessWidget {
  const _RegisterButton({required this.onPressed});

  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return FilledButton(
      key: InstallerManagementView.registerKey,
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
        children: [
          Icon(Icons.add, size: 24),
          SizedBox(width: 6),
          Flexible(child: Text(InstallerManagementView.registerLabel)),
        ],
      ),
    );
  }
}

/// Table of the installers.
class _InstallerTable extends StatelessWidget {
  const _InstallerTable({required this.installers});

  final List<InstallerSummary> installers;

  /// Widths of the columns. When the page is wider than their sum, the
  /// columns grow in the same proportions and the table fills the page;
  /// when it is narrower, the table keeps them and scrolls sideways.
  static const List<double> _widths = <double>[200, 130, 240, 160, 222];

  static final double _minWidth = _widths.reduce((a, b) => a + b);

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
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    return LayoutBuilder(
      builder: (context, constraints) {
        final bool fill = constraints.maxWidth >= _minWidth;
        final Widget table = Container(
          decoration: BoxDecoration(
            border: Border.all(color: border),
            borderRadius: const BorderRadius.all(Radius.circular(28)),
          ),
          clipBehavior: Clip.antiAlias,
          child: Table(
            columnWidths: <int, TableColumnWidth>{
              for (int i = 0; i < _widths.length; i++)
                i: fill
                    ? FlexColumnWidth(_widths[i])
                    : FixedColumnWidth(_widths[i]),
            },
            defaultVerticalAlignment: TableCellVerticalAlignment.middle,
            border: TableBorder(horizontalInside: BorderSide(color: divider)),
            children: [
              TableRow(
                decoration: BoxDecoration(
                  border: Border(
                    bottom: BorderSide(color: header.color!, width: 3),
                  ),
                ),
                children: [
                  for (
                    int i = 0;
                    i < InstallerManagementView.headers.length;
                    i++
                  )
                    _cell(
                      Text(InstallerManagementView.headers[i], style: header),
                      first: i == 0,
                      height: 64,
                    ),
                ],
              ),
              for (final InstallerSummary installer in installers)
                TableRow(
                  key: ValueKey<int>(installer.id),
                  children: [
                    _cell(
                      Text(
                        installer.companyName,
                        style: cell.copyWith(fontWeight: FontWeight.w700),
                      ),
                      first: true,
                    ),
                    _cell(
                      Text(
                        installer.vatNumber,
                        style: cell.copyWith(fontFamily: 'monospace'),
                      ),
                    ),
                    _cell(Text(installer.certifiedEmail, style: cell)),
                    _cell(Text(installer.contactPerson, style: cell)),
                    _cell(AreaBadge(label: installer.operatingAreaLabel)),
                  ],
                ),
            ],
          ),
        );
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

  Widget _cell(Widget child, {bool first = false, double height = 54}) {
    return Container(
      constraints: BoxConstraints(minHeight: height),
      alignment: Alignment.centerLeft,
      padding: EdgeInsets.fromLTRB(first ? 14 : 6, 6, 6, 6),
      child: child,
    );
  }
}

/// The installers as cards, one under the other, for a narrow page: the
/// same fields as the columns of the table.
class _InstallerCards extends StatelessWidget {
  const _InstallerCards({required this.installers});

  final List<InstallerSummary> installers;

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
    Widget field(int i, String text) => Padding(
      padding: const EdgeInsets.only(top: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 96,
            child: Text(InstallerManagementView.headers[i], style: label),
          ),
          Expanded(child: Text(text, style: value)),
        ],
      ),
    );
    return Column(
      children: [
        for (final InstallerSummary installer in installers)
          Container(
            key: ValueKey<int>(installer.id),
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
                Text(
                  installer.companyName,
                  style: value.copyWith(fontSize: 16),
                ),
                field(1, installer.vatNumber),
                field(2, installer.certifiedEmail),
                field(3, installer.contactPerson),
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: AreaBadge(label: installer.operatingAreaLabel),
                ),
              ],
            ),
          ),
      ],
    );
  }
}

/// Operating area of an installer: a gold outline badge, like the status of
/// a campaign.
class AreaBadge extends StatelessWidget {
  /// Creates the badge with [label], e.g. "Provincia di Napoli".
  const AreaBadge({required this.label, super.key});

  /// Label of the area.
  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
      decoration: BoxDecoration(
        border: Border.all(color: brightSideAmber, width: 2),
        borderRadius: const BorderRadius.all(Radius.circular(999)),
      ),
      child: Text(
        label,
        style: const TextStyle(
          color: brightSideAmber,
          fontSize: 11,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}
