/// "Campagne": the open campaigns of the installer's operating area, with the
/// geographic filter (RF_GI_1, UC_GI_1 steps 1-3).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/municipality_gui.dart'
    show CampaignStatuses, italianDate;
import '../region/region_gui.dart' show OperatingAreas;
import 'installer_gui.dart';

/// Page of the installer with the open campaigns of its operating area.
class InstallerCampaignsView extends StatefulWidget {
  /// Creates the page on [gui]; [onOpenCampaign] opens the lots of a
  /// campaign (step 3).
  ///
  /// [onSessionExpired] gets the message of a 401 and opens the login page.
  /// [initialFilter] is the filter of the first search: the one applied
  /// before opening the lots, when the installer comes back from them.
  const InstallerCampaignsView({
    required this.gui,
    required this.onOpenCampaign,
    required this.onSessionExpired,
    this.initialFilter = '',
    super.key,
  });

  /// Calls of the Installer Management subsystem.
  final InstallerGUI gui;

  /// Opens `LotDetailsView` for the campaign, with the filter of the list,
  /// so that "← Torna alle campagne" can apply it again.
  final void Function(InstallerCampaign campaign, String filter) onOpenCampaign;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Filter of the first search; empty for the whole operating area.
  final String initialFilter;

  /// [text] as it is searched and quoted: single spaces, none around it, as
  /// the backend reads the filter.
  static String normalizeFilter(String text) =>
      text.trim().replaceAll(RegExp(r'\s+'), ' ');

  /// Title of the content (UC_GI_1 mockup, page 1).
  static const String title = 'CAMPAGNE APERTE NELLA TUA AREA OPERATIVA';

  /// The operating area of the installer, under the title: "Area operativa:
  /// Provincia di Napoli" (`OperatingAreas` labels).
  static String areaLabel(String operatingArea) =>
      'Area operativa: ${OperatingAreas.labelOf(operatingArea)}';

  /// Key of the operating area under the title.
  static const Key areaKey = ValueKey<String>('operating-area');

  /// Label of the filter.
  static const String filterLabel =
      'FILTRO GEOGRAFICO (Provincia o Comune in Campania):';

  /// Text of the empty filter.
  static const String filterHint = 'Es. Napoli, Ottaviano';

  /// Label of the button that applies the filter.
  static const String applyLabel = 'Filtra';

  /// Label of the button that removes the filter.
  static const String removeLabel = 'Rimuovi filtro';

  /// Title of the warning of flow 1.a2.
  static const String warningTitle = 'ATTENZIONE!';

  /// Message of flow 2.a1 for [filter]; for the whole area when it is empty
  /// (`docs/conventions.md` 4.2).
  static String noCampaignsMessage(String filter) => filter.isEmpty
      ? 'Non risultano campagne aperte nella tua area operativa.'
      : 'Non risultano campagne aperte per il filtro geografico «$filter». '
            'Modificare o rimuovere il filtro.';

  /// Label of the municipality of a campaign.
  static const String municipalityLabel = 'Comune';

  /// Label of the closing date of a campaign.
  static const String closingDateLabel = 'Data scadenza';

  /// Label of the number of lots of a campaign.
  static const String lotCountLabel = 'Lotti disponibili';

  /// Label of the button that opens the lots of a campaign.
  static const String openLotsLabel = 'Visualizza lotti →';

  /// Code of the API for invalid data (`docs/conventions.md` 4.1): with the
  /// field `geoFilter` it is the warning of flow 1.a2.
  static const String invalidDataCode = 'INVALID_DATA';

  /// Key of the filter field.
  static const Key filterKey = ValueKey<String>('geo-filter');

  /// Key of "Filtra".
  static const Key applyKey = ValueKey<String>('apply-geo-filter');

  /// Key of "Rimuovi filtro".
  static const Key removeKey = ValueKey<String>('remove-geo-filter');

  /// Key of the warning of flow 1.a2.
  static const Key warningKey = ValueKey<String>('geo-filter-warning');

  /// Narrowest page with the large title and margins.
  static const double compactWidth = 640;

  @override
  State<InstallerCampaignsView> createState() => InstallerCampaignsViewState();
}

/// State of [InstallerCampaignsView].
class InstallerCampaignsViewState extends State<InstallerCampaignsView> {
  final TextEditingController _filter = TextEditingController();

  /// The campaigns of the last search.
  late Future<List<InstallerCampaign>> _campaigns;

  /// The filter of the last search, for the message of flow 2.a1.
  String _applied = '';

  /// The operating area, shown under the title once read; the page works
  /// without it.
  InstallerProfile? _profile;

  @override
  void initState() {
    super.initState();
    final String filter = InstallerCampaignsView.normalizeFilter(
      widget.initialFilter,
    );
    _filter.text = filter;
    _campaigns = _load(filter);
    _loadProfile();
  }

  Future<void> _loadProfile() async {
    try {
      final InstallerProfile profile = await widget.gui.getOperatingArea();
      if (mounted) {
        setState(() => _profile = profile);
      }
    } on ApiException {
      // The list of the campaigns reports the errors; the area is only shown.
    }
  }

  @override
  void dispose() {
    _filter.dispose();
    super.dispose();
  }

  /// Searches the campaigns with the filter typed (UC_GI_1, step 1).
  void applyFilter() {
    final String filter = InstallerCampaignsView.normalizeFilter(_filter.text);
    _filter.text = filter;
    _search(filter);
  }

  /// Empties the filter and lists the whole operating area.
  void removeFilter() {
    _filter.clear();
    _search('');
  }

  /// Opens the lots of [campaign] (UC_GI_1, step 3).
  void selectCampaign(InstallerCampaign campaign) =>
      widget.onOpenCampaign(campaign, _applied);

  void _search(String filter) {
    setState(() {
      // The FutureBuilder listens from the next frame: an error that comes
      // before it is not reported as uncaught, and the builder still gets it.
      _campaigns = _load(filter)..ignore();
    });
  }

  /// Reads the campaigns; a 401 sends the user back to the login page.
  Future<List<InstallerCampaign>> _load(String filter) async {
    _applied = filter;
    try {
      return await widget.gui.listCampaigns(filter);
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      }
      rethrow;
    }
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final bool narrow =
            constraints.maxWidth < InstallerCampaignsView.compactWidth;
        return SingleChildScrollView(
          padding: narrow
              ? const EdgeInsets.fromLTRB(16, 20, 16, 16)
              : const EdgeInsets.fromLTRB(60, 27, 24, 24),
          child: FutureBuilder<List<InstallerCampaign>>(
            future: _campaigns,
            builder: (context, snapshot) => Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  InstallerCampaignsView.title,
                  style: TextStyle(
                    color: brightSideAmber,
                    fontSize: narrow ? 24 : 38,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                if (_profile != null)
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Align(
                      alignment: Alignment.centerLeft,
                      child: _StatusBadge(
                        key: InstallerCampaignsView.areaKey,
                        label: InstallerCampaignsView.areaLabel(
                          _profile!.operatingArea,
                        ),
                      ),
                    ),
                  ),
                const SizedBox(height: 20),
                _filterBox(snapshot),
                const SizedBox(height: 24),
                _results(snapshot),
              ],
            ),
          ),
        );
      },
    );
  }

  /// Whether [snapshot] holds the warning of flow 1.a2.
  static bool _invalidFilter(AsyncSnapshot<List<InstallerCampaign>> snapshot) {
    final Object? error = snapshot.error;
    return error is ApiException &&
        error.code == InstallerCampaignsView.invalidDataCode &&
        error.fields.contains('geoFilter');
  }

  Widget _filterBox(AsyncSnapshot<List<InstallerCampaign>> snapshot) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool loading = snapshot.connectionState != ConnectionState.done;
    final bool invalid = _invalidFilter(snapshot);
    final OutlineInputBorder border = OutlineInputBorder(
      borderRadius: const BorderRadius.all(Radius.circular(27)),
      borderSide: BorderSide(
        color: invalid ? brightSideError : brightSideAmber,
        width: 2,
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          InstallerCampaignsView.filterLabel,
          style: TextStyle(
            color: colors.textPrimary,
            fontSize: 15,
            fontWeight: FontWeight.w700,
          ),
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 12,
          runSpacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: TextField(
                key: InstallerCampaignsView.filterKey,
                controller: _filter,
                enabled: !loading,
                textInputAction: TextInputAction.search,
                onSubmitted: (_) => applyFilter(),
                decoration: InputDecoration(
                  hintText: InstallerCampaignsView.filterHint,
                  contentPadding: const EdgeInsets.symmetric(
                    horizontal: 20,
                    vertical: 14,
                  ),
                  enabledBorder: border,
                  focusedBorder: border,
                  disabledBorder: border,
                  border: border,
                ),
              ),
            ),
            FilledButton(
              key: InstallerCampaignsView.applyKey,
              onPressed: loading ? null : applyFilter,
              style: FilledButton.styleFrom(
                backgroundColor: brightSideAmber,
                foregroundColor: brightSideBlack,
                minimumSize: const Size(110, 44),
                shape: const RoundedRectangleBorder(
                  borderRadius: BorderRadius.all(Radius.circular(12)),
                ),
                textStyle: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                ),
              ),
              child: const Text(InstallerCampaignsView.applyLabel),
            ),
            OutlinedButton(
              key: InstallerCampaignsView.removeKey,
              onPressed: loading ? null : removeFilter,
              style: OutlinedButton.styleFrom(
                foregroundColor: colors.textPrimary,
                side: const BorderSide(color: brightSideAmber, width: 2),
                minimumSize: const Size(140, 44),
                shape: const RoundedRectangleBorder(
                  borderRadius: BorderRadius.all(Radius.circular(12)),
                ),
                textStyle: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w600,
                ),
              ),
              child: const Text(InstallerCampaignsView.removeLabel),
            ),
          ],
        ),
      ],
    );
  }

  Widget _results(AsyncSnapshot<List<InstallerCampaign>> snapshot) {
    final BrightSideColors colors = BrightSideColors.of(context);
    if (snapshot.connectionState != ConnectionState.done) {
      return const SizedBox(height: 200, child: LoadingIndicator());
    }
    if (_invalidFilter(snapshot)) {
      return _Warning(message: (snapshot.error! as ApiException).message);
    }
    if (snapshot.hasError) {
      final Object? error = snapshot.error;
      final bool unauthorized =
          error is ApiException && error.code == ApiClient.unauthorizedCode;
      return ErrorMessage(
        message: error is ApiException
            ? error.message
            : ApiClient.systemErrorMessage,
        onRetry: unauthorized ? null : () => _search(_applied),
      );
    }
    final List<InstallerCampaign> campaigns = snapshot.data!;
    if (campaigns.isEmpty) {
      return Text(
        InstallerCampaignsView.noCampaignsMessage(_applied),
        style: TextStyle(color: colors.textPrimary, fontSize: 15),
      );
    }
    return Wrap(
      spacing: 16,
      runSpacing: 16,
      children: [
        for (final InstallerCampaign campaign in campaigns)
          _CampaignCard(
            campaign: campaign,
            onOpen: () => selectCampaign(campaign),
          ),
      ],
    );
  }
}

/// The warning of flow 1.a2, in red under "ATTENZIONE!", as in the forms.
class _Warning extends StatelessWidget {
  const _Warning({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Column(
      key: InstallerCampaignsView.warningKey,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          InstallerCampaignsView.warningTitle,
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
    );
  }
}

/// A campaign: name, status, municipality, closing date, number of lots and
/// "Visualizza lotti" (UC_GI_1 mockup, page 1).
class _CampaignCard extends StatelessWidget {
  const _CampaignCard({required this.campaign, required this.onOpen});

  final InstallerCampaign campaign;
  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final bool dark = Theme.of(context).brightness == Brightness.dark;
    final Color border = dark ? brightSideDarkCardBorder : brightSideCardBorder;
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
          SizedBox(width: 130, child: Text('$name:', style: label)),
          Expanded(child: Text(text, style: value)),
        ],
      ),
    );
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 380),
      child: Container(
        key: ValueKey<int>(campaign.id),
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          border: Border.all(color: border),
          borderRadius: const BorderRadius.all(Radius.circular(20)),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Text(
                    campaign.name,
                    style: value.copyWith(fontSize: 18),
                  ),
                ),
                const SizedBox(width: 8),
                _StatusBadge(label: CampaignStatuses.labelOf(campaign.status)),
              ],
            ),
            const SizedBox(height: 6),
            field(
              InstallerCampaignsView.municipalityLabel,
              '${campaign.municipality} (${campaign.province})',
            ),
            field(
              InstallerCampaignsView.closingDateLabel,
              italianDate(campaign.closingDate),
            ),
            field(InstallerCampaignsView.lotCountLabel, '${campaign.lotCount}'),
            const SizedBox(height: 14),
            Align(
              alignment: Alignment.centerRight,
              child: TextButton(
                onPressed: onOpen,
                style: TextButton.styleFrom(
                  foregroundColor: dark ? brightSideAmber : colors.textPrimary,
                  textStyle: const TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                child: const Text(InstallerCampaignsView.openLotsLabel),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Status of a campaign, or the operating area: a gold outline badge.
class _StatusBadge extends StatelessWidget {
  const _StatusBadge({required this.label, super.key});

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
          fontSize: 12,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}
