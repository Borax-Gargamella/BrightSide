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
/// card follows, with the ISEE band and "Aggiorna" (RF_GCI_3), and the rows
/// "Modifica dati personali" (RF_GCI_13) and "Cambia password" (RF_GCI_11):
/// each opens its form under the row, one at a time, filled in with
/// `GET /api/citizen/profile` when it opens (issue #49). Without both GUIs
/// only the "Modifica dati personali" row is shown, and it says "In arrivo".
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

  /// Title and subtitle of the row that opens the personal data.
  static const String editPersonalDataLabel = 'Modifica dati personali';
  static const String editPersonalDataSubtitle = 'Nome, cognome, recapiti...';

  /// Title and subtitle of the row that opens e-mail and password.
  static const String changePasswordLabel = 'Cambia password';
  static const String changePasswordSubtitle = 'Email e password di accesso';

  /// Labels of the fields of the two forms; the asterisk marks the required
  /// ones.
  static const String firstNameLabel = 'Nome';
  static const String lastNameLabel = 'Cognome';
  static const String emailLabel = 'Email';
  static const String currentPasswordLabel = 'Password attuale';
  static const String newPasswordLabel = 'Nuova password';
  static const String confirmPasswordLabel = 'Conferma nuova password';

  /// Help under the new password: the rule of the registration.
  static const String newPasswordHint =
      'Lascia vuoto per non cambiarla. Da 8 a 128 caratteri, con almeno una '
      'lettera e una cifra';

  /// Labels of the buttons of the forms.
  static const String saveLabel = 'Salva';
  static const String cancelLabel = 'Annulla';

  /// Messages of the checks made on the device and of the eye button.
  static const String requiredFieldMessage = 'Campo obbligatorio';
  static const String passwordsDifferMessage = 'Le password non coincidono';
  static const String showPasswordLabel = 'Mostra password';
  static const String hidePasswordLabel = 'Nascondi password';

  /// Keys of the rows, of the fields and of the buttons, used by the tests.
  static const Key personalDataRowKey = ValueKey<String>('profile-personal');
  static const Key credentialsRowKey = ValueKey<String>('profile-credentials');
  static const Key firstNameFieldKey = ValueKey<String>('profile-first');
  static const Key lastNameFieldKey = ValueKey<String>('profile-last');
  static const Key savePersonalDataKey = ValueKey<String>(
    'profile-personal-save',
  );
  static const Key emailFieldKey = ValueKey<String>('profile-email');
  static const Key currentPasswordFieldKey = ValueKey<String>(
    'profile-current-password',
  );
  static const Key newPasswordFieldKey = ValueKey<String>(
    'profile-new-password',
  );
  static const Key confirmPasswordFieldKey = ValueKey<String>(
    'profile-confirm-password',
  );
  static const Key saveCredentialsKey = ValueKey<String>(
    'profile-credentials-save',
  );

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
        if (gui == null || citizenGui == null)
          _SettingsRow(
            icon: Icons.person_outline,
            title: editPersonalDataLabel,
            subtitle: editPersonalDataSubtitle,
            onTap: () => showComingSoon(context),
          ),
      ],
    );
  }
}

/// Cards 1 and 2 of the UI spec, page 9, which share one `GET /api/user/me`.
///
/// Card 1: avatar, name and e-mail of the citizen. It is not a button; only
/// the exit door at the top right is. Card 2: the ISEE band (RF_GCI_3).
/// With [citizenGui], the rows "Modifica dati personali" and "Cambia
/// password" follow: a saved form closes and the cards are read again
/// (issue #49).
class _ProfileCards extends StatefulWidget {
  const _ProfileCards({required this.userGui, this.citizenGui, this.onLogout});

  final UserGUI userGui;
  final CitizenGUI? citizenGui;
  final Future<void> Function()? onLogout;

  @override
  State<_ProfileCards> createState() => _ProfileCardsState();
}

/// The form open under its row; at most one at a time.
enum _OpenForm { none, personalData, credentials }

class _ProfileCardsState extends State<_ProfileCards> {
  late Future<UserProfile> _profile = _load();
  _OpenForm _open = _OpenForm.none;

  void _toggle(_OpenForm form) {
    setState(() => _open = _open == form ? _OpenForm.none : form);
  }

  /// Shows the message of the backend, closes the form and reads the cards
  /// again, so that they show the saved data.
  void _saved(String message) {
    showOutcome(context, message);
    setState(() => _open = _OpenForm.none);
    _reload();
  }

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
        if (citizenGui != null) ...<Widget>[
          _SettingsRow(
            key: ProfileView.personalDataRowKey,
            icon: Icons.person_outline,
            title: ProfileView.editPersonalDataLabel,
            subtitle: ProfileView.editPersonalDataSubtitle,
            open: _open == _OpenForm.personalData,
            onTap: () => _toggle(_OpenForm.personalData),
            child: _open == _OpenForm.personalData
                ? _ProfileLoader(
                    citizenGui: citizenGui,
                    onSessionExpired: _backToLogin,
                    builder: (CitizenProfile profile) => _PersonalDataForm(
                      citizenGui: citizenGui,
                      profile: profile,
                      onSaved: _saved,
                      onCancel: () => _toggle(_OpenForm.personalData),
                      onSessionExpired: _backToLogin,
                    ),
                  )
                : null,
          ),
          const SizedBox(height: 12),
          _SettingsRow(
            key: ProfileView.credentialsRowKey,
            icon: Icons.lock_outline,
            title: ProfileView.changePasswordLabel,
            subtitle: ProfileView.changePasswordSubtitle,
            open: _open == _OpenForm.credentials,
            onTap: () => _toggle(_OpenForm.credentials),
            child: _open == _OpenForm.credentials
                ? _ProfileLoader(
                    citizenGui: citizenGui,
                    onSessionExpired: _backToLogin,
                    builder: (CitizenProfile profile) => _CredentialsForm(
                      citizenGui: citizenGui,
                      profile: profile,
                      onSaved: _saved,
                      onCancel: () => _toggle(_OpenForm.credentials),
                      onSessionExpired: _backToLogin,
                    ),
                  )
                : null,
          ),
        ],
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

/// A row of the profile, in its own card: icon, title, subtitle and chevron.
///
/// With [child] (an open form, issue #49) the form is shown in the same card,
/// under the row, and the chevron points down.
class _SettingsRow extends StatelessWidget {
  const _SettingsRow({
    super.key,
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
    this.open = false,
    this.child,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
  final bool open;
  final Widget? child;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final Widget row = InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        child: Row(
          children: <Widget>[
            SizedBox.square(
              dimension: 36,
              child: DecoratedBox(
                decoration: BoxDecoration(
                  color: colors.iconBox,
                  borderRadius: const BorderRadius.all(Radius.circular(10)),
                ),
                child: Icon(icon, size: 18, color: colors.accentIcon),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    title,
                    style: TextStyle(
                      color: colors.textPrimary,
                      fontSize: 14,
                      height: 18 / 14,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    subtitle,
                    style: TextStyle(
                      color: colors.textSecondary,
                      fontSize: 12,
                      height: 16 / 12,
                    ),
                  ),
                ],
              ),
            ),
            Icon(
              open ? Icons.expand_more : Icons.chevron_right,
              size: 18,
              color: colors.muted,
            ),
          ],
        ),
      ),
    );
    final Widget? form = child;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: form == null
          ? row
          : Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: <Widget>[
                row,
                const Divider(height: 1),
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 16, 16, 16),
                  child: form,
                ),
              ],
            ),
    );
  }
}

/// Reads `GET /api/citizen/profile` when a form opens, with the loading
/// indicator and the error with "Riprova" (RNF_US_1), then builds the form
/// with the profile. A 401 calls [onSessionExpired].
class _ProfileLoader extends StatefulWidget {
  const _ProfileLoader({
    required this.citizenGui,
    required this.onSessionExpired,
    required this.builder,
  });

  final CitizenGUI citizenGui;
  final Future<void> Function(String message) onSessionExpired;
  final Widget Function(CitizenProfile profile) builder;

  @override
  State<_ProfileLoader> createState() => _ProfileLoaderState();
}

class _ProfileLoaderState extends State<_ProfileLoader> {
  CitizenProfile? _profile;
  String? _error;

  @override
  void initState() {
    super.initState();
    _fetch();
  }

  void _retry() {
    setState(() => _error = null);
    _fetch();
  }

  Future<void> _fetch() async {
    try {
      final CitizenProfile profile = await widget.citizenGui.getProfile();
      if (mounted) {
        setState(() => _profile = profile);
      }
    } on ApiException catch (error) {
      if (error.code == ApiClient.unauthorizedCode) {
        await widget.onSessionExpired(error.message);
      } else if (mounted) {
        setState(() => _error = error.message);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final String? error = _error;
    if (error != null) {
      return ErrorMessage(message: error, onRetry: _retry);
    }
    final CitizenProfile? profile = _profile;
    if (profile == null) {
      return const SizedBox(height: 96, child: LoadingIndicator());
    }
    return widget.builder(profile);
  }
}

/// Form of "Modifica dati personali": first and last name (RF_GCI_13).
///
/// Both are required: an empty one is marked on the device and nothing is
/// sent. While saving the fields are disabled and the button shows the
/// progress (RNF_US_1). The errors of the backend go under their fields, or
/// in a message; the typed names are kept.
class _PersonalDataForm extends StatefulWidget {
  const _PersonalDataForm({
    required this.citizenGui,
    required this.profile,
    required this.onSaved,
    required this.onCancel,
    required this.onSessionExpired,
  });

  final CitizenGUI citizenGui;
  final CitizenProfile profile;
  final void Function(String message) onSaved;
  final VoidCallback onCancel;
  final Future<void> Function(String message) onSessionExpired;

  @override
  State<_PersonalDataForm> createState() => _PersonalDataFormState();
}

class _PersonalDataFormState extends State<_PersonalDataForm> {
  late final TextEditingController _firstName = TextEditingController(
    text: widget.profile.firstName,
  );
  late final TextEditingController _lastName = TextEditingController(
    text: widget.profile.lastName,
  );
  bool _saving = false;

  /// Errors under the fields, by JSON key of the API.
  Map<String, String> _errors = <String, String>{};

  @override
  void dispose() {
    _firstName.dispose();
    _lastName.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final Map<String, String> errors = <String, String>{
      if (_firstName.text.trim().isEmpty)
        'firstName': ProfileView.requiredFieldMessage,
      if (_lastName.text.trim().isEmpty)
        'lastName': ProfileView.requiredFieldMessage,
    };
    setState(() => _errors = errors);
    if (errors.isNotEmpty) {
      return;
    }
    setState(() => _saving = true);
    try {
      final String message = await widget.citizenGui.updateProfile(
        firstName: _firstName.text.trim(),
        lastName: _lastName.text.trim(),
      );
      if (mounted) {
        widget.onSaved(message);
      }
    } on ApiException catch (error) {
      await _failed(error);
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  Future<void> _failed(ApiException error) async {
    if (error.code == ApiClient.unauthorizedCode) {
      await widget.onSessionExpired(error.message);
      return;
    }
    if (!mounted) {
      return;
    }
    final Map<String, String> fields = fieldErrors(error);
    setState(() => _errors = fields);
    if (fields.isEmpty) {
      showOutcome(context, error.message, isError: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: <Widget>[
        _Field(
          label: ProfileView.firstNameLabel,
          required: true,
          child: _textField(
            context,
            key: ProfileView.firstNameFieldKey,
            controller: _firstName,
            enabled: !_saving,
            error: _errors['firstName'],
          ),
        ),
        _Field(
          label: ProfileView.lastNameLabel,
          required: true,
          child: _textField(
            context,
            key: ProfileView.lastNameFieldKey,
            controller: _lastName,
            enabled: !_saving,
            error: _errors['lastName'],
          ),
        ),
        _FormButtons(
          saveKey: ProfileView.savePersonalDataKey,
          saving: _saving,
          onSave: _save,
          onCancel: widget.onCancel,
        ),
      ],
    );
  }
}

/// Form of "Cambia password": e-mail, current password, new password and its
/// confirmation (RF_GCI_11).
///
/// The e-mail is filled in with the current one and the current password is
/// always required. The new password may stay empty to change only the
/// e-mail; when typed, the confirmation must match. The errors of the
/// backend (wrong current password, weak new password, e-mail already
/// registered) go under their fields; the typed values are kept.
class _CredentialsForm extends StatefulWidget {
  const _CredentialsForm({
    required this.citizenGui,
    required this.profile,
    required this.onSaved,
    required this.onCancel,
    required this.onSessionExpired,
  });

  final CitizenGUI citizenGui;
  final CitizenProfile profile;
  final void Function(String message) onSaved;
  final VoidCallback onCancel;
  final Future<void> Function(String message) onSessionExpired;

  @override
  State<_CredentialsForm> createState() => _CredentialsFormState();
}

class _CredentialsFormState extends State<_CredentialsForm> {
  late final TextEditingController _email = TextEditingController(
    text: widget.profile.email,
  );
  final TextEditingController _current = TextEditingController();
  final TextEditingController _newPassword = TextEditingController();
  final TextEditingController _confirm = TextEditingController();
  bool _passwordHidden = true;
  bool _saving = false;

  /// Errors under the fields, by JSON key of the API, and `confirmPassword`
  /// for the check made on the device.
  Map<String, String> _errors = <String, String>{};

  @override
  void dispose() {
    for (final TextEditingController controller in <TextEditingController>[
      _email,
      _current,
      _newPassword,
      _confirm,
    ]) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _save() async {
    final Map<String, String> errors = <String, String>{
      if (_email.text.trim().isEmpty)
        'newEmail': ProfileView.requiredFieldMessage,
      if (_current.text.trim().isEmpty)
        'currentPassword': ProfileView.requiredFieldMessage,
      if (_confirm.text != _newPassword.text)
        'confirmPassword': ProfileView.passwordsDifferMessage,
    };
    setState(() => _errors = errors);
    if (errors.isNotEmpty) {
      return;
    }
    setState(() => _saving = true);
    try {
      final String message = await widget.citizenGui.updateCredentials(
        currentPassword: _current.text,
        newPassword: _newPassword.text.isEmpty ? null : _newPassword.text,
        newEmail: _email.text.trim(),
      );
      if (!mounted) {
        return;
      }
      for (final TextEditingController controller in <TextEditingController>[
        _current,
        _newPassword,
        _confirm,
      ]) {
        controller.clear();
      }
      widget.onSaved(message);
    } on ApiException catch (error) {
      await _failed(error);
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  Future<void> _failed(ApiException error) async {
    if (error.code == ApiClient.unauthorizedCode) {
      await widget.onSessionExpired(error.message);
      return;
    }
    if (!mounted) {
      return;
    }
    final Map<String, String> fields = fieldErrors(error);
    setState(() => _errors = fields);
    if (fields.isEmpty) {
      showOutcome(context, error.message, isError: true);
    }
  }

  Widget _eyeButton(Color color) => IconButton(
    tooltip: _passwordHidden
        ? ProfileView.showPasswordLabel
        : ProfileView.hidePasswordLabel,
    onPressed: () => setState(() => _passwordHidden = !_passwordHidden),
    color: color,
    icon: Icon(
      _passwordHidden
          ? Icons.visibility_off_outlined
          : Icons.visibility_outlined,
    ),
  );

  @override
  Widget build(BuildContext context) {
    final Color eye = BrightSideColors.of(context).accentIcon;
    Widget password(
      Key key,
      String label,
      String errorKey,
      TextEditingController controller, {
      required bool required,
      String? hint,
    }) => _Field(
      label: label,
      required: required,
      child: _textField(
        context,
        key: key,
        controller: controller,
        enabled: !_saving,
        error: _errors[errorKey],
        obscure: _passwordHidden,
        hint: hint,
        suffix: _eyeButton(eye),
      ),
    );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: <Widget>[
        _Field(
          label: ProfileView.emailLabel,
          required: true,
          child: _textField(
            context,
            key: ProfileView.emailFieldKey,
            controller: _email,
            enabled: !_saving,
            error: _errors['newEmail'],
            keyboard: TextInputType.emailAddress,
          ),
        ),
        password(
          ProfileView.currentPasswordFieldKey,
          ProfileView.currentPasswordLabel,
          'currentPassword',
          _current,
          required: true,
        ),
        password(
          ProfileView.newPasswordFieldKey,
          ProfileView.newPasswordLabel,
          'newPassword',
          _newPassword,
          required: false,
          hint: ProfileView.newPasswordHint,
        ),
        password(
          ProfileView.confirmPasswordFieldKey,
          ProfileView.confirmPasswordLabel,
          'confirmPassword',
          _confirm,
          required: false,
        ),
        _FormButtons(
          saveKey: ProfileView.saveCredentialsKey,
          saving: _saving,
          onSave: _save,
          onCancel: widget.onCancel,
        ),
      ],
    );
  }
}

/// A text field of the profile forms, styled as in `RegistrationView`.
Widget _textField(
  BuildContext context, {
  required Key key,
  required TextEditingController controller,
  required bool enabled,
  String? error,
  bool obscure = false,
  String? hint,
  Widget? suffix,
  TextInputType? keyboard,
}) {
  final BrightSideColors colors = BrightSideColors.of(context);
  final OutlineInputBorder border = OutlineInputBorder(
    borderRadius: const BorderRadius.all(Radius.circular(12)),
    borderSide: BorderSide(color: colors.muted),
  );
  return TextField(
    key: key,
    controller: controller,
    enabled: enabled,
    obscureText: obscure,
    keyboardType: keyboard,
    textInputAction: TextInputAction.next,
    style: TextStyle(color: colors.textPrimary, fontSize: 15),
    decoration: InputDecoration(
      errorText: error,
      errorMaxLines: 2,
      helperText: hint,
      helperMaxLines: 2,
      suffixIcon: suffix,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      border: border,
      enabledBorder: border,
    ),
  );
}

/// "Salva", with the progress while saving (RNF_US_1), and "Annulla".
class _FormButtons extends StatelessWidget {
  const _FormButtons({
    required this.saveKey,
    required this.saving,
    required this.onSave,
    required this.onCancel,
  });

  final Key saveKey;
  final bool saving;
  final VoidCallback onSave;
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    final ColorScheme scheme = Theme.of(context).colorScheme;
    return Row(
      children: <Widget>[
        Expanded(
          child: OutlinedButton(
            onPressed: saving ? null : onCancel,
            style: OutlinedButton.styleFrom(
              minimumSize: const Size.fromHeight(48),
              shape: const RoundedRectangleBorder(
                borderRadius: BorderRadius.all(Radius.circular(12)),
              ),
            ),
            child: const Text(ProfileView.cancelLabel),
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: FilledButton(
            key: saveKey,
            onPressed: saving ? null : onSave,
            style: FilledButton.styleFrom(
              backgroundColor: scheme.primary,
              foregroundColor: scheme.onPrimary,
              disabledBackgroundColor: scheme.primary,
              minimumSize: const Size.fromHeight(48),
              shape: const RoundedRectangleBorder(
                borderRadius: BorderRadius.all(Radius.circular(12)),
              ),
              textStyle: const TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.w600,
              ),
            ),
            child: saving
                ? SizedBox.square(
                    dimension: 22,
                    child: CircularProgressIndicator(
                      strokeWidth: 2.5,
                      color: scheme.onPrimary,
                    ),
                  )
                : const Text(ProfileView.saveLabel),
          ),
        ),
      ],
    );
  }
}

/// A label with an optional accent asterisk ("Nome *"), above its field, as
/// in `RegistrationView`.
class _Field extends StatelessWidget {
  const _Field({
    required this.label,
    required this.required,
    required this.child,
  });

  final String label;
  final bool required;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle style = TextStyle(
      color: colors.textPrimary,
      fontSize: 13,
      height: 16 / 13,
      fontWeight: FontWeight.w600,
    );
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          Padding(
            padding: const EdgeInsets.only(left: 7, bottom: 6),
            child: Text.rich(
              TextSpan(
                text: label,
                style: style,
                children: <InlineSpan>[
                  if (required)
                    TextSpan(
                      text: ' *',
                      style: style.copyWith(
                        color: Theme.of(context).colorScheme.primary,
                      ),
                    ),
                ],
              ),
            ),
          ),
          child,
        ],
      ),
    );
  }
}
