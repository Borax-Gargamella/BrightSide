/// "Regione": the regions of the platform, the creation of their accounts
/// (RF_GA_1) and the changes the regions ask for (RF_GA_2).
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
///
/// Each row has "Modifica", which opens the same form filled in with the
/// region ("Modifica account Regione", "Salva modifiche"), and "Nuove
/// credenziali", which asks for a confirmation and then shows the new
/// credentials in [RegistrationOutcomeView] (RF_GA_2).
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
  static const List<String> headers = <String>['Nome', 'E-mail', 'Azioni'];

  /// Title of the form.
  static const String formTitle = 'Modulo creazione account Regione';

  /// Title of the form that changes a region (RF_GA_2).
  static const String editFormTitle = 'Modifica account Regione';

  /// Label of the button of a row that opens the filled-in form.
  static const String editLabel = 'Modifica';

  /// Label of the button of a row that generates a new password.
  static const String newCredentialsLabel = 'Nuove credenziali';

  /// Label of the button that saves the changes of a region.
  static const String saveLabel = 'Salva modifiche';

  /// Question of the dialog before new credentials are generated.
  static String newCredentialsQuestion(String name) =>
      'Generare nuove credenziali per «$name»?';

  /// Consequence shown under [newCredentialsQuestion].
  static const String newCredentialsConsequence =
      'La password attuale non funzionerà più.';

  /// Label of the button of the dialog that generates the credentials.
  static const String generateLabel = 'Genera';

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

  /// Title of [RegistrationOutcomeView] after new credentials (RF_GA_2).
  static const String newCredentialsTitle = 'Nuove credenziali della Regione';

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

  /// Key of "Modifica" of the region [id].
  static Key editKey(int id) => ValueKey<String>('region-edit-$id');

  /// Key of "Nuove credenziali" of the region [id].
  static Key newCredentialsKey(int id) =>
      ValueKey<String>('region-new-credentials-$id');

  /// Key of "Genera" in the dialog.
  static const Key generateKey = ValueKey<String>('region-generate');

  /// Key of "Annulla" in the dialog.
  static const Key generateCancelKey = ValueKey<String>(
    'region-generate-cancel',
  );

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

  /// The region of the form, when it changes one instead of creating one.
  RegionSummary? _editing;

  /// Id of the region whose credentials are being generated.
  int? _regeneratingId;

  /// Whether [_registered] holds new credentials of an existing region.
  bool _newCredentials = false;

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
      _editing = null;
      _showForm = true;
    });
  }

  /// Opens the form filled in with [region], to change it (RF_GA_2).
  void selectEditRegion(RegionSummary region) {
    if (_sending) {
      return;
    }
    setState(() {
      _name.text = region.name;
      _email.text = region.email;
      _invalidFields = <String>{};
      _warning = null;
      _editing = region;
      _showForm = true;
    });
  }

  /// Sends the changes of the form; on success the list is read again and
  /// the message of the backend is shown in a SnackBar (RF_GA_2).
  Future<void> saveRegionChanges() async {
    final RegionSummary? region = _editing;
    if (_sending || region == null) {
      return;
    }
    final RegionData data = RegionData(name: _name.text, email: _email.text);
    setState(() {
      _sending = true;
      _warning = null;
      _invalidFields = <String>{};
    });
    try {
      final String message = await widget.gui.updateRegion(region.id, data);
      if (!mounted) {
        return;
      }
      showOutcome(context, message);
      setState(() {
        _editing = null;
        _showForm = false;
        _regions = _load();
      });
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

  /// Asks for a confirmation, then generates new credentials for [region]
  /// and shows them once (RF_GA_2, RF_GU_3).
  Future<void> selectNewCredentials(RegionSummary region) async {
    if (_sending) {
      return;
    }
    final bool confirmed =
        await showDialog<bool>(
          context: context,
          builder: (context) => AlertDialog(
            title: Text(RegionView.newCredentialsQuestion(region.name)),
            content: const Text(RegionView.newCredentialsConsequence),
            actions: [
              TextButton(
                key: RegionView.generateCancelKey,
                onPressed: () => Navigator.of(context).pop(false),
                child: const Text(RegionView.cancelLabel),
              ),
              FilledButton(
                key: RegionView.generateKey,
                onPressed: () => Navigator.of(context).pop(true),
                style: FilledButton.styleFrom(
                  backgroundColor: brightSideAmber,
                  foregroundColor: brightSideBlack,
                ),
                child: const Text(RegionView.generateLabel),
              ),
            ],
          ),
        ) ??
        false;
    if (!confirmed || !mounted) {
      return;
    }
    setState(() {
      _sending = true;
      _regeneratingId = region.id;
    });
    try {
      final RegionRegistered credentials = await widget.gui
          .regenerateRegionCredentials(region.id);
      if (mounted) {
        setState(() => _newCredentials = true);
        showCredentials(credentials);
      }
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      } else {
        showOutcome(context, error.message, isError: true);
        if (error.code == 'NOT_FOUND') {
          _reload();
        }
      }
    } finally {
      if (mounted) {
        setState(() {
          _sending = false;
          _regeneratingId = null;
        });
      }
    }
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

  /// Returns to the list without creating or changing a region.
  void selectCancel() {
    setState(() {
      _showForm = false;
      _editing = null;
    });
  }

  /// Leaves the credentials for the list, read again with the new region.
  void backToList() {
    setState(() {
      _registered = null;
      _newCredentials = false;
      _showForm = false;
      _editing = null;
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
        title: _newCredentials
            ? RegionView.newCredentialsTitle
            : RegionView.outcomeTitle,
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
              return _RegionTable(
                regions: regions,
                enabled: !_sending,
                regeneratingId: _regeneratingId,
                onEdit: selectEditRegion,
                onNewCredentials: selectNewCredentials,
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _form(BuildContext context, {required bool narrow}) {
    final bool editing = _editing != null;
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
              editing ? RegionView.editFormTitle : RegionView.formTitle,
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
                  onPressed: _sending
                      ? null
                      : editing
                      ? saveRegionChanges
                      : enterDataAndGenerateCredentials,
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
                      : Text(
                          editing
                              ? RegionView.saveLabel
                              : RegionView.confirmLabel,
                        ),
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

/// Table of the regions: three columns that share the width of the page and
/// wrap long texts and the buttons of "Azioni", so it fits a phone too.
class _RegionTable extends StatelessWidget {
  const _RegionTable({
    required this.regions,
    required this.enabled,
    required this.regeneratingId,
    required this.onEdit,
    required this.onNewCredentials,
  });

  final List<RegionSummary> regions;

  /// Whether the buttons of the rows can be pressed: not while a request
  /// runs.
  final bool enabled;

  /// Id of the region whose "Nuove credenziali" shows a spinner.
  final int? regeneratingId;

  final ValueChanged<RegionSummary> onEdit;
  final ValueChanged<RegionSummary> onNewCredentials;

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
          2: FlexColumnWidth(),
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
                _cell(_actions(region)),
              ],
            ),
        ],
      ),
    );
  }

  /// "Modifica" and "Nuove credenziali", one under the other when the
  /// column is narrow.
  Widget _actions(RegionSummary region) {
    final bool regenerating = regeneratingId == region.id;
    ButtonStyle style() => OutlinedButton.styleFrom(
      foregroundColor: brightSideAmber,
      side: BorderSide(
        color: enabled ? brightSideAmber : brightSideAmber.withAlpha(97),
        width: 2,
      ),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.all(Radius.circular(12)),
      ),
    );
    return Wrap(
      spacing: 8,
      runSpacing: 6,
      children: [
        OutlinedButton(
          key: RegionView.editKey(region.id),
          onPressed: enabled ? () => onEdit(region) : null,
          style: style(),
          child: const Text(RegionView.editLabel),
        ),
        OutlinedButton(
          key: RegionView.newCredentialsKey(region.id),
          onPressed: enabled ? () => onNewCredentials(region) : null,
          style: style(),
          child: regenerating
              ? const SizedBox.square(
                  dimension: 16,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: brightSideAmber,
                  ),
                )
              : const Text(RegionView.newCredentialsLabel),
        ),
      ],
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
