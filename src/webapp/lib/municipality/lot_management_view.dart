/// "Gestione Lotti": the municipality forms, changes and deletes the lots of
/// a campaign from its enrollments (RF_GCO_6).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'campaign_creation_form_view.dart' show Today;
import 'municipality_gui.dart';

DateTime _today() {
  final DateTime now = DateTime.now();
  return DateTime(now.year, now.month, now.day);
}

/// The lots of [campaign], the enrollments in no lot and the map of both.
///
/// The municipality chooses enrollments with the checkboxes or by tapping
/// their markers, names the lot and picks the offers deadline, then taps
/// "Crea lotto". A lot can be changed ("Modifica") or deleted ("Elimina")
/// while it is open and has no offer; otherwise the card says why. The
/// colours of the map always come with a text: the lot number inside the
/// marker, the label of the marker and the legend (accessibility: colour is
/// never the only cue, as in #45).
class LotManagementView extends StatefulWidget {
  /// Creates the lot management of [campaign] on [gui].
  ///
  /// [campaign] is null when the page is opened without a campaign: it then
  /// asks to choose one and sends no request. [onBack] returns to the
  /// campaigns; [onSessionExpired] gets the message of a 401 and opens the
  /// login page; [today] gives the first day the deadline can be.
  const LotManagementView({
    required this.gui,
    required this.campaign,
    required this.onBack,
    required this.onSessionExpired,
    this.today = _today,
    super.key,
  });

  /// Calls of the Municipality Management subsystem.
  final MunicipalityGUI gui;

  /// The campaign chosen on the dashboard, or null.
  final CampaignSummary? campaign;

  /// Opens `MunicipalityDashboardView` again.
  final VoidCallback onBack;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Date of today; the deadline must be after it.
  final Today today;

  /// Title of the page.
  static const String title = 'GESTIONE LOTTI';

  /// Line under the title.
  static String subtitle(String name, String status, DateTime closingDate) =>
      '$name · $status · Chiusura adesioni ${italianDate(closingDate)}';

  /// Label of the link back to the campaigns.
  static const String backLabel = '← Torna alle campagne';

  /// Text shown when no campaign was chosen.
  static const String noCampaignMessage =
      'Seleziona una campagna da Gestione Campagne';

  /// Title of the form of a new lot.
  static const String newLotTitle = 'NUOVO LOTTO';

  /// Title of the form that changes the lot [name].
  static String editLotTitle(String name) => 'MODIFICA LOTTO «$name»';

  /// Label of the name of the lot.
  static const String nameLabel = 'Nome del lotto';

  /// Label of the offers deadline.
  static const String deadlineLabel = 'Scadenza offerte';

  /// Label of the button that creates the lot.
  static const String createLabel = 'Crea lotto';

  /// Label of the button that saves the changed lot.
  static const String saveLabel = 'Salva modifiche';

  /// Label of the button that empties the form or leaves the change.
  static const String cancelLabel = 'Annulla';

  /// Title of the error block of the form.
  static const String warningTitle = 'ATTENZIONE!';

  /// How to move an enrollment from a lot to another: the backend refuses
  /// an enrollment that is still in another lot.
  static const String moveHint =
      "Per spostare un'adesione in un altro lotto, rimuovila da questo lotto "
      "e salva, poi aggiungila all'altro lotto.";

  /// Shown instead of the form of a new lot in a cancelled campaign.
  static const String cancelledMessage =
      'Campagna annullata: non è possibile creare lotti';

  /// Title of the list of the enrollments in no lot, with their [count].
  static String freeTitle(int count) => 'ADESIONI LIBERE ($count)';

  /// Title of the list while a lot is changed: its members and the free
  /// enrollments.
  static String editListTitle(int count) =>
      'ADESIONI DEL LOTTO E LIBERE ($count)';

  /// Shown when no enrollment is in the list.
  static const String noFreeMessage = 'Nessuna adesione libera';

  /// Title of the list of the lots, with their [count].
  static String lotsTitle(int count) => 'LOTTI ($count)';

  /// Address shown for an enrollment without an energy sheet.
  static const String noAddress = 'Indirizzo non disponibile';

  /// Shown next to an enrollment whose property has no position.
  static const String noLocation = 'Senza posizione';

  /// Label of the package filter.
  static const String packageFilterLabel = 'Pacchetto';

  /// Value of the package filter that shows every package.
  static const String allPackages = 'Tutti';

  /// Label of the lot filter.
  static const String lotFilterLabel = 'Lotto';

  /// Value of the lot filter that shows every enrollment and lot.
  static const String allLots = 'Tutte';

  /// Value of the lot filter that shows the enrollments in no lot.
  static const String freeOnly = 'Libere';

  /// Label of the button that changes a lot.
  static const String editLabel = 'Modifica';

  /// Label of the button that deletes a lot.
  static const String deleteLabel = 'Elimina';

  /// Why a closed lot cannot be changed (`docs/conventions.md` 4.2).
  static const String closedReason =
      'Lotto non modificabile: le offerte sono chiuse';

  /// Why a lot with offers cannot be changed (`docs/conventions.md` 4.2).
  static const String offersReason =
      'Lotto non modificabile: ha già ricevuto offerte';

  /// Shown when the lot is deleted: `DELETE` answers 204 with no message.
  static const String deletedMessage = 'Lotto eliminato con successo';

  /// Question of the confirmation dialog of the deletion.
  static String deleteQuestion(String name) => 'Eliminare il lotto «$name»?';

  /// What the deletion does to the [count] members of the lot.
  static String deleteConsequence(int count) =>
      'Le $count adesioni del lotto torneranno libere.';

  /// Shown when the user taps an enrollment of another lot.
  static String inOtherLotMessage(String lot) =>
      'Adesione nel lotto «$lot»: rimuovila prima da quel lotto';

  /// Label of the number of members.
  static const String membersLabel = 'Aderenti';

  /// Label of the total power.
  static const String powerLabel = 'Potenza totale';

  /// Label of the packages.
  static const String packagesLabel = 'Pacchetti';

  /// Label of the offers.
  static const String offersLabel = 'Offerte ricevute';

  /// Legend of a free enrollment on the map.
  static const String freeLegend = 'Libera';

  /// Legend of a selected enrollment on the map.
  static const String selectedLegend = 'Selezionata';

  /// Legend of the centre of a lot on the map.
  static const String centreLegend = 'Centro del lotto';

  /// Text inside the marker of a selected enrollment.
  static const String selectedMark = '✓';

  /// Shown under the map for the [count] enrollments without a position.
  static String withoutLocationMessage(int count) =>
      '$count adesioni senza posizione sulla mappa';

  /// Colours of the lots, by their index, based on the Okabe–Ito palette,
  /// which colour-blind users tell apart (the purple is not part of it);
  /// after the sixth lot they repeat, and the number in the marker still
  /// tells the lots apart.
  static const List<Color> lotColours = <Color>[
    Color(0xFF0072B2),
    Color(0xFF009E73),
    Color(0xFFD55E00),
    Color(0xFFCC79A7),
    Color(0xFF56B4E9),
    Color(0xFF7B3294),
  ];

  /// Colour of the lot at [index] (from 0).
  static Color lotColour(int index) => lotColours[index % lotColours.length];

  /// Label of the `LotStatus` [status]: "Offerte aperte" or "Offerte chiuse"
  /// (`docs/conventions.md` 2.2).
  static String statusLabel(String status) => switch (status) {
    'OPEN' => 'Offerte aperte',
    'CLOSED' => 'Offerte chiuse',
    _ => status,
  };

  /// [kwp] in Italian, without decimals when it has none: "13,5 kWp".
  static String power(double kwp) {
    final double rounded = (kwp * 100).round() / 100;
    final String number = rounded == rounded.roundToDouble()
        ? rounded.toStringAsFixed(0)
        : rounded.toString().replaceAll('.', ',');
    return '$number kWp';
  }

  /// Summary of the [selected] enrollments: "Selezionate: 3 · Potenza
  /// totale: 13,5 kWp · Pacchetti: Solo impianto (2), Impianto + batteria
  /// (1)", with "(N nascoste dai filtri)" when [hidden] are not shown.
  static String summary(List<LotEnrollment> selected, {int hidden = 0}) {
    final double kwp = selected.fold<double>(
      0,
      (double sum, LotEnrollment e) => sum + (e.systemSize ?? 0),
    );
    final List<LotEnrollment> byPackage = <LotEnrollment>[...selected]
      ..sort((a, b) => a.packageId.compareTo(b.packageId));
    final Map<String, int> packages = <String, int>{};
    for (final LotEnrollment enrollment in byPackage) {
      packages[enrollment.package] = (packages[enrollment.package] ?? 0) + 1;
    }
    final String packageText = packages.isEmpty
        ? 'nessuno'
        : packages.entries
              .map((MapEntry<String, int> p) => '${p.key} (${p.value})')
              .join(', ');
    return 'Selezionate: ${selected.length} · '
        'Potenza totale: ${power(kwp)} · Pacchetti: $packageText'
        '${hidden > 0 ? ' ($hidden nascoste dai filtri)' : ''}';
  }

  /// Key of the link back to the campaigns.
  static const Key backKey = ValueKey<String>('lots-back');

  /// Key of the form card.
  static const Key formKey = ValueKey<String>('lot-form');

  /// Key of the name field.
  static const Key nameKey = ValueKey<String>('lot-name');

  /// Key of the deadline field.
  static const Key deadlineKey = ValueKey<String>('lot-deadline');

  /// Key of the summary of the selection.
  static const Key summaryKey = ValueKey<String>('lot-summary');

  /// Key of "Crea lotto" or "Salva modifiche".
  static const Key submitKey = ValueKey<String>('lot-submit');

  /// Key of "Annulla".
  static const Key cancelKey = ValueKey<String>('lot-cancel');

  /// Key of the "ATTENZIONE!" block.
  static const Key warningKey = ValueKey<String>('lot-warning');

  /// Key of the error of the chosen enrollments, under the list title.
  static const Key enrollmentsErrorKey = ValueKey<String>('lot-enrollments');

  /// Key of the package filter.
  static const Key packageFilterKey = ValueKey<String>('lot-package-filter');

  /// Key of the lot filter.
  static const Key lotFilterKey = ValueKey<String>('lot-lot-filter');

  /// Key of the area of the map.
  static const Key mapAreaKey = ValueKey<String>('lot-management-map');

  /// Key of the legend under the map.
  static const Key mapLegendKey = ValueKey<String>('lot-management-legend');

  /// Key of the checkbox of the enrollment [id].
  static Key enrollmentKey(int id) => ValueKey<String>('lot-enrollment-$id');

  /// Key of the card of the lot [id].
  static Key lotCardKey(int id) => ValueKey<String>('lot-card-$id');

  /// Key of "Modifica" of the lot [id].
  static Key editKey(int id) => ValueKey<String>('lot-edit-$id');

  /// Key of "Elimina" of the lot [id].
  static Key deleteKey(int id) => ValueKey<String>('lot-delete-$id');

  /// Narrowest page with the map next to the lists; below it the map goes
  /// under them.
  static const double sideBySideWidth = 900;

  /// Narrowest page with the large title and margins.
  static const double compactWidth = 640;

  @override
  State<LotManagementView> createState() => LotManagementViewState();
}

/// A marker of the map: an enrollment, or the centre of a lot.
typedef _Target = ({LotEnrollment? enrollment, ManagedLot? lot});

/// State of [LotManagementView].
class LotManagementViewState extends State<LotManagementView> {
  final TextEditingController _name = TextEditingController();
  final TextEditingController _deadlineText = TextEditingController();
  final GlobalKey _formCard = GlobalKey();
  Future<CampaignLotsData>? _data;
  CampaignLotsData? _loaded;
  final Set<int> _selected = <int>{};
  int? _editingLotId;
  DateTime? _deadline;
  String? _packageFilter;
  int? _lotFilter;
  bool _sending = false;
  int? _deletingLotId;
  Map<String, String> _fieldErrors = <String, String>{};
  String? _formError;
  bool _sessionExpired = false;

  @override
  void initState() {
    super.initState();
    final CampaignSummary? campaign = widget.campaign;
    if (campaign != null) {
      _data = _load(campaign.id)..ignore();
    }
  }

  @override
  void dispose() {
    _name.dispose();
    _deadlineText.dispose();
    super.dispose();
  }

  /// Returns to the campaigns.
  void backToCampaigns() => widget.onBack();

  /// Reads the lots again, keeping the form.
  void reload() {
    final CampaignSummary? campaign = widget.campaign;
    if (campaign == null) {
      return;
    }
    setState(() {
      _data = _load(campaign.id)..ignore();
    });
  }

  Future<CampaignLotsData> _load(int id) async {
    try {
      final CampaignLotsData data = await widget.gui.listCampaignLots(id);
      if (mounted) {
        setState(() => _apply(data));
      }
      return data;
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        _expire(error.message);
      }
      rethrow;
    }
  }

  /// Keeps the selection and the filters that still make sense with [data].
  void _apply(CampaignLotsData data) {
    _loaded = data;
    final ManagedLot? editing = data.lots
        .where((ManagedLot lot) => lot.id == _editingLotId)
        .firstOrNull;
    if (_editingLotId != null && (editing == null || !editing.isEditable)) {
      // The error that explains why stays on the page.
      final String? error = _formError;
      _resetForm();
      _formError = error;
    }
    final Set<int> selectable = _selectableIds(data);
    _selected.retainWhere(selectable.contains);
    if (_lotFilter != null &&
        _lotFilter != 0 &&
        !data.lots.any((ManagedLot lot) => lot.id == _lotFilter)) {
      _lotFilter = null;
    }
    if (_packageFilter != null &&
        !data.enrollments.any((e) => e.package == _packageFilter) &&
        !data.lots.any(
          (lot) => lot.packages.any((p) => p.name == _packageFilter),
        )) {
      _packageFilter = null;
    }
  }

  void _expire(String message) {
    if (_sessionExpired) {
      return;
    }
    _sessionExpired = true;
    widget.onSessionExpired(message);
  }

  /// Free enrollments, and the members of the lot being changed.
  Set<int> _selectableIds(CampaignLotsData data) => <int>{
    for (final LotEnrollment e in data.enrollments)
      if (e.isFree || (e.lotId != null && e.lotId == _editingLotId)) e.id,
  };

  /// Whether the form is on the page: always while a lot is changed, and
  /// for a new lot unless the campaign is cancelled.
  bool _formShown(CampaignLotsData data) =>
      _editingLotId != null || !data.campaign.isCancelled;

  /// Checks or unchecks [enrollment]; an enrollment of another lot is
  /// explained instead.
  void toggleEnrollment(LotEnrollment enrollment) {
    final CampaignLotsData? data = _loaded;
    if (data == null || _sending || !_formShown(data)) {
      return;
    }
    if (!_selectableIds(data).contains(enrollment.id)) {
      final ManagedLot? lot = data.lots
          .where((ManagedLot lot) => lot.id == enrollment.lotId)
          .firstOrNull;
      showOutcome(
        context,
        LotManagementView.inOtherLotMessage(lot?.name ?? ''),
        isError: true,
      );
      return;
    }
    setState(() {
      if (!_selected.remove(enrollment.id)) {
        _selected.add(enrollment.id);
      }
    });
  }

  /// Opens the date picker of the offers deadline, from tomorrow.
  Future<void> pickDeadline() async {
    final DateTime today = widget.today();
    final DateTime first = DateTime(today.year, today.month, today.day + 1);
    final DateTime? current = _deadline;
    final DateTime? picked = await showDatePicker(
      context: context,
      initialDate: current == null || current.isBefore(first) ? first : current,
      firstDate: first,
      lastDate: DateTime(today.year + 10, today.month, today.day),
      initialEntryMode: DatePickerEntryMode.calendarOnly,
      locale: const Locale('it', 'IT'),
    );
    if (picked == null || !mounted) {
      return;
    }
    setState(() {
      _deadline = picked;
      _deadlineText.text = italianDate(picked);
    });
  }

  LotData _formData() => LotData(
    name: _name.text,
    enrollmentIds: _selected.toList()..sort(),
    offersClosingDate: _deadline,
  );

  /// Sends the new lot; the backend checks every field.
  Future<void> createLot() async {
    final CampaignSummary? campaign = widget.campaign;
    if (campaign == null) {
      return;
    }
    await _save(() => widget.gui.createLot(campaign.id, _formData()));
  }

  /// Sends the changed members and deadline of the lot being changed.
  Future<void> saveLot() async {
    final int? lotId = _editingLotId;
    if (lotId == null) {
      return;
    }
    await _save(() => widget.gui.updateLot(lotId, _formData()));
  }

  Future<void> _save(Future<LotSaved> Function() request) async {
    if (_sending) {
      return;
    }
    setState(() {
      _sending = true;
      _fieldErrors = <String, String>{};
      _formError = null;
    });
    try {
      final LotSaved saved = await request();
      if (!mounted) {
        return;
      }
      showOutcome(context, saved.message);
      setState(_resetForm);
      reload();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      _showError(error);
    } finally {
      if (mounted) {
        setState(() => _sending = false);
      }
    }
  }

  /// Shows [error] of a save: under the fields, or in "ATTENZIONE!"; a
  /// conflict also reads the lots again, which changed meanwhile.
  void _showError(ApiException error) {
    if (error.code == ApiClient.unauthorizedCode) {
      _expire(error.message);
      return;
    }
    final bool conflict = error.code == 'CONFLICT';
    setState(() {
      if (error.fields.isNotEmpty) {
        _fieldErrors = fieldErrors(error);
      } else {
        _formError = error.message;
      }
    });
    if (conflict) {
      if (error.fields.isEmpty) {
        showOutcome(context, error.message, isError: true);
      }
      reload();
    }
  }

  /// Opens [lot] in the form, with its members checked.
  void startEdit(ManagedLot lot) {
    if (_sending || !lot.isEditable) {
      return;
    }
    setState(() {
      _resetForm();
      _editingLotId = lot.id;
      _name.text = lot.name;
      _deadline = lot.offersClosingDate;
      _deadlineText.text = italianDate(lot.offersClosingDate);
      _selected.addAll(lot.enrollmentIds);
      final CampaignLotsData? data = _loaded;
      if (data != null) {
        _selected.retainWhere(_selectableIds(data).contains);
      }
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final BuildContext? form = _formCard.currentContext;
      if (form != null && form.mounted) {
        Scrollable.ensureVisible(
          form,
          duration: const Duration(milliseconds: 300),
        );
      }
    });
  }

  /// Leaves the change of a lot, or empties the form of a new one.
  void cancelEdit() {
    if (_sending) {
      return;
    }
    setState(_resetForm);
  }

  void _resetForm() {
    _editingLotId = null;
    _name.clear();
    _deadline = null;
    _deadlineText.clear();
    _selected.clear();
    _fieldErrors = <String, String>{};
    _formError = null;
  }

  /// Asks for a confirmation, then deletes [lot].
  Future<void> confirmDelete(ManagedLot lot) async {
    if (_sending || !lot.isEditable) {
      return;
    }
    final bool confirmed =
        await showDialog<bool>(
          context: context,
          builder: (context) => AlertDialog(
            title: Text(LotManagementView.deleteQuestion(lot.name)),
            content: Text(
              LotManagementView.deleteConsequence(lot.enrollmentIds.length),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(context).pop(false),
                child: const Text(LotManagementView.cancelLabel),
              ),
              FilledButton(
                onPressed: () => Navigator.of(context).pop(true),
                style: FilledButton.styleFrom(
                  backgroundColor: brightSideError,
                  foregroundColor: Colors.white,
                ),
                child: const Text(LotManagementView.deleteLabel),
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
      _deletingLotId = lot.id;
    });
    try {
      await widget.gui.deleteLot(lot.id);
      if (!mounted) {
        return;
      }
      showOutcome(context, LotManagementView.deletedMessage);
      if (_editingLotId == lot.id) {
        setState(_resetForm);
      }
      reload();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      if (error.code == ApiClient.unauthorizedCode) {
        _expire(error.message);
      } else {
        showOutcome(context, error.message, isError: true);
        if (error.code == 'CONFLICT') {
          reload();
        }
      }
    } finally {
      if (mounted) {
        setState(() {
          _sending = false;
          _deletingLotId = null;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final double width = constraints.maxWidth;
        final bool narrow = width < LotManagementView.compactWidth;
        return SingleChildScrollView(
          padding: narrow
              ? const EdgeInsets.fromLTRB(16, 12, 16, 16)
              : const EdgeInsets.fromLTRB(60, 16, 24, 24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton(
                  key: LotManagementView.backKey,
                  onPressed: backToCampaigns,
                  style: TextButton.styleFrom(
                    foregroundColor: BrightSideColors.of(context).textPrimary,
                    padding: EdgeInsets.zero,
                    textStyle: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  child: const Text(LotManagementView.backLabel),
                ),
              ),
              ..._content(
                context,
                narrow,
                width >= LotManagementView.sideBySideWidth,
              ),
            ],
          ),
        );
      },
    );
  }

  List<Widget> _content(BuildContext context, bool narrow, bool sideBySide) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle text = TextStyle(color: colors.textPrimary, fontSize: 15);
    final CampaignSummary? campaign = widget.campaign;
    if (campaign == null) {
      return [Text(LotManagementView.noCampaignMessage, style: text)];
    }
    final LotCampaign? loaded = _loaded?.campaign;
    return [
      Text(
        LotManagementView.title,
        style: TextStyle(
          color: brightSideAmber,
          fontSize: narrow ? 24 : 38,
          fontWeight: FontWeight.w700,
        ),
      ),
      Text(
        LotManagementView.subtitle(
          loaded?.name ?? campaign.name,
          loaded?.statusLabel ?? campaign.statusLabel,
          loaded?.closingDate ?? campaign.closingDate,
        ),
        style: text,
      ),
      const SizedBox(height: 24),
      FutureBuilder<CampaignLotsData>(
        future: _data,
        builder: (context, snapshot) {
          final CampaignLotsData? data = _loaded;
          if (snapshot.connectionState != ConnectionState.done) {
            if (data == null) {
              return const SizedBox(height: 200, child: LoadingIndicator());
            }
            // A reload: the page stays, with a bar that says it is running.
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const LinearProgressIndicator(color: brightSideAmber),
                _page(context, data, sideBySide),
              ],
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
              onRetry: unauthorized ? null : reload,
            );
          }
          return _page(context, data ?? snapshot.data!, sideBySide);
        },
      ),
    ];
  }

  bool _packageShown(String package) =>
      _packageFilter == null || _packageFilter == package;

  /// Whether [enrollment] passes the filters.
  bool _enrollmentShown(LotEnrollment enrollment) =>
      _packageShown(enrollment.package) &&
      switch (_lotFilter) {
        null => true,
        0 => enrollment.isFree,
        final int lotId => enrollment.lotId == lotId,
      };

  /// Whether [lot] passes the filters.
  bool _lotShown(ManagedLot lot) =>
      (_packageFilter == null ||
          lot.packages.any((PackageOption p) => p.name == _packageFilter)) &&
      (_lotFilter == null || _lotFilter == lot.id);

  Widget _page(BuildContext context, CampaignLotsData data, bool sideBySide) {
    final Map<int, int> numbers = <int, int>{
      for (int i = 0; i < data.lots.length; i++) data.lots[i].id: i + 1,
    };
    final Set<int> selectable = _selectableIds(data);
    final List<LotEnrollment> listed = data.enrollments
        .where((e) => selectable.contains(e.id) && _enrollmentShown(e))
        .toList();
    final List<ManagedLot> lots = data.lots.where(_lotShown).toList();
    final Widget lists = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_formShown(data))
          _form(context, data)
        else
          _Card(
            child: Text(
              LotManagementView.cancelledMessage,
              style: TextStyle(
                color: BrightSideColors.of(context).textPrimary,
                fontSize: 15,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        _sectionTitle(
          context,
          _editingLotId == null
              ? LotManagementView.freeTitle(listed.length)
              : LotManagementView.editListTitle(listed.length),
        ),
        if (_fieldErrors['enrollmentIds'] case final String message)
          Padding(
            key: LotManagementView.enrollmentsErrorKey,
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(
              message,
              style: const TextStyle(color: brightSideError, fontSize: 14),
            ),
          ),
        _enrollmentList(context, data, listed, numbers),
        const SizedBox(height: 16),
        _sectionTitle(context, LotManagementView.lotsTitle(lots.length)),
        for (final ManagedLot lot in lots)
          _LotCard(
            lot: lot,
            number: numbers[lot.id]!,
            enabled: !_sending,
            deleting: _deletingLotId == lot.id,
            onEdit: () => startEdit(lot),
            onDelete: () => confirmDelete(lot),
          ),
      ],
    );
    final Widget map = _map(context, data, numbers, sideBySide);
    final Widget filters = _filters(context, data, numbers);
    if (!sideBySide) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [filters, lists, const SizedBox(height: 12), map],
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        filters,
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(flex: 3, child: lists),
            const SizedBox(width: 24),
            Expanded(flex: 2, child: map),
          ],
        ),
      ],
    );
  }

  Widget _filters(
    BuildContext context,
    CampaignLotsData data,
    Map<int, int> numbers,
  ) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle label = TextStyle(
      color: colors.textSecondary,
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    final TextStyle value = TextStyle(color: colors.textPrimary, fontSize: 15);
    final List<String> packages = <String>{
      for (final LotEnrollment e in data.enrollments) e.package,
      for (final ManagedLot lot in data.lots)
        for (final PackageOption p in lot.packages) p.name,
    }.toList();
    Widget filter<T>(
      String name,
      Key key,
      T? current,
      List<DropdownMenuItem<T?>> items,
      ValueChanged<T?> onChanged,
    ) => ConstrainedBox(
      // On a narrow page a long lot name is cut instead of overflowing.
      constraints: const BoxConstraints(maxWidth: 320),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text('$name:', style: label),
          const SizedBox(width: 8),
          Flexible(
            child: DropdownButton<T?>(
              key: key,
              value: current,
              isExpanded: true,
              style: value,
              iconEnabledColor: brightSideAmber,
              underline: Container(height: 2, color: brightSideAmber),
              items: items,
              onChanged: onChanged,
            ),
          ),
        ],
      ),
    );
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Wrap(
        spacing: 24,
        runSpacing: 8,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          filter<String>(
            LotManagementView.packageFilterLabel,
            LotManagementView.packageFilterKey,
            _packageFilter,
            <DropdownMenuItem<String?>>[
              const DropdownMenuItem<String?>(
                child: Text(LotManagementView.allPackages),
              ),
              for (final String package in packages)
                DropdownMenuItem<String?>(value: package, child: Text(package)),
            ],
            (String? package) => setState(() => _packageFilter = package),
          ),
          filter<int>(
            LotManagementView.lotFilterLabel,
            LotManagementView.lotFilterKey,
            _lotFilter,
            <DropdownMenuItem<int?>>[
              const DropdownMenuItem<int?>(
                child: Text(LotManagementView.allLots),
              ),
              const DropdownMenuItem<int?>(
                value: 0,
                child: Text(LotManagementView.freeOnly),
              ),
              for (final ManagedLot lot in data.lots)
                DropdownMenuItem<int?>(
                  value: lot.id,
                  child: Text('#${numbers[lot.id]} ${lot.name}'),
                ),
            ],
            (int? lot) => setState(() => _lotFilter = lot),
          ),
        ],
      ),
    );
  }

  Widget _sectionTitle(BuildContext context, String title) => Padding(
    padding: const EdgeInsets.only(top: 8, bottom: 8),
    child: Text(
      title,
      style: TextStyle(
        color: BrightSideColors.of(context).textPrimary,
        fontSize: 18,
        fontWeight: FontWeight.w700,
      ),
    ),
  );

  Widget _form(BuildContext context, CampaignLotsData data) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final ManagedLot? editing = data.lots
        .where((ManagedLot lot) => lot.id == _editingLotId)
        .firstOrNull;
    final List<LotEnrollment> selected = data.enrollments
        .where((e) => _selected.contains(e.id))
        .toList();
    final int hidden = selected.where((e) => !_enrollmentShown(e)).length;
    InputDecoration decoration(String label, String? error, {Widget? suffix}) {
      const OutlineInputBorder border = OutlineInputBorder(
        borderRadius: BorderRadius.all(Radius.circular(27)),
        borderSide: BorderSide(color: brightSideAmber, width: 2),
      );
      const OutlineInputBorder errorBorder = OutlineInputBorder(
        borderRadius: BorderRadius.all(Radius.circular(27)),
        borderSide: BorderSide(color: brightSideError, width: 2),
      );
      return InputDecoration(
        labelText: label,
        errorText: error,
        errorMaxLines: 3,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 20,
          vertical: 17,
        ),
        enabledBorder: border,
        focusedBorder: border,
        disabledBorder: border,
        border: border,
        errorBorder: errorBorder,
        focusedErrorBorder: errorBorder,
        suffixIcon: suffix,
      );
    }

    return _Card(
      key: _formCard,
      child: Column(
        key: LotManagementView.formKey,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            editing == null
                ? LotManagementView.newLotTitle
                : LotManagementView.editLotTitle(editing.name),
            style: const TextStyle(
              color: brightSideAmber,
              fontSize: 20,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 16),
          TextField(
            key: LotManagementView.nameKey,
            controller: _name,
            readOnly: editing != null,
            enabled: !_sending,
            style: TextStyle(color: colors.textPrimary),
            decoration: decoration(
              LotManagementView.nameLabel,
              _fieldErrors['name'],
            ),
          ),
          const SizedBox(height: 16),
          TextField(
            key: LotManagementView.deadlineKey,
            controller: _deadlineText,
            readOnly: true,
            enabled: !_sending,
            onTap: pickDeadline,
            style: TextStyle(color: colors.textPrimary),
            decoration: decoration(
              LotManagementView.deadlineLabel,
              _fieldErrors['offersClosingDate'],
              suffix: const Icon(
                Icons.calendar_today_outlined,
                color: brightSideAmber,
              ),
            ),
          ),
          const SizedBox(height: 16),
          Text(
            LotManagementView.summary(selected, hidden: hidden),
            key: LotManagementView.summaryKey,
            style: TextStyle(
              color: colors.textPrimary,
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
          if (editing != null) ...[
            const SizedBox(height: 8),
            Text(
              LotManagementView.moveHint,
              style: TextStyle(color: colors.textSecondary, fontSize: 13),
            ),
          ],
          if (_formError != null) ...[
            const SizedBox(height: 12),
            Column(
              key: LotManagementView.warningKey,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  LotManagementView.warningTitle,
                  style: TextStyle(
                    color: brightSideError,
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                Text(
                  _formError!,
                  style: const TextStyle(color: brightSideError, fontSize: 15),
                ),
              ],
            ),
          ],
          const SizedBox(height: 16),
          Wrap(
            spacing: 16,
            runSpacing: 12,
            children: [
              FilledButton(
                key: LotManagementView.submitKey,
                onPressed: _sending
                    ? null
                    : editing == null
                    ? createLot
                    : saveLot,
                style: FilledButton.styleFrom(
                  backgroundColor: brightSideAmber,
                  foregroundColor: brightSideBlack,
                  minimumSize: const Size(140, 48),
                  shape: const RoundedRectangleBorder(
                    borderRadius: BorderRadius.all(Radius.circular(12)),
                  ),
                  textStyle: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                child: _sending
                    ? const SizedBox.square(
                        dimension: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : Text(
                        editing == null
                            ? LotManagementView.createLabel
                            : LotManagementView.saveLabel,
                      ),
              ),
              OutlinedButton(
                key: LotManagementView.cancelKey,
                onPressed: _sending ? null : cancelEdit,
                style: OutlinedButton.styleFrom(
                  foregroundColor: brightSideAmber,
                  minimumSize: const Size(120, 48),
                  side: const BorderSide(color: brightSideAmber, width: 2),
                  shape: const RoundedRectangleBorder(
                    borderRadius: BorderRadius.all(Radius.circular(12)),
                  ),
                  textStyle: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                child: const Text(LotManagementView.cancelLabel),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _enrollmentList(
    BuildContext context,
    CampaignLotsData data,
    List<LotEnrollment> listed,
    Map<int, int> numbers,
  ) {
    final BrightSideColors colors = BrightSideColors.of(context);
    if (listed.isEmpty) {
      return Text(
        LotManagementView.noFreeMessage,
        style: TextStyle(color: colors.textPrimary, fontSize: 15),
      );
    }
    final bool enabled = !_sending && _formShown(data);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final LotEnrollment e in listed)
          Row(
            children: [
              Checkbox(
                key: LotManagementView.enrollmentKey(e.id),
                value: _selected.contains(e.id),
                activeColor: brightSideAmber,
                checkColor: brightSideBlack,
                side: const BorderSide(color: brightSideAmber, width: 2),
                onChanged: enabled ? (_) => toggleEnrollment(e) : null,
              ),
              Expanded(
                child: Text(
                  <String>[
                    if (e.lotId != null) '#${numbers[e.lotId]}',
                    e.address.isEmpty ? LotManagementView.noAddress : e.address,
                    e.package,
                    LotManagementView.power(e.systemSize ?? 0),
                    if (!e.hasLocation) LotManagementView.noLocation,
                  ].join(' · '),
                  style: TextStyle(color: colors.textPrimary, fontSize: 14),
                ),
              ),
            ],
          ),
      ],
    );
  }

  Widget _map(
    BuildContext context,
    CampaignLotsData data,
    Map<int, int> numbers,
    bool sideBySide,
  ) {
    final Map<int, ManagedLot> lotsById = <int, ManagedLot>{
      for (final ManagedLot lot in data.lots) lot.id: lot,
    };
    final List<LotEnrollment> shown = data.enrollments
        .where(_enrollmentShown)
        .toList();
    final List<_Target> targets = <_Target>[];
    final List<MapPoint> points = <MapPoint>[];
    for (final LotEnrollment e in shown.where((e) => e.hasLocation)) {
      final String address = e.address.isEmpty
          ? LotManagementView.noAddress
          : e.address;
      final ManagedLot? lot = lotsById[e.lotId];
      final int? number = lot == null ? null : numbers[lot.id];
      final bool selected = _selected.contains(e.id);
      final String place = lot == null
          ? LotManagementView.freeLegend
          : '#$number ${lot.name}';
      targets.add((enrollment: e, lot: null));
      points.add(
        MapPoint(
          e.latitude!,
          e.longitude!,
          '$place · $address · ${e.package}'
          '${selected ? ' · ${LotManagementView.selectedLegend}' : ''}',
          color: selected
              ? brightSideAmber
              : lot == null
              ? MapWidget.mutedColor
              : LotManagementView.lotColour(number! - 1),
          text: selected
              ? LotManagementView.selectedMark
              : number == null
              ? null
              : '$number',
        ),
      );
    }
    for (final ManagedLot lot in data.lots.where(_lotShown)) {
      final int number = numbers[lot.id]!;
      targets.add((enrollment: null, lot: lot));
      points.add(
        MapPoint(
          lot.latitude,
          lot.longitude,
          '${LotManagementView.centreLegend} #$number ${lot.name}',
          color: LotManagementView.lotColour(number - 1),
          text: 'C$number',
        ),
      );
    }
    final int withoutLocation = shown.where((e) => !e.hasLocation).length;
    final TextStyle note = TextStyle(
      color: BrightSideColors.of(context).textSecondary,
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SizedBox(
          key: LotManagementView.mapAreaKey,
          height: sideBySide ? 480 : 360,
          child: ClipRRect(
            borderRadius: const BorderRadius.all(Radius.circular(20)),
            child: MapWidget(
              points: points,
              zoom: 14,
              // Without the form nothing can be chosen: a tap only shows
              // the tooltip of the marker.
              onPointTap: _formShown(data)
                  ? (int index) {
                      final LotEnrollment? enrollment =
                          targets[index].enrollment;
                      if (enrollment != null) {
                        toggleEnrollment(enrollment);
                      }
                    }
                  : null,
            ),
          ),
        ),
        if (withoutLocation > 0) ...[
          const SizedBox(height: 8),
          Text(
            LotManagementView.withoutLocationMessage(withoutLocation),
            style: note,
          ),
        ],
        const SizedBox(height: 8),
        // Only the lots shown on the map, with their own numbers and colours.
        _MapLegend(lots: data.lots.where(_lotShown).toList(), numbers: numbers),
      ],
    );
  }
}

/// Card with the border of the lot cards of `LotDetailsView`.
class _Card extends StatelessWidget {
  const _Card({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        border: Border.all(
          color: dark ? brightSideDarkCardBorder : brightSideCardBorder,
        ),
        borderRadius: const BorderRadius.all(Radius.circular(20)),
      ),
      child: child,
    );
  }
}

/// A lot: colour and number, status, values, deadline, offers and
/// "Modifica" / "Elimina", disabled with the reason when it cannot change.
class _LotCard extends StatelessWidget {
  const _LotCard({
    required this.lot,
    required this.number,
    required this.enabled,
    required this.onEdit,
    required this.onDelete,
    this.deleting = false,
  });

  final ManagedLot lot;
  final int number;
  final bool enabled;

  /// Whether this lot is being deleted: "Elimina" shows a spinner.
  final bool deleting;
  final VoidCallback onEdit;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle label = TextStyle(
      color: colors.textSecondary,
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    final TextStyle value = TextStyle(
      color: colors.textPrimary,
      fontSize: 14,
      fontWeight: FontWeight.w600,
    );
    Widget field(String name, String text) => Padding(
      padding: const EdgeInsets.only(top: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(width: 150, child: Text('$name:', style: label)),
          Expanded(child: Text(text, style: value)),
        ],
      ),
    );
    final bool editable = lot.isEditable && enabled;
    final String? reason = !lot.isOpen
        ? LotManagementView.closedReason
        : lot.hasOffers
        ? LotManagementView.offersReason
        : null;
    final Color statusColour = lot.isOpen
        ? brightSideAmber
        : colors.textSecondary;
    return _Card(
      key: LotManagementView.lotCardKey(lot.id),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.only(top: 4, right: 8),
                child: _Dot(
                  colour: LotManagementView.lotColour(number - 1),
                  text: '$number',
                ),
              ),
              Expanded(
                child: Text(
                  '#$number ${lot.name}',
                  style: value.copyWith(fontSize: 18),
                ),
              ),
              const SizedBox(width: 8),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 2,
                ),
                decoration: BoxDecoration(
                  border: Border.all(color: statusColour, width: 2),
                  borderRadius: const BorderRadius.all(Radius.circular(999)),
                ),
                child: Text(
                  LotManagementView.statusLabel(lot.status),
                  style: TextStyle(
                    color: statusColour,
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 4),
          field(LotManagementView.membersLabel, '${lot.memberCount}'),
          field(
            LotManagementView.powerLabel,
            LotManagementView.power(lot.totalPowerKwp),
          ),
          field(
            LotManagementView.packagesLabel,
            lot.packages.map((PackageOption p) => p.name).join(', '),
          ),
          field(
            LotManagementView.deadlineLabel,
            italianDate(lot.offersClosingDate),
          ),
          field(LotManagementView.offersLabel, lot.hasOffers ? 'Sì' : 'No'),
          if (reason != null) ...[
            const SizedBox(height: 10),
            Text(reason, style: label),
          ],
          const SizedBox(height: 12),
          Wrap(
            spacing: 12,
            runSpacing: 8,
            alignment: WrapAlignment.end,
            children: [
              OutlinedButton(
                key: LotManagementView.editKey(lot.id),
                onPressed: editable ? onEdit : null,
                style: OutlinedButton.styleFrom(
                  foregroundColor: brightSideAmber,
                  side: BorderSide(
                    color: editable ? brightSideAmber : colors.textSecondary,
                    width: 2,
                  ),
                  shape: const RoundedRectangleBorder(
                    borderRadius: BorderRadius.all(Radius.circular(12)),
                  ),
                ),
                child: const Text(LotManagementView.editLabel),
              ),
              OutlinedButton(
                key: LotManagementView.deleteKey(lot.id),
                onPressed: editable ? onDelete : null,
                style: OutlinedButton.styleFrom(
                  foregroundColor: brightSideError,
                  side: BorderSide(
                    color: editable ? brightSideError : colors.textSecondary,
                    width: 2,
                  ),
                  shape: const RoundedRectangleBorder(
                    borderRadius: BorderRadius.all(Radius.circular(12)),
                  ),
                ),
                // A delete in progress shows a spinner in its button, also
                // when the form, with its own spinner, is hidden (RNF_US_1).
                child: deleting
                    ? const SizedBox.square(
                        dimension: 16,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: brightSideError,
                        ),
                      )
                    : const Text(LotManagementView.deleteLabel),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// A round dot like a marker of the map, with an optional [text] inside.
///
/// An [outlined] dot has no fill: its border and text have [colour].
class _Dot extends StatelessWidget {
  const _Dot({required this.colour, this.text, this.outlined = false});

  final Color colour;
  final String? text;
  final bool outlined;

  @override
  Widget build(BuildContext context) {
    final String? text = this.text;
    return Container(
      width: 22,
      height: 22,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: outlined ? Colors.transparent : colour,
        shape: BoxShape.circle,
        border: Border.all(
          color: outlined ? colour : brightSideBlack,
          width: 2,
        ),
      ),
      child: text == null
          ? null
          : ExcludeSemantics(
              child: Text(
                text,
                style: TextStyle(
                  color: outlined
                      ? colour
                      : colour.computeLuminance() > 0.4
                      ? brightSideBlack
                      : Colors.white,
                  fontSize: 9,
                  fontWeight: FontWeight.w700,
                  height: 1,
                ),
              ),
            ),
    );
  }
}

/// Legend of the map: every colour with its text (accessibility: colour is
/// never the only cue, as in #45). The lot centres have a neutral outlined
/// dot, because a grey fill means a free enrollment.
class _MapLegend extends StatelessWidget {
  const _MapLegend({required this.lots, required this.numbers});

  final List<ManagedLot> lots;
  final Map<int, int> numbers;

  @override
  Widget build(BuildContext context) {
    final TextStyle text = TextStyle(
      color: BrightSideColors.of(context).textSecondary,
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    Widget entry(
      Color colour,
      String? mark,
      String label, {
      bool outlined = false,
    }) => Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        _Dot(colour: colour, text: mark, outlined: outlined),
        const SizedBox(width: 6),
        Text(label, style: text),
      ],
    );
    return Wrap(
      key: LotManagementView.mapLegendKey,
      spacing: 20,
      runSpacing: 6,
      children: [
        for (final ManagedLot lot in lots)
          entry(
            LotManagementView.lotColour(numbers[lot.id]! - 1),
            '${numbers[lot.id]}',
            '#${numbers[lot.id]} ${lot.name}',
          ),
        entry(MapWidget.mutedColor, null, LotManagementView.freeLegend),
        entry(
          brightSideAmber,
          LotManagementView.selectedMark,
          LotManagementView.selectedLegend,
        ),
        entry(
          BrightSideColors.of(context).textSecondary,
          'C',
          LotManagementView.centreLegend,
          outlined: true,
        ),
      ],
    );
  }
}
