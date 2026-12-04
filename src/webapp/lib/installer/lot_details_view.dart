/// "Dettaglio lotti": the lots of a campaign with their members, power,
/// requested packages and position on the map (RF_GI_1, UC_GI_1 step 4), and
/// "Presenta offerta" of the open lots (RF_GI_2, UC_GI_2).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/municipality_gui.dart' show italianDate;
import 'installer_gui.dart';
import 'offer_submission_form_view.dart';

/// The lots of [campaign] and the map of their positions.
///
/// The positions are the coordinates saved in the database; the map tiles
/// come from the map service (OpenStreetMap). When they cannot be loaded,
/// [MapWidget] shows "Impossibile connettersi al Servizio Mappe, riprovare
/// più tardi" (flow 4.b1) and the lots stay on the page.
class LotDetailsView extends StatefulWidget {
  /// Creates the lots of [campaign] on [gui].
  ///
  /// [campaign] is null when the page is opened without a campaign: it then
  /// asks to choose one and sends no request. [onBack] returns to the
  /// campaigns; [onSessionExpired] gets the message of a 401 and opens the
  /// login page.
  const LotDetailsView({
    required this.gui,
    required this.campaign,
    required this.onBack,
    required this.onSessionExpired,
    super.key,
  });

  /// Calls of the Installer Management subsystem.
  final InstallerGUI gui;

  /// The campaign chosen in the list, or null.
  final InstallerCampaign? campaign;

  /// Opens `InstallerCampaignsView` again.
  final VoidCallback onBack;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Label of the link back to the campaigns.
  static const String backLabel = '← Torna alle campagne';

  /// Title of the content for the campaign [name] (UC_GI_1 mockup, page 2).
  static String title(String name) => 'DETTAGLIO LOTTI: ${name.toUpperCase()}';

  /// Line under the title.
  static String subtitle(InstallerCampaign campaign) =>
      'Comune di ${campaign.municipality} · '
      'Scadenza ${italianDate(campaign.closingDate)}';

  /// Text shown when no campaign was chosen.
  static const String noCampaignMessage = 'Seleziona una campagna da Campagne';

  /// Message of flow 4.a1 (`docs/conventions.md` 4.2).
  static String noLotsMessage(String campaign) =>
      "L'elenco dei lotti non è disponibile per la campagna «$campaign». "
      "Selezionare un'altra campagna.";

  /// Label of the number of members.
  static const String membersLabel = 'Aderenti';

  /// Label of the total power.
  static const String powerLabel = 'Potenza totale';

  /// Label of the packages.
  static const String packagesLabel = 'Pacchetti richiesti';

  /// Label of the closing date of the offers.
  static const String offersClosingLabel = 'Scadenza offerte';

  /// Label of the button of the open lots: it opens
  /// [OfferSubmissionFormView] (UC_GI_2).
  static const String offerLabel = 'Presenta offerta';

  /// Mark of a lot with an offer submitted from this page (UC_GI_2, step 7).
  static const String offerSubmittedLabel = 'Offerta presentata';

  /// [kwp] in Italian, without decimals when it has none: "54 kWp".
  static String power(double kwp) {
    final String number = kwp == kwp.roundToDouble()
        ? kwp.toStringAsFixed(0)
        : kwp.toString().replaceAll('.', ',');
    return '$number kWp';
  }

  /// The packages of a lot: "Solo impianto (5), Impianto + batteria (7)".
  static String packages(List<LotPackage> packages) => packages
      .map((LotPackage package) => '${package.name} (${package.count})')
      .join(', ');

  /// Label of the [index]-th lot (from 1) on the map: "#1 Lotto 1 (36 kWp)".
  /// A closed lot adds "· Chiuso": its marker is grey, and the label says
  /// why for who does not tell the colours apart.
  static String mapLabel(int index, InstallerLot lot) =>
      '#$index ${lot.name} (${power(lot.totalPowerKwp)})'
      '${lot.isOpen ? '' : ' · ${LotStatuses.labelOf(lot.status)}'}';

  /// Labels of the legend under the map: gold for the open lots, grey for
  /// the closed ones.
  static const String openLegend = 'Lotto aperto';

  /// See [openLegend].
  static const String closedLegend = 'Lotto chiuso';

  /// Key of the legend under the map.
  static const Key mapLegendKey = ValueKey<String>('lot-map-legend');

  /// Key of the area of the map.
  static const Key mapAreaKey = ValueKey<String>('lot-map');

  /// Key of the link back to the campaigns.
  static const Key backKey = ValueKey<String>('back-to-campaigns');

  /// Narrowest page with the map next to the lots; below it the map goes
  /// under them.
  static const double sideBySideWidth = 900;

  /// Narrowest page with the large title and margins.
  static const double compactWidth = 640;

  @override
  State<LotDetailsView> createState() => LotDetailsViewState();
}

/// State of [LotDetailsView].
class LotDetailsViewState extends State<LotDetailsView> {
  Future<CampaignLots>? _lots;

  /// The lot whose offer pages are open, or null for the list of the lots.
  InstallerLot? _offerLot;

  /// Ids of the lots with an offer submitted from this page.
  final Set<int> _submitted = <int>{};

  @override
  void initState() {
    super.initState();
    final InstallerCampaign? campaign = widget.campaign;
    if (campaign != null) {
      _lots = _load(campaign.id);
    }
  }

  /// Returns to the list of the campaigns.
  void backToCampaigns() => widget.onBack();

  /// Opens the offer pages of [lot] (UC_GI_2, step 1).
  void openOffer(InstallerLot lot) => setState(() => _offerLot = lot);

  void _closeOffer({bool? submitted}) {
    setState(() {
      final int id = _offerLot!.id;
      if (submitted == true) {
        _submitted.add(id);
      } else if (submitted == false) {
        _submitted.remove(id);
      }
      _offerLot = null;
    });
  }

  Future<CampaignLots> _load(int id) async {
    try {
      return await widget.gui.listLots(id);
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      }
      rethrow;
    }
  }

  void _reload() {
    setState(() {
      // The FutureBuilder listens from the next frame: an error that comes
      // before it is not reported as uncaught, and the builder still gets it.
      _lots = _load(widget.campaign!.id)..ignore();
    });
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final double width = constraints.maxWidth;
        final bool narrow = width < LotDetailsView.compactWidth;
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
                  key: LotDetailsView.backKey,
                  onPressed: backToCampaigns,
                  style: TextButton.styleFrom(
                    foregroundColor: BrightSideColors.of(context).textPrimary,
                    padding: EdgeInsets.zero,
                    textStyle: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  child: const Text(LotDetailsView.backLabel),
                ),
              ),
              ..._content(
                context,
                narrow,
                width >= LotDetailsView.sideBySideWidth,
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
    final InstallerCampaign? campaign = widget.campaign;
    if (campaign == null) {
      return [Text(LotDetailsView.noCampaignMessage, style: text)];
    }
    final InstallerLot? offerLot = _offerLot;
    if (offerLot != null) {
      return [
        OfferSubmissionFormView(
          key: ValueKey<String>('offer-${offerLot.id}'),
          gui: widget.gui,
          lot: offerLot,
          onBack: _closeOffer,
          onSaved: (submitted) => _closeOffer(submitted: submitted),
          onSessionExpired: widget.onSessionExpired,
        ),
      ];
    }
    return [
      Text(
        LotDetailsView.title(campaign.name),
        style: TextStyle(
          color: brightSideAmber,
          fontSize: narrow ? 24 : 38,
          fontWeight: FontWeight.w700,
        ),
      ),
      Text(LotDetailsView.subtitle(campaign), style: text),
      const SizedBox(height: 24),
      FutureBuilder<CampaignLots>(
        future: _lots,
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
          final List<InstallerLot> lots = snapshot.data!.lots;
          if (lots.isEmpty) {
            return Text(
              LotDetailsView.noLotsMessage(campaign.name),
              style: text,
            );
          }
          return showLots(lots, sideBySide);
        },
      ),
    ];
  }

  /// The lots and their map: side by side on a wide page, the map under the
  /// lots on a narrow one (UC_GI_1, step 4).
  Widget showLots(List<InstallerLot> lots, bool sideBySide) {
    final Widget list = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (int i = 0; i < lots.length; i++)
          _LotCard(
            index: i + 1,
            lot: lots[i],
            offerSubmitted: _submitted.contains(lots[i].id),
            onOffer: () => openOffer(lots[i]),
          ),
      ],
    );
    final Widget map = SizedBox(
      key: LotDetailsView.mapAreaKey,
      height: sideBySide ? 480 : 360,
      child: ClipRRect(
        borderRadius: const BorderRadius.all(Radius.circular(20)),
        child: MapWidget(
          points: <MapPoint>[
            for (int i = 0; i < lots.length; i++)
              MapPoint(
                lots[i].latitude,
                lots[i].longitude,
                LotDetailsView.mapLabel(i + 1, lots[i]),
                muted: !lots[i].isOpen,
              ),
          ],
          zoom: 14,
        ),
      ),
    );
    final Widget mapWithLegend = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [map, const SizedBox(height: 8), const _MapLegend()],
    );
    if (!sideBySide) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [list, const SizedBox(height: 12), mapWithLegend],
      );
    }
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(flex: 3, child: list),
        const SizedBox(width: 24),
        Expanded(flex: 2, child: mapWithLegend),
      ],
    );
  }
}

/// A lot: members, power, packages, offers deadline, status and "Presenta
/// offerta" for an open lot (UC_GI_1 mockup, page 2), with "Offerta
/// presentata" after the offer (UC_GI_2, step 7).
class _LotCard extends StatelessWidget {
  const _LotCard({
    required this.index,
    required this.lot,
    required this.offerSubmitted,
    required this.onOffer,
  });

  final int index;
  final InstallerLot lot;
  final bool offerSubmitted;
  final VoidCallback onOffer;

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
          SizedBox(width: 150, child: Text('$name:', style: label)),
          Expanded(child: Text(text, style: value)),
        ],
      ),
    );
    return Container(
      key: ValueKey<int>(lot.id),
      margin: const EdgeInsets.only(bottom: 12),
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
                  '#$index ${lot.name}',
                  style: value.copyWith(fontSize: 18),
                ),
              ),
              const SizedBox(width: 8),
              _LotStatusBadge(lot: lot),
            ],
          ),
          const SizedBox(height: 4),
          field(LotDetailsView.membersLabel, '${lot.memberCount}'),
          field(
            LotDetailsView.powerLabel,
            LotDetailsView.power(lot.totalPowerKwp),
          ),
          field(
            LotDetailsView.packagesLabel,
            LotDetailsView.packages(lot.packages),
          ),
          field(
            LotDetailsView.offersClosingLabel,
            italianDate(lot.offersClosingDate),
          ),
          if (lot.isOpen) ...[
            const SizedBox(height: 14),
            Wrap(
              alignment: WrapAlignment.end,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 12,
              runSpacing: 8,
              children: [
                if (offerSubmitted)
                  Text(
                    '✓ ${LotDetailsView.offerSubmittedLabel}',
                    style: value.copyWith(color: brightSideAmber),
                  ),
                FilledButton(
                  onPressed: onOffer,
                  style: FilledButton.styleFrom(
                    backgroundColor: brightSideAmber,
                    foregroundColor: brightSideBlack,
                    shape: const RoundedRectangleBorder(
                      borderRadius: BorderRadius.all(Radius.circular(12)),
                    ),
                    textStyle: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  child: const Text(LotDetailsView.offerLabel),
                ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}

/// Status of a lot: gold for an open lot, grey for a closed one.
class _LotStatusBadge extends StatelessWidget {
  const _LotStatusBadge({required this.lot});

  final InstallerLot lot;

  @override
  Widget build(BuildContext context) {
    final Color color = lot.isOpen
        ? brightSideAmber
        : BrightSideColors.of(context).textSecondary;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
      decoration: BoxDecoration(
        border: Border.all(color: color, width: 2),
        borderRadius: const BorderRadius.all(Radius.circular(999)),
      ),
      child: Text(
        LotStatuses.labelOf(lot.status),
        style: TextStyle(
          color: color,
          fontSize: 12,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}

/// Legend of the map of the lots: a gold dot for the open lots, a grey one
/// for the closed ones.
class _MapLegend extends StatelessWidget {
  const _MapLegend();

  @override
  Widget build(BuildContext context) {
    final TextStyle text = TextStyle(
      color: BrightSideColors.of(context).textSecondary,
      fontSize: 13,
      fontWeight: FontWeight.w600,
    );
    Widget entry(Color colour, String label) => Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 12,
          height: 12,
          decoration: BoxDecoration(
            color: colour,
            shape: BoxShape.circle,
            border: Border.all(color: brightSideBlack, width: 2),
          ),
        ),
        const SizedBox(width: 6),
        Text(label, style: text),
      ],
    );
    return Wrap(
      key: LotDetailsView.mapLegendKey,
      spacing: 20,
      runSpacing: 6,
      children: [
        entry(brightSideAmber, LotDetailsView.openLegend),
        entry(MapWidget.mutedColor, LotDetailsView.closedLegend),
      ],
    );
  }
}
