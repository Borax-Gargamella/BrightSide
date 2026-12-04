/// "Presenta offerta": the offer of the installer for a lot, and its change
/// or withdrawal until the deadline (RF_GI_2, UC_GI_2).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/municipality_gui.dart' show italianDate;
import 'installer_gui.dart';
import 'lot_details_view.dart';
import 'offer_summary_view.dart';

/// The pages of the offer of a lot, in place of the list of the lots.
///
/// It opens with [InstallerGUI.startOfferSubmission]. With no offer it shows
/// the form; "Avanti" shows [OfferSummaryView], whose "Conferma" submits the
/// offer. With a submitted offer (flow 2.a1) it shows it with "Modifica",
/// which opens the form filled in, and "Ritira", which asks for a
/// confirmation. "Annulla" always goes back to the lots without saving.
class OfferSubmissionFormView extends StatefulWidget {
  /// Creates the offer pages of [lot] on [gui].
  ///
  /// [onBack] returns to the lots with nothing changed; [onSaved] returns to
  /// them after a change, with whether the lot now has a submitted offer;
  /// [onSessionExpired] gets the message of a 401.
  const OfferSubmissionFormView({
    required this.gui,
    required this.lot,
    required this.onBack,
    required this.onSaved,
    required this.onSessionExpired,
    super.key,
  });

  /// Calls of the Installer Management subsystem.
  final InstallerGUI gui;

  /// The lot chosen in "Dettaglio lotti".
  final InstallerLot lot;

  /// Returns to the lots, with nothing saved.
  final VoidCallback onBack;

  /// Returns to the lots after a save: true when the lot has a submitted
  /// offer, false after a withdrawal.
  final ValueChanged<bool> onSaved;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Title for the lot [name].
  static String title(String name) => 'OFFERTA: ${name.toUpperCase()}';

  /// Line under the title.
  static String subtitle(OfferLot lot) =>
      '${lot.campaign} · Comune di ${lot.municipality} · '
      '${LotDetailsView.offersClosingLabel} ${italianDate(lot.offersClosingDate)}';

  /// Label of the price field.
  static const String priceLabel = 'Prezzo per kWp (€)';

  /// Label of the warranty field.
  static const String warrantyLabel = 'Anni di garanzia';

  /// Label of the installation field.
  static const String installationLabel = "Giorni per l'installazione";

  /// Message of the wrong fields found before the summary (flow 4.a1).
  static const String invalidMessage =
      'Dati non validi, controllare i campi evidenziati';

  /// Label of the button that shows the summary.
  static const String nextLabel = 'Avanti';

  /// Label of the button that opens the form of a submitted offer.
  static const String editLabel = 'Modifica';

  /// Label of the button that withdraws a submitted offer.
  static const String withdrawLabel = 'Ritira';

  /// Label of the link back to the lots.
  static const String backLabel = '← Torna ai lotti';

  /// Question of the withdrawal.
  static const String withdrawQuestion = "Ritirare l'offerta?";

  /// Text of the withdrawal question.
  static const String withdrawText =
      "Il Comune non vedrà più l'offerta. Potrai presentarla di nuovo fino "
      'alla scadenza.';

  /// Label of the status of a submitted offer.
  static const String statusLabel = 'Stato';

  /// Keys of the fields, by JSON key of [OfferInput.fields].
  static const Map<String, Key> fieldKeys = <String, Key>{
    'pricePerKwp': ValueKey<String>('offer-price'),
    'warrantyYears': ValueKey<String>('offer-warranty'),
    'installationDays': ValueKey<String>('offer-installation'),
  };

  /// Key of [nextLabel].
  static const Key nextKey = ValueKey<String>('offer-next');

  /// Key of [editLabel].
  static const Key editKey = ValueKey<String>('offer-edit');

  /// Key of [withdrawLabel].
  static const Key withdrawKey = ValueKey<String>('offer-withdraw');

  /// Key of the "Ritira" of the confirmation.
  static const Key withdrawConfirmKey = ValueKey<String>(
    'offer-withdraw-confirm',
  );

  /// Key of [backLabel].
  static const Key backKey = ValueKey<String>('back-to-lots');

  @override
  State<OfferSubmissionFormView> createState() =>
      OfferSubmissionFormViewState();
}

/// The page shown by [OfferSubmissionFormView].
enum _Page { offer, form, summary }

/// State of [OfferSubmissionFormView].
class OfferSubmissionFormViewState extends State<OfferSubmissionFormView> {
  late Future<OfferForm> _start;
  final Map<String, TextEditingController> _fields = {
    for (final String field in OfferInput.fields)
      field: TextEditingController(),
  };
  _Page _page = _Page.form;
  OfferInput? _input;
  Map<String, String> _errors = const {};
  bool _editing = false;
  bool _sending = false;

  @override
  void initState() {
    super.initState();
    _start = _open();
  }

  @override
  void dispose() {
    for (final TextEditingController field in _fields.values) {
      field.dispose();
    }
    super.dispose();
  }

  Future<OfferForm> _open() async {
    try {
      final OfferForm form = await widget.gui.startOfferSubmission(
        widget.lot.id,
      );
      if (form.alreadySubmitted) {
        _page = _Page.offer;
      }
      return form;
    } on ApiException catch (error) {
      _expired(error);
      rethrow;
    }
  }

  void _expired(ApiException error) {
    if (error.code == ApiClient.unauthorizedCode) {
      widget.onSessionExpired(error.message);
    }
  }

  /// Checks the form and shows the summary (UC_GI_2, steps 4-5).
  void showSummary() {
    final OfferInput input = OfferInput.fromText(
      pricePerKwp: _fields['pricePerKwp']!.text,
      warrantyYears: _fields['warrantyYears']!.text,
      installationDays: _fields['installationDays']!.text,
    );
    final List<String> invalid = input.invalidFields;
    setState(() {
      _errors = {
        for (final String field in invalid)
          field: OfferSubmissionFormView.invalidMessage,
      };
      if (invalid.isEmpty) {
        _input = input;
        _page = _Page.summary;
      }
    });
  }

  /// Opens the form filled in with the submitted [offer] (RF_GI_2).
  void editOffer(InstallerOffer offer) {
    _fields['pricePerKwp']!.text = _number(offer.pricePerKwp);
    _fields['warrantyYears']!.text = '${offer.warrantyYears}';
    _fields['installationDays']!.text = '${offer.installationDays}';
    setState(() {
      _editing = true;
      _errors = const {};
      _page = _Page.form;
    });
  }

  /// Sends the offer of the summary: submitted, or changed (UC_GI_2, step 7).
  Future<void> confirm() async {
    final OfferInput input = _input!;
    setState(() => _sending = true);
    try {
      final OfferOutcome outcome = _editing
          ? await widget.gui.updateOffer(widget.lot.id, input)
          : await widget.gui.submitOffer(widget.lot.id, input);
      if (!mounted) {
        return;
      }
      showOutcome(context, outcome.message);
      widget.onSaved(true);
    } on ApiException catch (error) {
      _expired(error);
      if (!mounted) {
        return;
      }
      setState(() {
        _sending = false;
        if (error.fields.isNotEmpty) {
          _errors = fieldErrors(error);
          _page = _Page.form;
        }
      });
      showOutcome(context, error.message, isError: true);
    }
  }

  /// Asks for a confirmation and withdraws the offer (RF_GI_2).
  Future<void> withdraw() async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text(OfferSubmissionFormView.withdrawQuestion),
        content: const Text(OfferSubmissionFormView.withdrawText),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text(OfferSummaryView.cancelLabel),
          ),
          TextButton(
            key: OfferSubmissionFormView.withdrawConfirmKey,
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text(OfferSubmissionFormView.withdrawLabel),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) {
      return;
    }
    setState(() => _sending = true);
    try {
      final OfferOutcome outcome = await widget.gui.withdrawOffer(
        widget.lot.id,
      );
      if (!mounted) {
        return;
      }
      showOutcome(context, outcome.message);
      widget.onSaved(false);
    } on ApiException catch (error) {
      _expired(error);
      if (!mounted) {
        return;
      }
      setState(() => _sending = false);
      showOutcome(context, error.message, isError: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle text = TextStyle(color: colors.textPrimary, fontSize: 15);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton(
            key: OfferSubmissionFormView.backKey,
            onPressed: _sending ? null : widget.onBack,
            style: TextButton.styleFrom(
              foregroundColor: colors.textPrimary,
              padding: EdgeInsets.zero,
              textStyle: const TextStyle(
                fontSize: 15,
                fontWeight: FontWeight.w600,
              ),
            ),
            child: const Text(OfferSubmissionFormView.backLabel),
          ),
        ),
        Text(
          OfferSubmissionFormView.title(widget.lot.name),
          style: const TextStyle(
            color: brightSideAmber,
            fontSize: 30,
            fontWeight: FontWeight.w700,
          ),
        ),
        FutureBuilder<OfferForm>(
          future: _start,
          builder: (context, snapshot) {
            if (snapshot.connectionState != ConnectionState.done) {
              return const SizedBox(height: 200, child: LoadingIndicator());
            }
            if (snapshot.hasError) {
              final Object? error = snapshot.error;
              return Padding(
                padding: const EdgeInsets.only(top: 16),
                child: ErrorMessage(
                  message: error is ApiException
                      ? error.message
                      : ApiClient.systemErrorMessage,
                ),
              );
            }
            final OfferForm form = snapshot.data!;
            return Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(OfferSubmissionFormView.subtitle(form.lot), style: text),
                const SizedBox(height: 20),
                switch (_page) {
                  _Page.offer => _submitted(form),
                  _Page.form => _form(form.lot),
                  _Page.summary => OfferSummaryView(
                    lot: form.lot,
                    input: _input!,
                    sending: _sending,
                    onConfirm: confirm,
                    onCancel: widget.onBack,
                  ),
                },
              ],
            );
          },
        ),
      ],
    );
  }

  /// The submitted offer, with "Modifica" and "Ritira" (flow 2.a1).
  Widget _submitted(OfferForm form) {
    final InstallerOffer offer = form.offer!;
    final BrightSideColors colors = BrightSideColors.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          form.message ?? '',
          style: TextStyle(
            color: colors.textPrimary,
            fontSize: 15,
            fontWeight: FontWeight.w600,
          ),
        ),
        const SizedBox(height: 8),
        OfferField(
          OfferSummaryView.priceLabel,
          OfferSummaryView.price(offer.pricePerKwp),
        ),
        OfferField(
          OfferSummaryView.warrantyLabel,
          OfferSummaryView.years(offer.warrantyYears),
        ),
        OfferField(
          OfferSummaryView.installationLabel,
          OfferSummaryView.days(offer.installationDays),
        ),
        OfferField(
          OfferSubmissionFormView.statusLabel,
          OfferStatuses.labelOf(offer.status),
        ),
        const SizedBox(height: 20),
        Wrap(
          spacing: 16,
          runSpacing: 12,
          children: [
            OfferButton(
              key: OfferSubmissionFormView.editKey,
              label: OfferSubmissionFormView.editLabel,
              onPressed: _sending ? null : () => editOffer(offer),
            ),
            OfferButton(
              key: OfferSubmissionFormView.withdrawKey,
              label: OfferSubmissionFormView.withdrawLabel,
              onPressed: _sending ? null : withdraw,
              outlined: true,
              busy: _sending,
            ),
          ],
        ),
      ],
    );
  }

  /// The fields of the offer and "Avanti", "Annulla" (UC_GI_2, step 3).
  Widget _form(OfferLot lot) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle label = TextStyle(
      color: colors.textSecondary,
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    Widget field(String key, String name) => Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 420),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(name, style: label),
            const SizedBox(height: 6),
            TextField(
              key: OfferSubmissionFormView.fieldKeys[key],
              controller: _fields[key],
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: InputDecoration(
                errorText: _errors[key],
                border: const OutlineInputBorder(
                  borderRadius: BorderRadius.all(Radius.circular(12)),
                ),
              ),
            ),
          ],
        ),
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        OfferField(LotDetailsView.membersLabel, '${lot.memberCount}'),
        OfferField(
          LotDetailsView.powerLabel,
          LotDetailsView.power(lot.totalPowerKwp),
        ),
        OfferField(LotDetailsView.packagesLabel, lot.packages.join(', ')),
        const SizedBox(height: 20),
        field('pricePerKwp', OfferSubmissionFormView.priceLabel),
        field('warrantyYears', OfferSubmissionFormView.warrantyLabel),
        field('installationDays', OfferSubmissionFormView.installationLabel),
        Wrap(
          spacing: 16,
          runSpacing: 12,
          children: [
            OfferButton(
              key: OfferSubmissionFormView.nextKey,
              label: OfferSubmissionFormView.nextLabel,
              onPressed: showSummary,
            ),
            OfferButton(
              key: OfferSummaryView.cancelKey,
              label: OfferSummaryView.cancelLabel,
              onPressed: widget.onBack,
              outlined: true,
            ),
          ],
        ),
      ],
    );
  }

  static String _number(double value) => value == value.roundToDouble()
      ? value.toStringAsFixed(0)
      : value.toString().replaceAll('.', ',');
}
