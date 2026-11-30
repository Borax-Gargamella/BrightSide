import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'citizen_gui.dart';

/// "Crea il tuo account" page (RF_GCI_12; app UI spec, page 2).
///
/// Nome and Cognome side by side, then Email, Password and Conferma Password
/// with the eye button, and the Fascia ISEE as a list of the four bands plus
/// "Preferisco non indicarla" (issue #13, instead of the upload box of the
/// UI spec). There is no Comune: a citizen can have properties in several
/// municipalities (PMs, issue #13). Like the login it has no "Assistente"
/// button.
class RegistrationView extends StatefulWidget {
  /// Creates the page; [onRegistered] runs after the registration and
  /// [onLogin] when the citizen taps "Accedi": both go back to the login.
  const RegistrationView({
    required this.citizenGui,
    required this.onRegistered,
    required this.onLogin,
    super.key,
  });

  /// Sends the registration to the backend.
  final CitizenGUI citizenGui;

  /// Called after a successful registration.
  final VoidCallback onRegistered;

  /// Called by the "Accedi" link.
  final VoidCallback onLogin;

  /// Title of the page.
  static const String title = 'Crea il tuo account';

  /// Labels of the fields; the asterisk marks the required ones.
  static const String firstNameLabel = 'Nome';
  static const String lastNameLabel = 'Cognome';
  static const String emailLabel = 'Email';
  static const String passwordLabel = 'Password';
  static const String confirmPasswordLabel = 'Conferma Password';
  static const String iseeBandLabel = 'Fascia ISEE';

  /// Label of the button.
  static const String submitLabel = 'Registrati';

  /// Text before the login link, and the link.
  static const String haveAccountLabel = 'Hai già un account?';
  static const String loginLabel = 'Accedi';

  /// Messages.
  static const String successMessage = 'Registrazione completata';
  static const String requiredFieldMessage = 'Campo obbligatorio';
  static const String passwordsDifferMessage = 'Le password non coincidono';
  static const String showPasswordLabel = 'Mostra password';
  static const String hidePasswordLabel = 'Nascondi password';

  /// Keys of the fields and of the button, used by the tests.
  static const Key firstNameFieldKey = ValueKey<String>('registration-first');
  static const Key lastNameFieldKey = ValueKey<String>('registration-last');
  static const Key emailFieldKey = ValueKey<String>('registration-email');
  static const Key passwordFieldKey = ValueKey<String>('registration-password');
  static const Key confirmPasswordFieldKey = ValueKey<String>(
    'registration-confirm',
  );
  static const Key iseeBandFieldKey = ValueKey<String>('registration-isee');
  static const Key submitKey = ValueKey<String>('registration-submit');

  @override
  State<RegistrationView> createState() => _RegistrationViewState();
}

class _RegistrationViewState extends State<RegistrationView> {
  final TextEditingController _firstName = TextEditingController();
  final TextEditingController _lastName = TextEditingController();
  final TextEditingController _email = TextEditingController();
  final TextEditingController _password = TextEditingController();
  final TextEditingController _confirm = TextEditingController();
  String? _iseeBand;
  bool _passwordHidden = true;
  bool _loading = false;

  /// Errors under the fields, by JSON key of the API (`firstName`, ...), and
  /// `confirmPassword` for the check made on the device.
  Map<String, String> _errors = <String, String>{};

  @override
  void dispose() {
    for (final TextEditingController controller in <TextEditingController>[
      _firstName,
      _lastName,
      _email,
      _password,
      _confirm,
    ]) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _submit() async {
    final Map<String, String> errors = <String, String>{
      for (final (String key, TextEditingController field)
          in <(String, TextEditingController)>[
            ('firstName', _firstName),
            ('lastName', _lastName),
            ('email', _email),
            ('password', _password),
            ('confirmPassword', _confirm),
          ])
        if (field.text.trim().isEmpty)
          key: RegistrationView.requiredFieldMessage,
    };
    if (!errors.containsKey('confirmPassword') &&
        _confirm.text != _password.text) {
      errors['confirmPassword'] = RegistrationView.passwordsDifferMessage;
    }
    setState(() => _errors = errors);
    if (errors.isNotEmpty) {
      return;
    }

    setState(() => _loading = true);
    try {
      await widget.citizenGui.register(
        firstName: _firstName.text.trim(),
        lastName: _lastName.text.trim(),
        email: _email.text.trim(),
        password: _password.text,
        iseeBand: _iseeBand,
      );
      if (!mounted) {
        return;
      }
      showOutcome(context, RegistrationView.successMessage);
      widget.onRegistered();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      final Map<String, String> fields = fieldErrors(error);
      setState(() => _errors = fields);
      if (fields.isEmpty) {
        showOutcome(context, error.message, isError: true);
      }
    } finally {
      if (mounted) {
        setState(() => _loading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final ColorScheme scheme = Theme.of(context).colorScheme;
    final OutlineInputBorder border = OutlineInputBorder(
      borderRadius: const BorderRadius.all(Radius.circular(12)),
      borderSide: BorderSide(color: colors.muted),
    );
    InputDecoration decoration(String key, {Widget? suffix}) => InputDecoration(
      errorText: _errors[key],
      errorMaxLines: 2,
      suffixIcon: suffix,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      border: border,
      enabledBorder: border,
    );
    final TextStyle input = TextStyle(color: colors.textPrimary, fontSize: 15);

    Widget text(
      Key key,
      String label,
      String errorKey,
      TextEditingController controller, {
      bool password = false,
      TextInputType? keyboard,
    }) => _Field(
      label: label,
      required: true,
      child: TextField(
        key: key,
        controller: controller,
        enabled: !_loading,
        obscureText: password && _passwordHidden,
        keyboardType: keyboard,
        textInputAction: TextInputAction.next,
        style: input,
        decoration: decoration(
          errorKey,
          suffix: password ? _eyeButton(colors.accentIcon) : null,
        ),
      ),
    );

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(24, 32, 24, 24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: <Widget>[
                  Center(
                    child: Image.asset(
                      colors.logoAsset,
                      width: 110,
                      height: 113,
                      semanticLabel: 'BrightSide',
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    RegistrationView.title,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: colors.textPrimary,
                      fontSize: 22,
                      height: 28 / 22,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 24),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: <Widget>[
                      Expanded(
                        child: text(
                          RegistrationView.firstNameFieldKey,
                          RegistrationView.firstNameLabel,
                          'firstName',
                          _firstName,
                        ),
                      ),
                      const SizedBox(width: 16),
                      Expanded(
                        child: text(
                          RegistrationView.lastNameFieldKey,
                          RegistrationView.lastNameLabel,
                          'lastName',
                          _lastName,
                        ),
                      ),
                    ],
                  ),
                  text(
                    RegistrationView.emailFieldKey,
                    RegistrationView.emailLabel,
                    'email',
                    _email,
                    keyboard: TextInputType.emailAddress,
                  ),
                  text(
                    RegistrationView.passwordFieldKey,
                    RegistrationView.passwordLabel,
                    'password',
                    _password,
                    password: true,
                  ),
                  text(
                    RegistrationView.confirmPasswordFieldKey,
                    RegistrationView.confirmPasswordLabel,
                    'confirmPassword',
                    _confirm,
                    password: true,
                  ),
                  _Field(
                    label: RegistrationView.iseeBandLabel,
                    required: false,
                    child: DropdownButtonFormField<String?>(
                      key: RegistrationView.iseeBandFieldKey,
                      initialValue: _iseeBand,
                      isExpanded: true,
                      style: input,
                      decoration: decoration('iseeBand'),
                      onChanged: _loading
                          ? null
                          : (String? band) => setState(() => _iseeBand = band),
                      items: <DropdownMenuItem<String?>>[
                        const DropdownMenuItem<String?>(
                          child: Text(IseeBands.preferNotToSay),
                        ),
                        for (final MapEntry<String, String> band
                            in IseeBands.labels.entries)
                          DropdownMenuItem<String?>(
                            value: band.key,
                            child: Text(band.value),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 8),
                  FilledButton(
                    key: RegistrationView.submitKey,
                    onPressed: _loading ? null : _submit,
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
                    child: _loading
                        ? SizedBox.square(
                            dimension: 22,
                            child: CircularProgressIndicator(
                              strokeWidth: 2.5,
                              color: scheme.onPrimary,
                            ),
                          )
                        : const Text(RegistrationView.submitLabel),
                  ),
                  const SizedBox(height: 16),
                  Wrap(
                    alignment: WrapAlignment.center,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: <Widget>[
                      Text(
                        '${RegistrationView.haveAccountLabel}  ',
                        style: TextStyle(
                          color: colors.textPrimary,
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      InkWell(
                        onTap: _loading ? null : widget.onLogin,
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 4),
                          child: Text(
                            RegistrationView.loginLabel,
                            style: TextStyle(
                              color: scheme.primary,
                              fontSize: 13,
                              fontWeight: FontWeight.w600,
                              decoration: TextDecoration.underline,
                              decorationColor: scheme.primary,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _eyeButton(Color color) => IconButton(
    tooltip: _passwordHidden
        ? RegistrationView.showPasswordLabel
        : RegistrationView.hidePasswordLabel,
    onPressed: () => setState(() => _passwordHidden = !_passwordHidden),
    color: color,
    icon: Icon(
      _passwordHidden
          ? Icons.visibility_off_outlined
          : Icons.visibility_outlined,
    ),
  );
}

/// A label with an optional accent asterisk ("Nome *"), above its field.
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
