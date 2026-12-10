import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../routes.dart';
import 'campaign_details_view.dart';
import 'citizen_gui.dart';
import 'empty_state_card.dart';

/// "Campagne" section: the open campaigns of the municipalities where the
/// citizen owns a property (RF_GCI_4; UI spec, pages 8 and 14).
///
/// Without [citizenGui] (the widget tests of the shell) it shows only the
/// empty state. "Seleziona Campagna" opens [CampaignDetailsView]; when the
/// citizen comes back, the list is read again, so that the enrollments are
/// up to date. It is read again also each time [shown] changes, when the
/// citizen comes back to the tab (PR #64 review).
class CampaignsView extends StatefulWidget {
  const CampaignsView({
    super.key,
    this.citizenGui,
    this.userGui,
    this.onOpenMyProperties,
    this.shown,
  });

  /// Title of the page in the app bar and label of the tab.
  static const String title = 'Campagne';

  /// Title of the pages opened from the list (UI spec, pages 14-16).
  static const String detailsTitle = 'Campagne Comunali';

  /// Label of the button that opens the energy sheet.
  static const String prepareEnergySheetLabel =
      'Prepara la tua scheda energetica';

  /// Heading of the empty list.
  static const String emptyHeading = 'Nessuna campagna aperta nei tuoi Comuni';

  /// Line above the cards.
  static const String intro = 'Campagne aperte pubblicate dai tuoi Comuni:';

  /// Label of the button of each card.
  static const String selectLabel = 'Seleziona Campagna';

  /// Reads the campaigns; null shows only the empty state.
  final CitizenGUI? citizenGui;

  /// Clears the session when the token has expired (401).
  final UserGUI? userGui;

  /// Opens the "Immobili" tab, where the energy sheets are prepared.
  final VoidCallback? onOpenMyProperties;

  /// Notifies when the "Campagne" tab is shown again; the list is then read
  /// again.
  final Listenable? shown;

  @override
  State<CampaignsView> createState() => _CampaignsViewState();
}

class _CampaignsViewState extends State<CampaignsView> {
  Future<List<CitizenCampaign>>? _campaigns;

  @override
  void initState() {
    super.initState();
    _campaigns = _load();
    widget.shown?.addListener(_reload);
  }

  @override
  void didUpdateWidget(CampaignsView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.shown != widget.shown) {
      oldWidget.shown?.removeListener(_reload);
      widget.shown?.addListener(_reload);
    }
  }

  @override
  void dispose() {
    widget.shown?.removeListener(_reload);
    super.dispose();
  }

  Future<List<CitizenCampaign>>? _load() {
    final CitizenGUI? gui = widget.citizenGui;
    if (gui == null) {
      return null;
    }
    // A reload can fail before the FutureBuilder listens to the new future:
    // the error is shown by the builder, not reported as unhandled.
    final Future<List<CitizenCampaign>> campaigns = _read(gui);
    campaigns.ignore();
    return campaigns;
  }

  Future<List<CitizenCampaign>> _read(CitizenGUI gui) async {
    try {
      return await gui.listCampaigns();
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode && mounted) {
        await openLoginAfterExpiry(context, widget.userGui, error.message);
      }
      rethrow;
    }
  }

  void _reload() {
    setState(() {
      _campaigns = _load();
    });
  }

  /// "Prepara la tua scheda energetica": the energy sheet starts from a
  /// property of "I miei immobili" (entry condition of UC_GCI_15, issue #48),
  /// the "Immobili" tab of the shell, or its route without the shell.
  void _openMyProperties() {
    final VoidCallback? open = widget.onOpenMyProperties;
    if (open != null) {
      open();
    } else {
      Navigator.of(context).pushNamed(Routes.myProperties);
    }
  }

  Future<void> _open(CitizenCampaign campaign) async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (BuildContext context) => CampaignDetailsView(
          citizenGui: widget.citizenGui!,
          campaign: campaign,
          userGui: widget.userGui,
          onOpenMyProperties: widget.onOpenMyProperties,
        ),
      ),
    );
    if (mounted) {
      _reload();
    }
  }

  @override
  Widget build(BuildContext context) {
    final Future<List<CitizenCampaign>>? campaigns = _campaigns;
    if (campaigns == null) {
      return _EmptyCampaigns(onPrepare: _openMyProperties);
    }
    return FutureBuilder<List<CitizenCampaign>>(
      future: campaigns,
      builder:
          (BuildContext context, AsyncSnapshot<List<CitizenCampaign>> state) {
            if (state.connectionState != ConnectionState.done) {
              return const LoadingIndicator();
            }
            final Object? error = state.error;
            if (error != null) {
              return ErrorMessage(
                message: error is ApiException
                    ? error.message
                    : ApiClient.systemErrorMessage,
                onRetry: _reload,
              );
            }
            final List<CitizenCampaign> list = state.data!;
            if (list.isEmpty) {
              return _EmptyCampaigns(onPrepare: _openMyProperties);
            }
            return RefreshIndicator(
              onRefresh: () async {
                _reload();
                await _campaigns;
              },
              child: ListView(
                padding: const EdgeInsets.fromLTRB(16, 20, 16, 96),
                children: <Widget>[
                  Text(
                    CampaignsView.intro,
                    style: TextStyle(
                      color: BrightSideColors.of(context).textPrimary,
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: 12),
                  for (final CitizenCampaign campaign in list)
                    _CampaignCard(
                      campaign: campaign,
                      onSelect: () => _open(campaign),
                    ),
                ],
              ),
            );
          },
    );
  }
}

/// Empty state of the UI spec (page 8), with the text of issue #39.
class _EmptyCampaigns extends StatelessWidget {
  const _EmptyCampaigns({required this.onPrepare});

  /// Opens "I miei immobili", where the energy sheet is generated.
  final VoidCallback onPrepare;

  @override
  Widget build(BuildContext context) {
    return EmptyStateCard(
      icon: Icons.wb_sunny_outlined,
      eyebrow: 'Nessuna campagna registrata',
      heading: CampaignsView.emptyHeading,
      description:
          'Al momento i Comuni dei tuoi immobili non hanno campagne di '
          'acquisto di gruppo aperte. Prepara intanto la tua scheda '
          'energetica.',
      actionLabel: CampaignsView.prepareEnergySheetLabel,
      onAction: onPrepare,
    );
  }
}

/// Card of one campaign (UI spec, page 14).
class _CampaignCard extends StatelessWidget {
  const _CampaignCard({required this.campaign, required this.onSelect});

  final CitizenCampaign campaign;
  final VoidCallback onSelect;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(18, 16, 18, 16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Expanded(
                  child: Text(
                    campaign.name,
                    style: TextStyle(
                      color: colors.textPrimary,
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                StatusBadge(status: campaign.status),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              campaign.municipalityLabel,
              style: TextStyle(color: colors.textSecondary, fontSize: 13),
            ),
            const SizedBox(height: 8),
            LabelledValues(
              values: <(String, String)>[
                ('Scadenza', formatDate(campaign.closingDate)),
                ('Adesioni', campaign.enrollmentsLabel),
              ],
            ),
            const SizedBox(height: 4),
            LabelledValues(
              values: <(String, String)>[('Pacchetti', campaign.packageNames)],
            ),
            const SizedBox(height: 14),
            Center(
              child: FilledButton(
                onPressed: onSelect,
                child: const Text(CampaignsView.selectLabel),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Amber badge with the label of a campaign status ("Aperta").
class StatusBadge extends StatelessWidget {
  const StatusBadge({super.key, required this.status});

  /// Name of the `CampaignStatus`.
  final String status;

  @override
  Widget build(BuildContext context) {
    final bool open = status == CampaignStatuses.open;
    final ColorScheme scheme = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: open ? scheme.primary : scheme.surfaceContainerHighest,
        borderRadius: const BorderRadius.all(Radius.circular(10)),
      ),
      child: Text(
        CampaignStatuses.labelOf(status),
        style: TextStyle(
          color: open ? scheme.onPrimary : scheme.onSurface,
          fontSize: 12,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}

/// "Scadenza: 30/11/2026 • Adesioni: 42/50": labels in grey, values in bold.
class LabelledValues extends StatelessWidget {
  const LabelledValues({super.key, required this.values});

  /// Label and value of each item, separated by "•".
  final List<(String, String)> values;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle label = TextStyle(
      color: colors.textSecondary,
      fontSize: 14,
    );
    final TextStyle value = TextStyle(
      color: colors.textPrimary,
      fontSize: 14,
      fontWeight: FontWeight.w700,
    );
    return Text.rich(
      TextSpan(
        children: <InlineSpan>[
          for (int index = 0; index < values.length; index++) ...<InlineSpan>[
            if (index > 0) TextSpan(text: '  •  ', style: label),
            TextSpan(text: '${values[index].$1}: ', style: label),
            TextSpan(text: values[index].$2, style: value),
          ],
        ],
      ),
    );
  }
}

/// Clears the session after a 401 and opens the login page with [message],
/// as the "Profilo" page does. Without [userGui] (widget tests without a
/// login page) it does nothing, and the page shows the error.
Future<void> openLoginAfterExpiry(
  BuildContext context,
  UserGUI? userGui,
  String message,
) async {
  if (userGui == null) {
    return;
  }
  await userGui.logout();
  if (!context.mounted) {
    return;
  }
  showOutcome(context, message, isError: true);
  Navigator.of(context)
      .pushNamedAndRemoveUntil(Routes.login, (Route<dynamic> _) => false);
}
