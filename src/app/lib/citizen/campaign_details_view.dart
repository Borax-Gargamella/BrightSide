import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../assistant/assistant_access_button.dart';
import 'campaigns_view.dart';
import 'citizen_gui.dart';
import 'enrollment_view.dart';

/// Details of a campaign of the citizen's municipalities: dates, threshold,
/// packages and "Aderisci" (RF_GCI_4; UI spec, page 15).
///
/// It reads the campaign again with `getCampaign`, so that the status and
/// the enrollments are up to date; meanwhile it shows [campaign], the one of
/// the list. "Aderisci" opens [EnrollmentView] and is shown only while the
/// campaign is open.
class CampaignDetailsView extends StatefulWidget {
  const CampaignDetailsView({
    super.key,
    required this.citizenGui,
    required this.campaign,
    this.userGui,
    this.onOpenMyProperties,
  });

  /// Label of the link back to the list.
  static const String backLabel = 'Elenco Campagne';

  /// Label of the button that opens the enrollment.
  static const String joinLabel = 'Aderisci';

  /// Text instead of "Aderisci" for a campaign that has closed.
  static const String closedMessage =
      'La campagna è chiusa: non è più possibile aderire.';

  /// Reads the campaign and joins it.
  final CitizenGUI citizenGui;

  /// The campaign chosen in the list.
  final CitizenCampaign campaign;

  /// Clears the session when the token has expired (401).
  final UserGUI? userGui;

  /// Opens the "Immobili" tab, for the citizen without an energy sheet.
  final VoidCallback? onOpenMyProperties;

  @override
  State<CampaignDetailsView> createState() => _CampaignDetailsViewState();
}

class _CampaignDetailsViewState extends State<CampaignDetailsView> {
  late CitizenCampaign _campaign = widget.campaign;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final CitizenCampaign campaign = await widget.citizenGui.getCampaign(
        widget.campaign.id,
      );
      if (mounted) {
        setState(() {
          _campaign = campaign;
          _loading = false;
        });
      }
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode && mounted) {
        await openLoginAfterExpiry(context, widget.userGui, error.message);
      }
      if (mounted) {
        setState(() {
          _error = error.message;
          _loading = false;
        });
      }
    }
  }

  Future<void> _join() async {
    await Navigator.of(context).push<void>(
      MaterialPageRoute<void>(
        builder: (BuildContext context) => EnrollmentView(
          citizenGui: widget.citizenGui,
          campaign: _campaign,
          userGui: widget.userGui,
          onOpenMyProperties: widget.onOpenMyProperties,
        ),
      ),
    );
    if (mounted) {
      await _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final String? error = _error;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text(CampaignsView.detailsTitle),
      ),
      floatingActionButton: const AssistantAccessButton(),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
        children: <Widget>[
          BackLink(
            label: CampaignDetailsView.backLabel,
            onTap: () => Navigator.of(context).pop(),
          ),
          if (error != null)
            Padding(
              padding: const EdgeInsets.only(top: 40),
              child: ErrorMessage(message: error, onRetry: _load),
            )
          else ...<Widget>[
            _CampaignHeader(campaign: _campaign),
            const SizedBox(height: 12),
            _Packages(campaign: _campaign),
            const SizedBox(height: 20),
            if (_loading)
              const LoadingIndicator()
            else if (_campaign.isOpen)
              Center(
                child: FilledButton(
                  onPressed: _join,
                  child: const Text(CampaignDetailsView.joinLabel),
                ),
              )
            else
              Text(
                CampaignDetailsView.closedMessage,
                textAlign: TextAlign.center,
                style: TextStyle(
                  color: BrightSideColors.of(context).textSecondary,
                  fontSize: 14,
                ),
              ),
          ],
        ],
      ),
    );
  }
}

/// "← Elenco Campagne": the link back of the UI spec (page 15).
class BackLink extends StatelessWidget {
  const BackLink({super.key, required this.label, required this.onTap});

  /// Text after the arrow.
  final String label;

  /// Called when the link is tapped.
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: Alignment.centerLeft,
      child: TextButton.icon(
        onPressed: onTap,
        icon: const Icon(Icons.arrow_back),
        label: Text(label),
      ),
    );
  }
}

/// Name, municipality, dates and enrollments of the campaign.
class _CampaignHeader extends StatelessWidget {
  const _CampaignHeader({required this.campaign});

  final CitizenCampaign campaign;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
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
                      fontSize: 20,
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
            const SizedBox(height: 10),
            LabelledValues(
              values: <(String, String)>[
                ('Apertura', formatDate(campaign.openingDate)),
                ('Scadenza', formatDate(campaign.closingDate)),
              ],
            ),
            const SizedBox(height: 4),
            LabelledValues(
              values: <(String, String)>[
                ('Adesioni', campaign.enrollmentsLabel),
                ('Soglia minima', '${campaign.minEnrollments}'),
              ],
            ),
            const SizedBox(height: 10),
            ClipRRect(
              borderRadius: const BorderRadius.all(Radius.circular(4)),
              child: LinearProgressIndicator(
                value: campaign.minEnrollments == 0
                    ? 1
                    : (campaign.enrollmentCount / campaign.minEnrollments)
                          .clamp(0, 1)
                          .toDouble(),
                minHeight: 6,
                semanticsLabel:
                    'Adesioni raggiunte: ${campaign.enrollmentCount} su '
                    '${campaign.minEnrollments}',
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// The packages the campaign admits, with their description.
class _Packages extends StatelessWidget {
  const _Packages({required this.campaign});

  final CitizenCampaign campaign;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Text(
              'Pacchetti ammessi',
              style: TextStyle(
                color: colors.textPrimary,
                fontSize: 15,
                fontWeight: FontWeight.w700,
              ),
            ),
            for (final CampaignPackage package
                in campaign.packages) ...<Widget>[
              const SizedBox(height: 10),
              Text(
                package.name,
                style: TextStyle(
                  color: colors.textPrimary,
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                ),
              ),
              Text(
                package.description,
                style: TextStyle(color: colors.textSecondary, fontSize: 13),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
