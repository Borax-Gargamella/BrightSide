import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../citizen/citizen_gui.dart';
import '../coming_soon.dart';
import '../routes.dart';

/// "Profilo" section (UI spec, page 6).
///
/// With [userGui] it starts with the citizen's card: name and e-mail, and
/// the exit door at the top right that logs out (issue #12; no municipality
/// since issue #13). When the session has expired the card logs out and
/// opens the login page. With [citizenGui] too, the "Situazione economica"
/// card follows, with the ISEE band and "Aggiorna" (RF_GCI_3). Then the
/// "Modifica dati personali" row.
class ProfileView extends StatelessWidget {
  const ProfileView({super.key, this.userGui, this.citizenGui, this.onLogout});

  /// Reads the citizen's data; without it the cards are not shown.
  final UserGUI? userGui;

  /// Changes the ISEE band; without it the economic card is not shown.
  final CitizenGUI? citizenGui;

  /// Logs out and leaves the shell.
  final Future<void> Function()? onLogout;

  /// Title of the page in the app bar and label of the tab.
  static const String title = 'Profilo';

  /// Title of the row that opens the personal data.
  static const String editPersonalDataLabel = 'Modifica dati personali';

  /// Tooltip and accessibility label of the exit door.
  static const String logoutLabel = 'Esci';

  /// Key of the citizen's card.
  static const Key identityCardKey = ValueKey<String>('profile-identity-card');

  /// Key of the "Situazione economica" card.
  static const Key iseeCardKey = ValueKey<String>('profile-isee-card');

  /// Title of the economic card, prefix of the band and button label.
  static const String economicTitle = 'SITUAZIONE ECONOMICA';
  static const String bandPrefix = 'Fascia: ';
  static const String updateLabel = 'AGGIORNA';

  /// Title of the dialog that chooses the band, and the success message.
  static const String chooseBandTitle = 'Fascia ISEE';
  static const String bandUpdatedMessage = 'Fascia ISEE aggiornata';

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final UserGUI? gui = userGui;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        if (gui != null) ...<Widget>[
          _ProfileCards(
            userGui: gui,
            citizenGui: citizenGui,
            onLogout: onLogout,
          ),
        ],
        Card(
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: () => showComingSoon(context),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
              child: Row(
                children: <Widget>[
                  SizedBox.square(
                    dimension: 36,
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        color: colors.iconBox,
                        borderRadius: const BorderRadius.all(
                          Radius.circular(10),
                        ),
                      ),
                      child: Icon(
                        Icons.person_outline,
                        size: 18,
                        color: colors.accentIcon,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: <Widget>[
                        Text(
                          editPersonalDataLabel,
                          style: TextStyle(
                            color: colors.textPrimary,
                            fontSize: 14,
                            height: 18 / 14,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          'Nome, cognome, recapiti...',
                          style: TextStyle(
                            color: colors.textSecondary,
                            fontSize: 12,
                            height: 16 / 12,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Icon(Icons.chevron_right, size: 18, color: colors.muted),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}

/// Cards 1 and 2 of the UI spec, page 9, which share one `GET /api/user/me`.
///
/// Card 1: avatar, name and e-mail of the citizen. It is not a button; only
/// the exit door at the top right is. Card 2: the ISEE band (RF_GCI_3).
class _ProfileCards extends StatefulWidget {
  const _ProfileCards({required this.userGui, this.citizenGui, this.onLogout});

  final UserGUI userGui;
  final CitizenGUI? citizenGui;
  final Future<void> Function()? onLogout;

  @override
  State<_ProfileCards> createState() => _ProfileCardsState();
}

class _ProfileCardsState extends State<_ProfileCards> {
  late Future<UserProfile> _profile = _load();

  void _reload() {
    final Future<UserProfile> profile = _load();
    setState(() {
      _profile = profile;
    });
  }

  /// Reads the citizen. A 401 means that the token has expired (after
  /// `TOKEN_LIFETIME`) or was logged out: "Riprova" could never succeed, so
  /// the card clears the session and opens the login page with the message
  /// of the backend.
  Future<UserProfile> _load() async {
    try {
      return await widget.userGui.me();
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        await _backToLogin(error.message);
      }
      rethrow;
    }
  }

  Future<void> _backToLogin(String message) async {
    await widget.userGui.logout();
    if (!mounted) {
      return;
    }
    showOutcome(context, message, isError: true);
    Navigator.of(context).pushNamedAndRemoveUntil(Routes.login, (_) => false);
  }

  @override
  Widget build(BuildContext context) {
    final Future<void> Function()? onLogout = widget.onLogout;
    final CitizenGUI? citizenGui = widget.citizenGui;
    final Widget identity = Card(
      key: ProfileView.identityCardKey,
      child: Stack(
        children: <Widget>[
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 16, 56, 16),
            child: FutureBuilder<UserProfile>(
              future: _profile,
              builder:
                  (BuildContext context, AsyncSnapshot<UserProfile> snapshot) {
                    if (snapshot.hasError) {
                      final Object? error = snapshot.error;
                      return ErrorMessage(
                        message: error is ApiException
                            ? error.message
                            : ApiClient.systemErrorMessage,
                        onRetry: _reload,
                      );
                    }
                    final UserProfile? profile = snapshot.data;
                    if (profile == null) {
                      return const SizedBox(
                        height: 56,
                        child: LoadingIndicator(),
                      );
                    }
                    return _identity(context, profile);
                  },
            ),
          ),
          if (onLogout != null)
            Positioned(
              top: 4,
              right: 4,
              child: _LogoutDoor(onLogout: onLogout),
            ),
        ],
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: <Widget>[
        identity,
        const SizedBox(height: 12),
        if (citizenGui != null)
          FutureBuilder<UserProfile>(
            future: _profile,
            builder:
                (BuildContext context, AsyncSnapshot<UserProfile> snapshot) {
                  final UserProfile? profile = snapshot.data;
                  if (profile == null || snapshot.hasError) {
                    return const SizedBox.shrink();
                  }
                  return Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: _IseeCard(
                      key: ProfileView.iseeCardKey,
                      citizenGui: citizenGui,
                      initialBand: profile.iseeBand,
                      onSessionExpired: _backToLogin,
                    ),
                  );
                },
          ),
      ],
    );
  }

  Widget _identity(BuildContext context, UserProfile profile) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final ColorScheme scheme = Theme.of(context).colorScheme;
    final String? email = profile.email;
    return Row(
      children: <Widget>[
        SizedBox.square(
          dimension: 56,
          child: DecoratedBox(
            decoration: BoxDecoration(
              color: scheme.primary,
              shape: BoxShape.circle,
            ),
            child: Center(
              child: Text(
                profile.initials,
                style: TextStyle(
                  color: scheme.onPrimary,
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          ),
        ),
        const SizedBox(width: 14),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: <Widget>[
              Text(
                profile.fullName,
                style: TextStyle(
                  color: colors.textPrimary,
                  fontSize: 17,
                  height: 22 / 17,
                  fontWeight: FontWeight.w700,
                ),
              ),
              if (email != null) ...<Widget>[
                const SizedBox(height: 2),
                Text(
                  email,
                  style: TextStyle(color: colors.textSecondary, fontSize: 13),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}

/// Exit door at the top right of the citizen's card (RF_GU_4): it logs out,
/// with a progress indicator while waiting (RNF_US_1).
class _LogoutDoor extends StatefulWidget {
  const _LogoutDoor({required this.onLogout});

  final Future<void> Function() onLogout;

  @override
  State<_LogoutDoor> createState() => _LogoutDoorState();
}

class _LogoutDoorState extends State<_LogoutDoor> {
  bool _running = false;

  Future<void> _logout() async {
    setState(() => _running = true);
    try {
      await widget.onLogout();
    } finally {
      if (mounted) {
        setState(() => _running = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return IconButton(
      tooltip: ProfileView.logoutLabel,
      onPressed: _running ? null : _logout,
      color: BrightSideColors.of(context).accentIcon,
      icon: _running
          ? const SizedBox.square(
              dimension: 20,
              child: CircularProgressIndicator(strokeWidth: 2),
            )
          : const Icon(Icons.logout),
    );
  }
}

/// Card 2 of the UI spec, page 9: "Situazione economica" with the ISEE band
/// and "Aggiorna" (RF_GCI_3). The "ISEE valido" badge of the UI spec is not
/// shown: the backend does not keep when the ISEE expires.
///
/// A 401 on "Aggiorna" calls [onSessionExpired], like the identity card:
/// the session is cleared and the login page opens with the message.
class _IseeCard extends StatefulWidget {
  const _IseeCard({
    super.key,
    required this.citizenGui,
    required this.onSessionExpired,
    this.initialBand,
  });

  final CitizenGUI citizenGui;
  final Future<void> Function(String message) onSessionExpired;
  final String? initialBand;

  @override
  State<_IseeCard> createState() => _IseeCardState();
}

class _IseeCardState extends State<_IseeCard> {
  late String? _band = widget.initialBand;
  bool _saving = false;

  @override
  void didUpdateWidget(covariant _IseeCard oldWidget) {
    super.didUpdateWidget(oldWidget);
    // A new profile from the server replaces the band shown (PR #53 review).
    if (widget.initialBand != oldWidget.initialBand) {
      _band = widget.initialBand;
    }
  }

  Future<void> _update() async {
    final (String?,)? choice = await showDialog<(String?,)>(
      context: context,
      builder: (BuildContext context) => SimpleDialog(
        title: const Text(ProfileView.chooseBandTitle),
        children: <Widget>[
          for (final String? band in <String?>[...IseeBands.labels.keys, null])
            SimpleDialogOption(
              onPressed: () => Navigator.of(context).pop((band,)),
              child: Text(
                IseeBands.labelOf(band),
                style: band == _band
                    ? const TextStyle(fontWeight: FontWeight.w700)
                    : null,
              ),
            ),
        ],
      ),
    );
    if (choice == null || !mounted) {
      return;
    }
    setState(() => _saving = true);
    try {
      final String? saved = await widget.citizenGui.updateIseeBand(choice.$1);
      if (!mounted) {
        return;
      }
      setState(() => _band = saved);
      showOutcome(context, ProfileView.bandUpdatedMessage);
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        await widget.onSessionExpired(error.message);
      } else if (mounted) {
        showOutcome(context, error.message, isError: true);
      }
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final ColorScheme scheme = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(10, 14, 16, 14),
        child: Row(
          children: <Widget>[
            SizedBox.square(
              dimension: 7,
              child: DecoratedBox(
                decoration: BoxDecoration(
                  color: scheme.primary,
                  shape: BoxShape.circle,
                ),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    ProfileView.economicTitle,
                    style: TextStyle(
                      color: colors.textPrimary,
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${ProfileView.bandPrefix}${IseeBands.labelOf(_band)}',
                    style: TextStyle(color: scheme.primary, fontSize: 13),
                  ),
                ],
              ),
            ),
            OutlinedButton(
              onPressed: _saving ? null : _update,
              style: OutlinedButton.styleFrom(
                foregroundColor: scheme.primary,
                side: BorderSide(color: scheme.primary),
                shape: const StadiumBorder(),
                minimumSize: const Size(93, 28),
                padding: const EdgeInsets.symmetric(horizontal: 12),
                textStyle: const TextStyle(
                  fontSize: 10,
                  fontWeight: FontWeight.w700,
                ),
              ),
              child: _saving
                  ? const SizedBox.square(
                      dimension: 14,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text(ProfileView.updateLabel),
            ),
          ],
        ),
      ),
    );
  }
}
