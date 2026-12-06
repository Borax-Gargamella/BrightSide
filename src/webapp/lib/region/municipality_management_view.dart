/// "Gestione Comuni": the municipalities of the region, the creation of
/// their accounts (RF_GR_5), the changes of their profile (RF_GR_1,
/// RF_GU_3), their new credentials (RF_GR_2, RF_GU_2) and their disabling
/// and enabling (RF_GR_3).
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
///
/// Each municipality has "Modifica" (in the column "Azioni" of the table, or
/// on its card when the page is narrower than [cardWidth]), which opens the
/// same form filled in ("Modifica account Comune", "Salva modifiche"); after
/// the change the list is read again and the message of the backend is shown
/// in a SnackBar.
///
/// Next to "Modifica", "Nuove credenziali" asks for a confirmation, then
/// shows the new password once in [RegistrationOutcomeView], titled
/// "Nuove credenziali del Comune" (RF_GR_2, RF_GU_2); while it runs the
/// button shows a spinner and the buttons of the rows are disabled, and an
/// error is shown in a SnackBar.
///
/// Last comes "Disabilita", or "Riabilita" for a municipality marked
/// "Disabilitato" (RF_GR_3): after a confirmation the municipality can no
/// longer log in, or can again, while its campaigns stay; the message of the
/// backend is shown in a SnackBar and the list is read again, with the same
/// spinner and disabled buttons as "Nuove credenziali".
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
    'Azioni',
  ];

  /// Title of the form.
  static const String formTitle = 'Modulo registrazione nuovo Comune';

  /// Title of the form when it changes a municipality (RF_GR_1).
  static const String editFormTitle = 'Modifica account Comune';

  /// Label of the button of each municipality that opens the form filled in.
  static const String editLabel = 'Modifica';

  /// Label of the button that saves the changes of a municipality.
  static const String saveLabel = 'Salva modifiche';

  /// Label of the button of each municipality that generates a new password
  /// (RF_GR_2).
  static const String newCredentialsLabel = 'Nuove credenziali';

  /// Question of the dialog before new credentials are generated.
  static String newCredentialsQuestion(String name) =>
      'Generare nuove credenziali per «$name»?';

  /// Consequence shown under [newCredentialsQuestion].
  static const String newCredentialsConsequence =
      'La password attuale non funzionerà più.';

  /// Label of the button of the dialog that generates the credentials.
  static const String generateLabel = 'Genera';

  /// Label of the button that disables a municipality (RF_GR_3).
  static const String disableLabel = 'Disabilita';

  /// Label of the button that enables a disabled municipality again.
  static const String enableLabel = 'Riabilita';

  /// Badge next to the name of a disabled municipality.
  static const String disabledBadge = 'Disabilitato';

  /// Question of the dialog before a municipality is disabled.
  static String disableQuestion(String name) =>
      'Disabilitare il Comune «$name»?';

  /// Consequence shown under [disableQuestion].
  static const String disableConsequence =
      "Non potrà più effettuare l'accesso; le sue campagne restano.";

  /// Question of the dialog before a municipality is enabled again.
  static String enableQuestion(String name) => 'Riabilitare il Comune «$name»?';

  /// Consequence shown under [enableQuestion].
  static const String enableConsequence =
      "Potrà di nuovo effettuare l'accesso con le credenziali attuali.";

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

  /// Title of [RegistrationOutcomeView] after new credentials (RF_GR_2).
  static const String newCredentialsTitle = 'Nuove credenziali del Comune';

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

  /// Key of "Modifica" of the municipality [id].
  static Key editKey(int id) => ValueKey<String>('municipality-edit-$id');

  /// Key of "Nuove credenziali" of the municipality [id].
  static Key newCredentialsKey(int id) =>
      ValueKey<String>('municipality-new-credentials-$id');

  /// Key of "Genera" in the dialog.
  static const Key generateKey = ValueKey<String>('municipality-generate');

  /// Key of "Annulla" in the dialog.
  static const Key generateCancelKey = ValueKey<String>(
    'municipality-generate-cancel',
  );

  /// Key of "Disabilita" or "Riabilita" of the municipality [id].
  static Key toggleKey(int id) => ValueKey<String>('municipality-toggle-$id');

  /// Key of the "Disabilitato" badge of the municipality [id].
  static Key disabledBadgeKey(int id) =>
      ValueKey<String>('municipality-disabled-$id');

  /// Key of the button of the dialog that disables or enables.
  static const Key toggleConfirmKey = ValueKey<String>(
    'municipality-toggle-confirm',
  );

  /// Key of "Annulla" in the dialog of "Disabilita" and "Riabilita".
  static const Key toggleCancelKey = ValueKey<String>(
    'municipality-toggle-cancel',
  );

  /// Narrowest page with the wide margins; below it they get smaller.
  static const double narrowWidth = 560;

  /// Narrowest page with the table; below it each municipality is a card.
  static const double cardWidth = 640;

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

  /// The municipality of the form, when it changes one instead of creating
  /// one.
  MunicipalitySummary? _editing;

  /// Whether [_registered] holds new credentials of an existing
  /// municipality rather than those of a new one.
  bool _newCredentials = false;

  /// Id of the municipality whose "Nuove credenziali" shows a spinner.
  int? _regeneratingId;

  /// Id of the municipality whose "Disabilita" or "Riabilita" shows a
  /// spinner.
  int? _togglingId;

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
    if (_sending) {
      return;
    }
    setState(() {
      _name.clear();
      _email.clear();
      _province = null;
      _invalidFields = <String>{};
      _warning = null;
      _editing = null;
      _showForm = true;
    });
  }

  /// Opens the form filled in with [municipality], to change it (RF_GR_1).
  void selectEditMunicipality(MunicipalitySummary municipality) {
    if (_sending) {
      return;
    }
    setState(() {
      _name.text = municipality.name;
      _email.text = municipality.email;
      _province = municipality.province;
      _invalidFields = <String>{};
      _warning = null;
      _editing = municipality;
      _showForm = true;
    });
  }

  /// Sends the changes of the form; on success the list is read again and
  /// the message of the backend is shown in a SnackBar (RF_GR_1, RF_GU_3).
  Future<void> saveMunicipalityChanges() async {
    final MunicipalitySummary? municipality = _editing;
    if (_sending || municipality == null) {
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
      final String message = await widget.gui.updateMunicipality(
        municipality.id,
        data,
      );
      if (!mounted) {
        return;
      }
      showOutcome(context, message);
      setState(() {
        _editing = null;
        _showForm = false;
        _municipalities = _load();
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

  /// Asks for a confirmation, then generates new credentials for
  /// [municipality] and shows them once (RF_GR_2, RF_GU_2).
  Future<void> selectNewCredentials(MunicipalitySummary municipality) async {
    if (_sending) {
      return;
    }
    final bool confirmed =
        await showDialog<bool>(
          context: context,
          builder: (context) => AlertDialog(
            title: Text(
              MunicipalityManagementView.newCredentialsQuestion(
                municipality.name,
              ),
            ),
            content: const Text(
              MunicipalityManagementView.newCredentialsConsequence,
            ),
            actions: [
              TextButton(
                key: MunicipalityManagementView.generateCancelKey,
                onPressed: () => Navigator.of(context).pop(false),
                child: const Text(MunicipalityManagementView.cancelLabel),
              ),
              FilledButton(
                key: MunicipalityManagementView.generateKey,
                onPressed: () => Navigator.of(context).pop(true),
                style: FilledButton.styleFrom(
                  backgroundColor: brightSideAmber,
                  foregroundColor: brightSideBlack,
                ),
                child: const Text(MunicipalityManagementView.generateLabel),
              ),
            ],
          ),
        ) ??
        false;
    if (!confirmed || !mounted || _sending) {
      return;
    }
    setState(() {
      _sending = true;
      _regeneratingId = municipality.id;
    });
    try {
      final MunicipalityRegistered credentials = await widget.gui
          .regenerateMunicipalityCredentials(municipality.id);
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
        if (error.code == 'FORBIDDEN') {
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

  /// Asks for a confirmation, then disables [municipality], or enables it
  /// again when it is disabled (RF_GR_3); the message of the backend is
  /// shown in a SnackBar and the list is read again.
  Future<void> selectToggleActive(MunicipalitySummary municipality) async {
    if (_sending) {
      return;
    }
    final bool disable = municipality.active;
    final bool confirmed =
        await showDialog<bool>(
          context: context,
          builder: (context) => AlertDialog(
            title: Text(
              disable
                  ? MunicipalityManagementView.disableQuestion(
                      municipality.name,
                    )
                  : MunicipalityManagementView.enableQuestion(
                      municipality.name,
                    ),
            ),
            content: Text(
              disable
                  ? MunicipalityManagementView.disableConsequence
                  : MunicipalityManagementView.enableConsequence,
            ),
            actions: [
              TextButton(
                key: MunicipalityManagementView.toggleCancelKey,
                onPressed: () => Navigator.of(context).pop(false),
                child: const Text(MunicipalityManagementView.cancelLabel),
              ),
              FilledButton(
                key: MunicipalityManagementView.toggleConfirmKey,
                onPressed: () => Navigator.of(context).pop(true),
                style: FilledButton.styleFrom(
                  backgroundColor: brightSideAmber,
                  foregroundColor: brightSideBlack,
                ),
                child: Text(
                  disable
                      ? MunicipalityManagementView.disableLabel
                      : MunicipalityManagementView.enableLabel,
                ),
              ),
            ],
          ),
        ) ??
        false;
    if (!confirmed || !mounted || _sending) {
      return;
    }
    setState(() {
      _sending = true;
      _togglingId = municipality.id;
    });
    try {
      final String message = disable
          ? await widget.gui.disableMunicipality(municipality.id)
          : await widget.gui.enableMunicipality(municipality.id);
      if (mounted) {
        showOutcome(context, message);
        _reload();
      }
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      } else {
        showOutcome(context, error.message, isError: true);
        if (error.code == 'FORBIDDEN') {
          _reload();
        }
      }
    } finally {
      if (mounted) {
        setState(() {
          _sending = false;
          _togglingId = null;
        });
      }
    }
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

  /// Returns to the list without registering or changing a municipality.
  void selectCancel() {
    setState(() {
      _showForm = false;
      _editing = null;
    });
  }

  /// Leaves the credentials for the list, read again with the new
  /// municipality.
  void backToList() {
    setState(() {
      _registered = null;
      _newCredentials = false;
      _showForm = false;
      _editing = null;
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
        title: _newCredentials
            ? MunicipalityManagementView.newCredentialsTitle
            : MunicipalityManagementView.outcomeTitle,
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
            : _list(
                context,
                narrow: narrow,
                cards:
                    constraints.maxWidth < MunicipalityManagementView.cardWidth,
              );
      },
    );
  }

  Widget _list(
    BuildContext context, {
    required bool narrow,
    required bool cards,
  }) {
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
              final _Actions actions = _Actions(
                enabled: !_sending,
                regeneratingId: _regeneratingId,
                togglingId: _togglingId,
                onEdit: selectEditMunicipality,
                onNewCredentials: selectNewCredentials,
                onToggleActive: selectToggleActive,
              );
              return cards
                  ? _MunicipalityCards(
                      municipalities: municipalities,
                      actions: actions,
                    )
                  : _MunicipalityTable(
                      municipalities: municipalities,
                      actions: actions,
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
              _Warning(
                key: MunicipalityManagementView.warningKey,
                message: _warning!,
              ),
            const SizedBox(height: 12),
            Text(
              editing
                  ? MunicipalityManagementView.editFormTitle
                  : MunicipalityManagementView.formTitle,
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
                  onPressed: _sending
                      ? null
                      : editing
                      ? saveMunicipalityChanges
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
                              ? MunicipalityManagementView.saveLabel
                              : MunicipalityManagementView.confirmLabel,
                        ),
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

/// Table of the municipalities: four columns that share the width of the
/// page and wrap long texts; the name of a disabled municipality has the
/// "Disabilitato" badge; "Azioni" holds "Modifica", "Nuove credenziali" and
/// "Disabilita" or "Riabilita".
class _MunicipalityTable extends StatelessWidget {
  const _MunicipalityTable({
    required this.municipalities,
    required this.actions,
  });

  final List<MunicipalitySummary> municipalities;

  /// The buttons of each municipality.
  final _Actions actions;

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
          3: FlexColumnWidth(),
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
                  Wrap(
                    spacing: 8,
                    runSpacing: 4,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text(
                        municipality.name,
                        style: cell.copyWith(fontWeight: FontWeight.w700),
                      ),
                      if (!municipality.active)
                        _DisabledBadge(municipalityId: municipality.id),
                    ],
                  ),
                  first: true,
                ),
                _cell(Text(municipality.provinceLabel, style: cell)),
                _cell(Text(municipality.email, style: cell)),
                _cell(
                  Align(
                    alignment: Alignment.centerLeft,
                    child: actions.of(municipality),
                  ),
                ),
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

/// The municipalities as cards, one under the other, on a page narrower
/// than [MunicipalityManagementView.cardWidth]: name, with the
/// "Disabilitato" badge when disabled, province, PEC, "Modifica", "Nuove
/// credenziali" and "Disabilita" or "Riabilita".
class _MunicipalityCards extends StatelessWidget {
  const _MunicipalityCards({
    required this.municipalities,
    required this.actions,
  });

  final List<MunicipalitySummary> municipalities;

  /// The buttons of each municipality.
  final _Actions actions;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    final Color border = dark ? brightSideDarkCardBorder : brightSideCardBorder;
    final TextStyle text = TextStyle(
      color: colors.textPrimary,
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final MunicipalitySummary municipality in municipalities)
          Container(
            key: ValueKey<int>(municipality.id),
            margin: const EdgeInsets.only(bottom: 12),
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
            decoration: BoxDecoration(
              border: Border.all(color: border),
              borderRadius: const BorderRadius.all(Radius.circular(20)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Text(
                      municipality.name,
                      style: text.copyWith(
                        fontSize: 16,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    if (!municipality.active)
                      _DisabledBadge(municipalityId: municipality.id),
                  ],
                ),
                const SizedBox(height: 4),
                Text(municipality.provinceLabel, style: text),
                const SizedBox(height: 2),
                Text(municipality.email, style: text),
                const SizedBox(height: 10),
                actions.of(municipality),
              ],
            ),
          ),
      ],
    );
  }
}

/// What the buttons of each municipality do, in the table and on the
/// cards.
class _Actions {
  const _Actions({
    required this.enabled,
    required this.regeneratingId,
    required this.togglingId,
    required this.onEdit,
    required this.onNewCredentials,
    required this.onToggleActive,
  });

  /// Whether the buttons can be pressed: not while a request runs.
  final bool enabled;

  /// Id of the municipality whose "Nuove credenziali" shows a spinner.
  final int? regeneratingId;

  /// Opens the form filled in with a municipality.
  final ValueChanged<MunicipalitySummary> onEdit;

  /// Id of the municipality whose "Disabilita" or "Riabilita" shows a
  /// spinner.
  final int? togglingId;

  /// Asks for and shows new credentials of a municipality.
  final ValueChanged<MunicipalitySummary> onNewCredentials;

  /// Asks for a confirmation and disables or enables a municipality.
  final ValueChanged<MunicipalitySummary> onToggleActive;

  /// "Modifica", "Nuove credenziali" and "Disabilita" or "Riabilita" of
  /// [municipality], one under the other when there is no room side by side.
  Widget of(MunicipalitySummary municipality) {
    final bool regenerating = regeneratingId == municipality.id;
    final bool toggling = togglingId == municipality.id;
    final ButtonStyle style = OutlinedButton.styleFrom(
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
          key: MunicipalityManagementView.editKey(municipality.id),
          onPressed: enabled ? () => onEdit(municipality) : null,
          style: style,
          child: const Text(MunicipalityManagementView.editLabel),
        ),
        OutlinedButton(
          key: MunicipalityManagementView.newCredentialsKey(municipality.id),
          onPressed: enabled ? () => onNewCredentials(municipality) : null,
          style: style,
          child: regenerating
              ? const SizedBox.square(
                  dimension: 16,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: brightSideAmber,
                  ),
                )
              : const Text(MunicipalityManagementView.newCredentialsLabel),
        ),
        OutlinedButton(
          key: MunicipalityManagementView.toggleKey(municipality.id),
          onPressed: enabled ? () => onToggleActive(municipality) : null,
          style: style,
          child: toggling
              ? const SizedBox.square(
                  dimension: 16,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: brightSideAmber,
                  ),
                )
              : Text(
                  municipality.active
                      ? MunicipalityManagementView.disableLabel
                      : MunicipalityManagementView.enableLabel,
                ),
        ),
      ],
    );
  }
}

/// "Disabilitato": small badge in the error colour next to the name of a
/// disabled municipality (RF_GR_3).
class _DisabledBadge extends StatelessWidget {
  const _DisabledBadge({required this.municipalityId});

  final int municipalityId;

  @override
  Widget build(BuildContext context) {
    return Container(
      key: MunicipalityManagementView.disabledBadgeKey(municipalityId),
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        border: Border.all(color: brightSideError),
        borderRadius: const BorderRadius.all(Radius.circular(10)),
      ),
      child: const Text(
        MunicipalityManagementView.disabledBadge,
        style: TextStyle(
          color: brightSideError,
          fontSize: 12,
          fontWeight: FontWeight.w700,
        ),
      ),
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
