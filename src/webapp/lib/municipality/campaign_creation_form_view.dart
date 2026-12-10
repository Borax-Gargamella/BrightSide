/// "Modulo creazione nuova campagna" (UC_GCO_1, web UI spec pages 3 to 6),
/// also used to edit a campaign (RF_GCO_2).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'municipality_dashboard_view.dart';
import 'municipality_gui.dart';

/// Today's date, without the time; the tests pass a fixed one.
typedef Today = DateTime Function();

DateTime _today() {
  final DateTime now = DateTime.now();
  return DateTime(now.year, now.month, now.day);
}

final RegExp _digits = RegExp(r'^[0-9]+$');

/// Form that creates a campaign of the municipality, or edits one when
/// [CampaignCreationFormView.campaign] is given (RF_GCO_2).
///
/// Errors of the fields or of the dates are shown once, in the "ATTENZIONE!"
/// block under the threshold, and the fields named by the API get a red
/// border (web UI spec, pages 4 and 5). A failed save is shown at the top of
/// the page (page 6).
class CampaignCreationFormView extends StatefulWidget {
  /// Creates the form on [gui].
  ///
  /// [onCreated] gets the message of the created or changed campaign;
  /// [onCancel] closes the form without saving (flow 3.a2); [onNewCampaign]
  /// opens an empty form again; [onSessionExpired] gets the message of a 401
  /// and opens the login page. With [campaign] the form is filled in with it
  /// and saves the changes (edit mode, RF_GCO_2).
  const CampaignCreationFormView({
    required this.gui,
    required this.onCreated,
    required this.onCancel,
    required this.onSessionExpired,
    this.onNewCampaign,
    this.today = _today,
    this.campaign,
    super.key,
  });

  /// Calls of the Municipality Management subsystem.
  final MunicipalityGUI gui;

  /// Called after the campaign is saved, with "Campagna creata con successo".
  final ValueChanged<String> onCreated;

  /// Returns to the dashboard without saving.
  final VoidCallback onCancel;

  /// Clears the session and opens the login page with the message of a 401:
  /// an expired or logged out token, which a new attempt could never fix.
  final ValueChanged<String> onSessionExpired;

  /// "+Nuova Campagna", kept on the form by the web UI spec.
  final VoidCallback? onNewCampaign;

  /// Date of today, the first date of the pickers.
  final Today today;

  /// The campaign to edit; null for a new campaign. When it is `OPEN`, only
  /// the closing date can change (RF_GCO_2).
  final CampaignSummary? campaign;

  /// Title of the page.
  static const String title = 'Modulo creazione nuova campagna';

  /// Title of the page in edit mode (RF_GCO_2).
  static const String editTitle = 'Modifica campagna';

  /// Label of the confirm button in edit mode (RF_GCO_2).
  static const String saveLabel = 'Salva modifiche';

  /// Notice of an open campaign in edit mode (RF_GCO_2).
  static const String openNotice =
      'La campagna è aperta: si può modificare solo la data di chiusura.';

  /// Labels of the fields, without the asterisk.
  static const String nameLabel = 'Nome Campagna';

  /// Label of the opening date.
  static const String openingDateLabel = 'Data di Apertura';

  /// Label of the closing date.
  static const String closingDateLabel = 'Data di Chiusura';

  /// Label of the minimum number of enrollments.
  static const String minEnrollmentsLabel =
      'Soglia Minima di Adesioni (numero > 0)';

  /// Label of the packages.
  static const String packagesLabel = 'Pacchetti Ammessi';

  /// Title of the error block.
  static const String warningTitle = 'ATTENZIONE!';

  /// Label of the confirm button.
  static const String confirmLabel = 'Conferma';

  /// Label of the cancel button.
  static const String cancelLabel = 'Annulla';

  /// Key of the name field.
  static const Key nameKey = ValueKey<String>('campaign-name');

  /// Key of the opening date field.
  static const Key openingDateKey = ValueKey<String>('campaign-opening-date');

  /// Key of the closing date field.
  static const Key closingDateKey = ValueKey<String>('campaign-closing-date');

  /// Key of the minimum enrollments field.
  static const Key minEnrollmentsKey = ValueKey<String>(
    'campaign-min-enrollments',
  );

  /// Key of the checkbox of the package [id].
  static Key packageKey(int id) => ValueKey<String>('campaign-package-$id');

  /// Key of "Conferma".
  static const Key confirmKey = ValueKey<String>('campaign-confirm');

  /// Key of "Annulla".
  static const Key cancelKey = ValueKey<String>('campaign-cancel');

  /// Key of the error block under the threshold.
  static const Key warningKey = ValueKey<String>('campaign-warning');

  /// Key of the system error at the top of the page.
  static const Key systemErrorKey = ValueKey<String>('campaign-system-error');

  /// Narrowest page with the two dates side by side; below it they are one
  /// under the other and the margins get smaller.
  static const double narrowWidth = 560;

  @override
  State<CampaignCreationFormView> createState() =>
      CampaignCreationFormViewState();
}

/// State of [CampaignCreationFormView], with the methods of SD_GCO_1.
class CampaignCreationFormViewState extends State<CampaignCreationFormView> {
  final TextEditingController _name = TextEditingController();
  final TextEditingController _minEnrollments = TextEditingController();
  final TextEditingController _openingText = TextEditingController();
  final TextEditingController _closingText = TextEditingController();
  late Future<List<PackageOption>> _packagesFuture;
  DateTime? _openingDate;
  DateTime? _closingDate;
  final Set<int> _packageIds = <int>{};
  Set<String> _invalidFields = <String>{};
  String? _warning;
  String? _systemError;
  bool _sending = false;
  bool _packagesTicked = false;

  /// Whether the form edits [CampaignCreationFormView.campaign].
  bool get _editing => widget.campaign != null;

  /// Whether only the closing date can change: an open campaign.
  bool get _closingDateOnly => widget.campaign?.status == 'OPEN';

  @override
  void initState() {
    super.initState();
    final CampaignSummary? campaign = widget.campaign;
    if (campaign != null) {
      _name.text = campaign.name;
      _openingDate = campaign.openingDate;
      _openingText.text = italianDate(campaign.openingDate);
      _closingDate = campaign.closingDate;
      _closingText.text = italianDate(campaign.closingDate);
      _minEnrollments.text = '${campaign.minEnrollments}';
    }
    _packagesFuture = _loadPackages();
  }

  /// Reads the packages; a 401 sends the user back to the login page. In
  /// edit mode the packages of the campaign are ticked, by name, the first
  /// time they are read.
  Future<List<PackageOption>> _loadPackages() async {
    try {
      final List<PackageOption> packages = await widget.gui
          .getAvailablePackages();
      final CampaignSummary? campaign = widget.campaign;
      if (campaign != null && !_packagesTicked) {
        _packagesTicked = true;
        _packageIds.addAll(
          packages
              .where((package) => campaign.packages.contains(package.name))
              .map((package) => package.id),
        );
      }
      return packages;
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      }
      rethrow;
    }
  }

  @override
  void dispose() {
    _name.dispose();
    _minEnrollments.dispose();
    _openingText.dispose();
    _closingText.dispose();
    super.dispose();
  }

  /// Shows the packages to choose from (SD_GCO_1, step 2.3).
  void showForm(List<PackageOption> packages) {
    setState(() {
      _packagesFuture = Future.value(packages);
    });
  }

  /// Sends the data of the form (SD_GCO_1, steps 3 and 3.1).
  Future<void> enterDataAndConfirm() async {
    if (_sending) {
      return;
    }
    final String threshold = _minEnrollments.text.trim();
    final CampaignData data = CampaignData(
      name: _name.text,
      openingDate: _openingDate,
      closingDate: _closingDate,
      minEnrollments: threshold.isEmpty
          ? null
          // Decimal digits only: `int.tryParse` alone would also read "0x10"
          // as 16 and "+5" as 5. Any other text goes to the backend, which
          // reports it.
          : _digits.hasMatch(threshold)
          ? int.tryParse(threshold) ?? threshold
          : threshold,
      packageIds: _packageIds.toList()..sort(),
    );
    setState(() {
      _sending = true;
      _warning = null;
      _systemError = null;
      _invalidFields = <String>{};
    });
    try {
      final CampaignSummary? campaign = widget.campaign;
      final String message = campaign != null
          ? await widget.gui.updateCampaign(campaign.id, data)
          : (await widget.gui.createCampaign(data)).message;
      if (mounted) {
        showMessage(message);
      }
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      } else if (error.code == 'INCONSISTENT_DATES') {
        highlightDatesAndShowWarning(error);
      } else if (error.fields.isNotEmpty) {
        highlightFieldsAndShowError(error);
      } else {
        showSystemError(error.message);
      }
    } finally {
      if (mounted) {
        setState(() => _sending = false);
      }
    }
  }

  /// Highlights the dates and shows the warning (flow 4.a2).
  void highlightDatesAndShowWarning(ApiException error) {
    setState(() {
      _invalidFields = error.fields.isEmpty
          ? <String>{'openingDate', 'closingDate'}
          : error.fields.toSet();
      _warning = error.message;
    });
  }

  /// Highlights the invalid fields and shows the error (flow 4.b2).
  void highlightFieldsAndShowError(ApiException error) {
    setState(() {
      _invalidFields = error.fields.toSet();
      _warning = error.message;
    });
  }

  /// Shows a failed save at the top of the page (flow 5.a2).
  void showSystemError(String message) {
    setState(() => _systemError = message);
  }

  /// Confirms the saved or changed campaign and returns to the dashboard
  /// (step 5.6).
  void showMessage(String message) => widget.onCreated(message);

  /// Closes the form without saving (flow 3.a1).
  void selectCancel() => closeFormAndReturnToDashboard();

  /// Returns to the dashboard (flow 3.a2).
  void closeFormAndReturnToDashboard() => widget.onCancel();

  Future<void> _pickDate(bool opening) async {
    final DateTime today = widget.today();
    final DateTime? current = opening ? _openingDate : _closingDate;
    final DateTime first = current != null && current.isBefore(today)
        ? current
        : today;
    // The opening date may be before today when the form stayed open past
    // midnight: the picker needs an initial date not before its first date.
    final DateTime proposed =
        current ?? (opening ? today : _openingDate ?? today);
    final DateTime? picked = await showDatePicker(
      context: context,
      initialDate: proposed.isBefore(first) ? first : proposed,
      firstDate: first,
      lastDate: DateTime(today.year + 10, 12, 31),
      initialEntryMode: DatePickerEntryMode.calendarOnly,
      locale: const Locale('it', 'IT'),
    );
    if (picked == null || !mounted) {
      return;
    }
    setState(() {
      if (opening) {
        _openingDate = picked;
        _openingText.text = italianDate(picked);
      } else {
        _closingDate = picked;
        _closingText.text = italianDate(picked);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) => _form(
        context,
        narrow: constraints.maxWidth < CampaignCreationFormView.narrowWidth,
      ),
    );
  }

  Widget _form(BuildContext context, {required bool narrow}) {
    final Widget openingDate = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _label(context, CampaignCreationFormView.openingDateLabel),
        _dateField(
          key: CampaignCreationFormView.openingDateKey,
          controller: _openingText,
          invalid: _invalidFields.contains('openingDate'),
          onTap: () => _pickDate(true),
          locked: _closingDateOnly,
        ),
      ],
    );
    final Widget closingDate = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _label(context, CampaignCreationFormView.closingDateLabel),
        _dateField(
          key: CampaignCreationFormView.closingDateKey,
          controller: _closingText,
          invalid: _invalidFields.contains('closingDate'),
          onTap: () => _pickDate(false),
        ),
      ],
    );
    return SingleChildScrollView(
      padding: narrow
          ? const EdgeInsets.fromLTRB(16, 16, 16, 16)
          : const EdgeInsets.fromLTRB(72, 20, 24, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (_systemError != null)
            _Warning(
              key: CampaignCreationFormView.systemErrorKey,
              message: _systemError!,
            ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 16,
            runSpacing: 12,
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text(
                _editing
                    ? CampaignCreationFormView.editTitle
                    : CampaignCreationFormView.title,
                style: TextStyle(
                  color: brightSideAmber,
                  fontSize: narrow ? 22 : 30,
                  fontWeight: FontWeight.w600,
                ),
              ),
              if (widget.onNewCampaign != null && !_editing)
                NewCampaignButton(onPressed: widget.onNewCampaign!),
            ],
          ),
          if (_closingDateOnly) ...[
            const SizedBox(height: 12),
            Padding(
              padding: const EdgeInsets.only(left: 7),
              child: Text(
                CampaignCreationFormView.openNotice,
                style: TextStyle(
                  color: BrightSideColors.of(context).textPrimary,
                  fontSize: 15,
                ),
              ),
            ),
          ],
          const SizedBox(height: 16),
          _label(context, CampaignCreationFormView.nameLabel),
          _field(
            key: CampaignCreationFormView.nameKey,
            controller: _name,
            invalid: _invalidFields.contains('name'),
            locked: _closingDateOnly,
          ),
          const SizedBox(height: 16),
          if (narrow) ...[
            openingDate,
            const SizedBox(height: 16),
            closingDate,
          ] else
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(child: openingDate),
                const SizedBox(width: 40),
                Expanded(child: closingDate),
              ],
            ),
          const SizedBox(height: 16),
          _label(context, CampaignCreationFormView.minEnrollmentsLabel),
          _field(
            key: CampaignCreationFormView.minEnrollmentsKey,
            controller: _minEnrollments,
            invalid: _invalidFields.contains('minEnrollments'),
            keyboardType: TextInputType.number,
            locked: _closingDateOnly,
          ),
          const SizedBox(height: 12),
          if (_warning != null)
            _Warning(
              key: CampaignCreationFormView.warningKey,
              message: _warning!,
            ),
          const SizedBox(height: 12),
          _label(context, CampaignCreationFormView.packagesLabel),
          _packages(context),
          const SizedBox(height: 24),
          Wrap(
            spacing: 24,
            runSpacing: 12,
            children: [
              FilledButton(
                key: CampaignCreationFormView.confirmKey,
                onPressed: _sending ? null : enterDataAndConfirm,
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
                        _editing
                            ? CampaignCreationFormView.saveLabel
                            : CampaignCreationFormView.confirmLabel,
                      ),
              ),
              OutlinedButton(
                key: CampaignCreationFormView.cancelKey,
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
                child: const Text(CampaignCreationFormView.cancelLabel),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _packages(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool invalid = _invalidFields.contains('packageIds');
    return FutureBuilder<List<PackageOption>>(
      future: _packagesFuture,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const SizedBox(height: 60, child: LoadingIndicator());
        }
        if (snapshot.hasError) {
          final Object? error = snapshot.error;
          final bool unauthorized =
              error is ApiException && error.code == ApiClient.unauthorizedCode;
          return ErrorMessage(
            message: error is ApiException
                ? error.message
                : ApiClient.systemErrorMessage,
            onRetry: unauthorized
                ? null
                : () => setState(() {
                    _packagesFuture = _loadPackages();
                  }),
          );
        }
        final List<PackageOption> packages = snapshot.data!;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            for (int i = 0; i < packages.length; i++)
              Row(
                children: [
                  Checkbox(
                    key: CampaignCreationFormView.packageKey(packages[i].id),
                    value: _packageIds.contains(packages[i].id),
                    activeColor: brightSideAmber,
                    checkColor: brightSideBlack,
                    side: BorderSide(
                      color: invalid ? brightSideError : brightSideAmber,
                      width: 2,
                    ),
                    onChanged: _sending || _closingDateOnly
                        ? null
                        : (checked) => setState(() {
                            if (checked ?? false) {
                              _packageIds.add(packages[i].id);
                            } else {
                              _packageIds.remove(packages[i].id);
                            }
                          }),
                  ),
                  Flexible(
                    child: Text.rich(
                      TextSpan(
                        text: 'Pacchetto ${i + 1}: ',
                        children: [
                          TextSpan(
                            text: packages[i].name,
                            style: const TextStyle(fontWeight: FontWeight.w700),
                          ),
                        ],
                      ),
                      style: TextStyle(color: colors.textPrimary, fontSize: 15),
                    ),
                  ),
                ],
              ),
          ],
        );
      },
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

  InputDecoration _decoration(bool invalid, {Widget? suffix}) {
    final OutlineInputBorder border = OutlineInputBorder(
      borderRadius: const BorderRadius.all(Radius.circular(27)),
      borderSide: BorderSide(
        color: invalid ? brightSideError : brightSideAmber,
        width: 2,
      ),
    );
    return InputDecoration(
      contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 17),
      enabledBorder: border,
      focusedBorder: border,
      border: border,
      suffixIcon: suffix,
    );
  }

  Widget _field({
    required Key key,
    required TextEditingController controller,
    required bool invalid,
    TextInputType? keyboardType,
    bool locked = false,
  }) {
    return TextField(
      key: key,
      controller: controller,
      enabled: !_sending && !locked,
      keyboardType: keyboardType,
      decoration: _decoration(invalid),
    );
  }

  Widget _dateField({
    required Key key,
    required TextEditingController controller,
    required bool invalid,
    required VoidCallback onTap,
    bool locked = false,
  }) {
    return TextField(
      key: key,
      controller: controller,
      readOnly: true,
      enabled: !_sending && !locked,
      onTap: onTap,
      decoration: _decoration(
        invalid,
        suffix: const Icon(
          Icons.calendar_today_outlined,
          color: brightSideAmber,
        ),
      ),
    );
  }
}

/// "ATTENZIONE!" and the message, in the error colour, with no box (web UI
/// spec, pages 4 to 6).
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
            CampaignCreationFormView.warningTitle,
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
