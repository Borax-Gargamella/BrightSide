/// "Regione": the regions of the platform and the creation of their accounts
/// (RF_GA_1).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../region/registration_outcome_view.dart';
import 'admin_gui.dart';

/// Page of the admin with the regions, the form that creates one and the
/// credentials of the new region.
///
/// The three parts take turns on the same page: the list with "+ Nuova
/// Regione"; the form with Nome and E-mail, whose error is shown once under
/// "ATTENZIONE!" with a red border on the fields named by the API, keeping
/// the values typed; after the creation, [RegistrationOutcomeView], whose
/// "Torna all'elenco" reads the list again.
class RegionView extends StatefulWidget {
  /// Creates the page on [gui].
  ///
  /// [onSessionExpired] gets the message of a 401 and opens the login page.
  const RegionView({
    required this.gui,
    required this.onSessionExpired,
    super.key,
  });

  /// Calls of the Admin Management subsystem.
  final AdminGUI gui;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Title of the list.
  static const String title = 'REGIONI REGISTRATE';

  /// Subtitle of the list, shown in the light theme only, as on the other
  /// lists of the web app.
  static const String subtitle = 'Account delle Regioni sulla piattaforma.';

  /// Label of the button that opens the form; a "+" icon comes before it.
  static const String newRegionLabel = 'Nuova Regione';

  /// Text shown when there are no regions yet.
  static const String emptyMessage = 'Nessuna Regione registrata';

  /// Headers of the table.
  static const List<String> headers = <String>['Nome', 'E-mail'];

  /// Title of the form.
  static const String formTitle = 'Modulo creazione account Regione';

  /// Label of the name, without the asterisk.
  static const String nameLabel = 'Nome';

  /// Label of the e-mail, without the asterisk.
  static const String emailLabel = 'E-mail';

  /// Hint of the name.
  static const String nameHint = 'Es. Regione Campania';

  /// Title of the error block.
  static const String warningTitle = 'ATTENZIONE!';

  /// Label of the button that creates the region.
  static const String confirmLabel = 'Genera Credenziali';

  /// Label of the cancel button.
  static const String cancelLabel = 'Annulla';

  /// Title of [RegistrationOutcomeView] after the creation.
  static const String outcomeTitle = 'Credenziali della nuova Regione';

  /// Note of [RegistrationOutcomeView]: how to send the credentials.
  static const String outcomeNote =
      "Inviare le credenziali all'indirizzo e-mail istituzionale della "
      'Regione.';

  /// Key of "+ Nuova Regione".
  static const Key newRegionKey = ValueKey<String>('new-region');

  /// Key of the name field.
  static const Key nameKey = ValueKey<String>('region-name');

  /// Key of the e-mail field.
  static const Key emailKey = ValueKey<String>('region-email');

  /// Key of "Genera Credenziali".
  static const Key confirmKey = ValueKey<String>('region-confirm');

  /// Key of "Annulla".
  static const Key cancelKey = ValueKey<String>('region-cancel');

  /// Key of the error block.
  static const Key warningKey = ValueKey<String>('region-warning');

  /// Narrowest page with the wide margins; below it they get smaller.
  static const double narrowWidth = 560;

  @override
  State<RegionView> createState() => RegionViewState();
}

/// State of [RegionView].
class RegionViewState extends State<RegionView> {
  final TextEditingController _name = TextEditingController();
  final TextEditingController _email = TextEditingController();
  late Future<List<RegionSummary>> _regions;
  bool _showForm = false;
  Set<String> _invalidFields = <String>{};
  String? _warning;
  bool _sending = false;
  RegionRegistered? _registered;

  @override
  void initState() {
    super.initState();
    _regions = _load();
  }

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    super.dispose();
  }

  /// Opens the empty form.
  void selectNewRegion() {
    setState(() {
      _name.clear();
      _email.clear();
      _invalidFields = <String>{};
      _warning = null;
      _showForm = true;
    });
  }

  /// Sends the data of the form (RF_GA_1).
  Future<void> enterDataAndGenerateCredentials() async {
    if (_sending) {
      return;
    }
    final RegionData data = RegionData(name: _name.text, email: _email.text);
    setState(() {
      _sending = true;
      _warning = null;
      _invalidFields = <String>{};
    });
    try {
      final RegionRegistered registered = await widget.gui.createRegion(data);
      if (mounted) {
        showCredentials(registered);
      }
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      } else {
        highlightFieldsAndShowError(error);
      }
    } finally {
      if (mounted) {
        setState(() => _sending = false);
      }
    }
  }

  /// Highlights the fields of [error] and shows its message; with no fields,
  /// it shows only the message.
  void highlightFieldsAndShowError(ApiException error) {
    setState(() {
      _invalidFields = fieldErrors(error).keys.toSet();
      _warning = error.message;
    });
  }

  /// Replaces the form with the credentials.
  void showCredentials(RegionRegistered registered) {
    setState(() => _registered = registered);
  }

  /// Returns to the list without creating a region.
  void selectCancel() {
    setState(() => _showForm = false);
  }

  /// Leaves the credentials for the list, read again with the new region.
  void backToList() {
    setState(() {
      _registered = null;
      _showForm = false;
      _regions = _load();
    });
  }

  /// Reads the regions; a 401 sends the user back to the login page.
  Future<List<RegionSummary>> _load() async {
    try {
      return await widget.gui.listRegions();
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      }
      rethrow;
    }
  }

  void _reload() {
    setState(() {
      _regions = _load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final RegionRegistered? registered = _registered;
    if (registered != null) {
      return RegistrationOutcomeView(
        title: RegionView.outcomeTitle,
        message: registered.message,
        username: registered.username,
        password: registered.password,
        note: RegionView.outcomeNote,
        onBack: backToList,
      );
    }
    return LayoutBuilder(
      builder: (context, constraints) {
        final bool narrow = constraints.maxWidth < RegionView.narrowWidth;
        return _showForm
            ? _form(context, narrow: narrow)
            : _list(context, narrow: narrow);
      },
    );
  }

  Widget _list(BuildContext context, {required bool narrow}) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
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
                      RegionView.title,
                      style: TextStyle(
                        color: brightSideAmber,
                        fontSize: narrow ? 24 : 38,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    if (!dark)
                      Text(
                        RegionView.subtitle,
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
                child: _NewRegionButton(onPressed: selectNewRegion),
              ),
            ],
          ),
          const SizedBox(height: 24),
          FutureBuilder<List<RegionSummary>>(
            future: _regions,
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
              final List<RegionSummary> regions = snapshot.data!;
              if (regions.isEmpty) {
                return Align(
                  alignment: Alignment.topLeft,
                  child: Text(
                    RegionView.emptyMessage,
                    style: TextStyle(color: colors.textPrimary),
                  ),
                );
              }
              return _RegionTable(regions: regions);
            },
          ),
        ],
      ),
    );
  }

  Widget _form(BuildContext context, {required bool narrow}) {
    return SingleChildScrollView(
      padding: narrow
          ? const EdgeInsets.fromLTRB(16, 16, 16, 16)
          : const EdgeInsets.fromLTRB(72, 20, 24, 24),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 720),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (_warning != null)
              _Warning(key: RegionView.warningKey, message: _warning!),
            const SizedBox(height: 12),
            Text(
              RegionView.formTitle,
              style: TextStyle(
                color: brightSideAmber,
                fontSize: narrow ? 22 : 30,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 16),
            _textField(
              label: RegionView.nameLabel,
              key: RegionView.nameKey,
              controller: _name,
              field: 'name',
              hint: RegionView.nameHint,
            ),
            const SizedBox(height: 16),
            _textField(
              label: RegionView.emailLabel,
              key: RegionView.emailKey,
              controller: _email,
              field: 'email',
              keyboardType: TextInputType.emailAddress,
            ),
            const SizedBox(height: 28),
            Wrap(
              spacing: 24,
              runSpacing: 12,
              children: [
                FilledButton(
                  key: RegionView.confirmKey,
                  onPressed: _sending ? null : enterDataAndGenerateCredentials,
                  style: FilledButton.styleFrom(
                    backgroundColor: brightSideAmber,
                    foregroundColor: brightSideBlack,
                    minimumSize: const Size(129, 58),
                    shape: const RoundedRectangleBorder(
                      borderRadius: BorderRadius.all(Radius.circular(22)),
                    ),
                    textStyle: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  child: _sending
                      ? const SizedBox.square(
                          dimension: 22,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text(RegionView.confirmLabel),
                ),
                OutlinedButton(
                  key: RegionView.cancelKey,
                  onPressed: _sending ? null : selectCancel,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: brightSideAmber,
                    minimumSize: const Size(128, 58),
                    side: const BorderSide(color: brightSideAmber, width: 2),
                    shape: const RoundedRectangleBorder(
                      borderRadius: BorderRadius.all(Radius.circular(22)),
                    ),
                    textStyle: const TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  child: const Text(RegionView.cancelLabel),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _textField({
    required String label,
    required Key key,
    required TextEditingController controller,
    required String field,
    String? hint,
    TextInputType? keyboardType,
  }) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final OutlineInputBorder border = OutlineInputBorder(
      borderRadius: const BorderRadius.all(Radius.circular(27)),
      borderSide: BorderSide(
        color: _invalidFields.contains(field)
            ? brightSideError
            : brightSideAmber,
        width: 2,
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(left: 7, bottom: 6),
          child: Text.rich(
            TextSpan(
              text: label,
              children: const [
                TextSpan(
                  text: '*',
                  style: TextStyle(color: brightSideAmber),
                ),
              ],
            ),
            style: TextStyle(
              color: colors.textPrimary,
              fontSize: 15,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
        TextField(
          key: key,
          controller: controller,
          enabled: !_sending,
          keyboardType: keyboardType,
          decoration: InputDecoration(
            hintText: hint,
            contentPadding: const EdgeInsets.symmetric(
              horizontal: 20,
              vertical: 17,
            ),
            enabledBorder: border,
            focusedBorder: border,
            disabledBorder: border,
            border: border,
          ),
        ),
      ],
    );
  }
}

/// "+ Nuova Regione": gold button of the page header, like "+ Registra
/// installatore" of the region.
class _NewRegionButton extends StatelessWidget {
  const _NewRegionButton({required this.onPressed});

  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return FilledButton(
      key: RegionView.newRegionKey,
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
          Flexible(child: Text(RegionView.newRegionLabel)),
        ],
      ),
    );
  }
}

/// Table of the regions: two columns that share the width of the page and
/// wrap long texts, so it fits a phone too.
class _RegionTable extends StatelessWidget {
  const _RegionTable({required this.regions});

  final List<RegionSummary> regions;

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
    return Container(
      decoration: BoxDecoration(
        border: Border.all(color: border),
        borderRadius: const BorderRadius.all(Radius.circular(28)),
      ),
      clipBehavior: Clip.antiAlias,
      child: Table(
        columnWidths: const <int, TableColumnWidth>{
          0: FlexColumnWidth(),
          1: FlexColumnWidth(),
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
              for (int i = 0; i < RegionView.headers.length; i++)
                _cell(
                  Text(RegionView.headers[i], style: header),
                  first: i == 0,
                  height: 64,
                ),
            ],
          ),
          for (final RegionSummary region in regions)
            TableRow(
              key: ValueKey<int>(region.id),
              children: [
                _cell(
                  Text(
                    region.name,
                    style: cell.copyWith(fontWeight: FontWeight.w700),
                  ),
                  first: true,
                ),
                _cell(Text(region.email, style: cell)),
              ],
            ),
        ],
      ),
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

/// "ATTENZIONE!" and the message, in the error colour, as in the other forms
/// of the web app.
class _Warning extends StatelessWidget {
  const _Warning({required this.message, super.key});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(left: 7),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            RegionView.warningTitle,
            style: TextStyle(
              color: brightSideError,
              fontSize: 15,
              fontWeight: FontWeight.w700,
            ),
          ),
          Text(
            message,
            style: const TextStyle(color: brightSideError, fontSize: 15),
          ),
        ],
      ),
    );
  }
}
