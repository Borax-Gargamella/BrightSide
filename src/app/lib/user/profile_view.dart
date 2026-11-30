import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../coming_soon.dart';
import '../routes.dart';

/// "Profilo" section (UI spec, page 6).
///
/// With [userGui] it starts with the citizen's card: name, e-mail and
/// municipality, and the exit door at the top right that logs out (issue
/// #12). When the session has expired the card logs out and opens the login
/// page. Then the "Modifica dati personali" row. The economic situation
/// arrives later.
class ProfileView extends StatelessWidget {
  const ProfileView({super.key, this.userGui, this.onLogout});

  /// Reads the citizen's data; without it the card is not shown.
  final UserGUI? userGui;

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

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final UserGUI? gui = userGui;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
      children: <Widget>[
        if (gui != null) ...<Widget>[
          _IdentityCard(key: identityCardKey, userGui: gui, onLogout: onLogout),
          const SizedBox(height: 12),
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

/// Card 1 of the UI spec, page 6: avatar, name, e-mail and municipality of the
/// citizen. It is not a button; only the exit door at the top right is.
class _IdentityCard extends StatefulWidget {
  const _IdentityCard({super.key, required this.userGui, this.onLogout});

  final UserGUI userGui;
  final Future<void> Function()? onLogout;

  @override
  State<_IdentityCard> createState() => _IdentityCardState();
}

class _IdentityCardState extends State<_IdentityCard> {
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
    return Card(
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
  }

  Widget _identity(BuildContext context, UserProfile profile) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final ColorScheme scheme = Theme.of(context).colorScheme;
    final String? municipality = profile.municipalityLabel;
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
              if (municipality != null) ...<Widget>[
                const SizedBox(height: 4),
                Text.rich(
                  TextSpan(
                    text: 'Comune: ',
                    style: TextStyle(color: colors.textSecondary, fontSize: 13),
                    children: <InlineSpan>[
                      TextSpan(
                        text: municipality,
                        style: TextStyle(
                          color: colors.textPrimary,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ],
                  ),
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
