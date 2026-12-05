/// "Gestione Comuni": the municipalities of the region and the creation of
/// their accounts (RF_GR_5).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'region_gui.dart';
import 'registration_outcome_view.dart';

/// Page of the region with its municipalities, the form that registers one
/// and the credentials of the new municipality.
///
/// The three parts take turns on the same page, as in `RegionView` of the
/// admin: the list with "+ Registra Comune"; the form with Nome, Provincia
/// and E-mail PEC, whose error is shown once under "ATTENZIONE!" with a red
/// border on the fields named by the API, keeping the values typed; after
/// the registration, [RegistrationOutcomeView], whose "Torna all'elenco"
/// reads the list again.
class MunicipalityManagementView extends StatefulWidget {
  /// Creates the page on [gui].
  ///
  /// [onSessionExpired] gets the message of a 401 and opens the login page.
  const MunicipalityManagementView({
    required this.gui,
    required this.onSessionExpired,
    super.key,
  });

  /// Calls of the Region Management subsystem.
  final RegionGUI gui;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Title of the list.
  static const String title = 'COMUNI REGISTRATI';

  /// Subtitle of the list, shown in the light theme only, as on the other
  /// lists of the web app.
  static const String subtitle =
      'Comuni del territorio con un account sulla piattaforma.';

  /// Label of the button that opens the form; a "+" icon comes before it.
  static const String newMunicipalityLabel = 'Registra Comune';

  /// Text shown when there are no municipalities yet.
  static const String emptyMessage = 'Nessun Comune registrato';

  /// Headers of the table.
  static const List<String> headers = <String>[
    'Nome',
    'Provincia',
    'E-mail PEC',
  ];

  /// Title of the form.
  static const String formTitle = 'Modulo registrazione nuovo Comune';

  /// Label of the name, without the asterisk.
  static const String nameLabel = 'Nome';

  /// Label of the province, without the asterisk.
  static const String provinceLabel = 'Provincia';

  /// Label of the PEC, without the asterisk.
  static const String emailLabel = 'E-mail PEC';

  /// Hint of the name.
  static const String nameHint = 'Es. Cicciano';

  /// Text of the list of the provinces before one is chosen.
  static const String provinceHint = 'Selezionare la provincia';

  /// Title of the error block.
  static const String warningTitle = 'ATTENZIONE!';

  /// Label of the button that registers the municipality.
  static const String confirmLabel = 'Genera Credenziali';

  /// Label of the cancel button.
  static const String cancelLabel = 'Annulla';

  /// Title of [RegistrationOutcomeView] after the registration.
  static const String outcomeTitle = 'Credenziali del nuovo Comune';

  /// Note of [RegistrationOutcomeView]: how to send the credentials.
  static const String outcomeNote =
      'Inviare le credenziali alla PEC del Comune dalla casella PEC della '
      'Regione.';

  /// Key of "+ Registra Comune".
  static const Key newMunicipalityKey = ValueKey<String>('municipality-new');

  /// Key of the name field.
  static const Key nameKey = ValueKey<String>('municipality-name');

  /// Key of the province field.
  static const Key provinceKey = ValueKey<String>('municipality-province');

  /// Key of the PEC field.
  static const Key emailKey = ValueKey<String>('municipality-email');

  /// Key of "Genera Credenziali".
  static const Key confirmKey = ValueKey<String>('municipality-confirm');

  /// Key of "Annulla".
  static const Key cancelKey = ValueKey<String>('municipality-cancel');

  /// Key of the error block.
  static const Key warningKey = ValueKey<String>('municipality-warning');

  /// Narrowest page with the wide margins; below it they get smaller.
  static const double narrowWidth = 560;

  @override
  State<MunicipalityManagementView> createState() =>
      MunicipalityManagementViewState();
}

/// State of [MunicipalityManagementView].
class MunicipalityManagementViewState
    extends State<MunicipalityManagementView> {
  final TextEditingController _name = TextEditingController();
  final TextEditingController _email = TextEditingController();
  String? _province;
  late Future<List<MunicipalitySummary>> _municipalities;
  bool _showForm = false;
  Set<String> _invalidFields = <String>{};
  String? _warning;
  bool _sending = false;
  MunicipalityRegistered? _registered;

  @override
  void initState() {
    super.initState();
    _municipalities = _load();
  }

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    super.dispose();
  }

  /// Opens the empty form.
  void selectNewMunicipality() {
    setState(() {
      _name.clear();
      _email.clear();
      _province = null;
      _invalidFields = <String>{};
      _warning = null;
      _showForm = true;
    });
  }

  /// Sends the data of the form (RF_GR_5).
  Future<void> enterDataAndGenerateCredentials() async {
    if (_sending) {
      return;
    }
    final MunicipalityData data = MunicipalityData(
      name: _name.text,
      province: _province,
      email: _email.text,
    );
    setState(() {
      _sending = true;
      _warning = null;
      _invalidFields = <String>{};
    });
    try {
      final MunicipalityRegistered registered = await widget.gui
          .createMunicipality(data);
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
  void showCredentials(MunicipalityRegistered registered) {
    setState(() => _registered = registered);
  }

  /// Returns to the list without registering a municipality.
  void selectCancel() {
    setState(() => _showForm = false);
  }

  /// Leaves the credentials for the list, read again with the new
  /// municipality.
  void backToList() {
    setState(() {
      _registered = null;
      _showForm = false;
      _municipalities = _load();
    });
  }

  /// Reads the municipalities; a 401 sends the user back to the login page.
  Future<List<MunicipalitySummary>> _load() async {
    try {
      return await widget.gui.listMunicipalities();
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      }
      rethrow;
    }
  }

  void _reload() {
    setState(() {
      _municipalities = _load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final MunicipalityRegistered? registered = _registered;
    if (registered != null) {
      return RegistrationOutcomeView(
        title: MunicipalityManagementView.outcomeTitle,
        message: registered.message,
        username: registered.username,
        password: registered.password,
        note: MunicipalityManagementView.outcomeNote,
        onBack: backToList,
      );
    }
    return LayoutBuilder(
      builder: (context, constraints) {
        final bool narrow =
            constraints.maxWidth < MunicipalityManagementView.narrowWidth;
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
                      MunicipalityManagementView.title,
                      style: TextStyle(
                        color: brightSideAmber,
                        fontSize: narrow ? 24 : 38,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    if (!dark)
                      Text(
                        MunicipalityManagementView.subtitle,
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
                child: _NewMunicipalityButton(onPressed: selectNewMunicipality),
              ),
            ],
          ),
          const SizedBox(height: 24),
          FutureBuilder<List<MunicipalitySummary>>(
            future: _municipalities,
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
              final List<MunicipalitySummary> municipalities = snapshot.data!;
              if (municipalities.isEmpty) {
                return Align(
                  alignment: Alignment.topLeft,
                  child: Text(
                    MunicipalityManagementView.emptyMessage,
                    style: TextStyle(color: colors.textPrimary),
                  ),
                );
              }
              return _MunicipalityTable(municipalities: municipalities);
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
              _Warning(
                key: MunicipalityManagementView.warningKey,
                message: _warning!,
              ),
            const SizedBox(height: 12),
            Text(
              MunicipalityManagementView.formTitle,
              style: TextStyle(
                color: brightSideAmber,
                fontSize: narrow ? 22 : 30,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 16),
            _label(context, MunicipalityManagementView.nameLabel),
            TextField(
              key: MunicipalityManagementView.nameKey,
              controller: _name,
              enabled: !_sending,
              decoration: _decoration(
                _invalidFields.contains('name'),
                hint: MunicipalityManagementView.nameHint,
              ),
            ),
            const SizedBox(height: 16),
            _provinceField(context),
            const SizedBox(height: 16),
            _label(context, MunicipalityManagementView.emailLabel),
            TextField(
              key: MunicipalityManagementView.emailKey,
              controller: _email,
              enabled: !_sending,
              keyboardType: TextInputType.emailAddress,
              decoration: _decoration(_invalidFields.contains('email')),
            ),
            const SizedBox(height: 28),
            Wrap(
              spacing: 24,
              runSpacing: 12,
              children: [
                FilledButton(
                  key: MunicipalityManagementView.confirmKey,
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
                      : const Text(MunicipalityManagementView.confirmLabel),
                ),
                OutlinedButton(
                  key: MunicipalityManagementView.cancelKey,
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
                  child: const Text(MunicipalityManagementView.cancelLabel),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _label(BuildContext context, String text) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return Padding(
      padding: const EdgeInsets.only(left: 7, bottom: 6),
      child: Text.rich(
        TextSpan(
          text: text,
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
    );
  }

  InputDecoration _decoration(bool invalid, {String? hint}) {
    final OutlineInputBorder border = OutlineInputBorder(
      borderRadius: const BorderRadius.all(Radius.circular(27)),
      borderSide: BorderSide(
        color: invalid ? brightSideError : brightSideAmber,
        width: 2,
      ),
    );
    return InputDecoration(
      hintText: hint,
      contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 17),
      enabledBorder: border,
      focusedBorder: border,
      disabledBorder: border,
      border: border,
    );
  }

  Widget _provinceField(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _label(context, MunicipalityManagementView.provinceLabel),
        DropdownButtonFormField<String>(
          key: MunicipalityManagementView.provinceKey,
          initialValue: _province,
          isExpanded: true,
          iconEnabledColor: brightSideAmber,
          style: TextStyle(color: colors.textPrimary, fontSize: 16),
          decoration: _decoration(
            _invalidFields.contains('province'),
            hint: MunicipalityManagementView.provinceHint,
          ),
          items: [
            for (final MapEntry<String, String> province
                in Provinces.labels.entries)
              DropdownMenuItem<String>(
                value: province.key,
                child: Text(province.value),
              ),
          ],
          onChanged: _sending
              ? null
              : (province) => setState(() => _province = province),
        ),
      ],
    );
  }
}

/// "+ Registra Comune": gold button of the page header, like "+ Registra
/// installatore".
class _NewMunicipalityButton extends StatelessWidget {
  const _NewMunicipalityButton({required this.onPressed});

  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return FilledButton(
      key: MunicipalityManagementView.newMunicipalityKey,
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
          Flexible(
            child: Text(MunicipalityManagementView.newMunicipalityLabel),
          ),
        ],
      ),
    );
  }
}

/// Table of the municipalities: three columns that share the width of the
/// page and wrap long texts, so it fits a phone too.
class _MunicipalityTable extends StatelessWidget {
  const _MunicipalityTable({required this.municipalities});

  final List<MunicipalitySummary> municipalities;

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
          2: FlexColumnWidth(1.5),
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
                i < MunicipalityManagementView.headers.length;
                i++
              )
                _cell(
                  Text(MunicipalityManagementView.headers[i], style: header),
                  first: i == 0,
                  height: 64,
                ),
            ],
          ),
          for (final MunicipalitySummary municipality in municipalities)
            TableRow(
              key: ValueKey<int>(municipality.id),
              children: [
                _cell(
                  Text(
                    municipality.name,
                    style: cell.copyWith(fontWeight: FontWeight.w700),
                  ),
                  first: true,
                ),
                _cell(Text(municipality.provinceLabel, style: cell)),
                _cell(Text(municipality.email, style: cell)),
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
            MunicipalityManagementView.warningTitle,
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
