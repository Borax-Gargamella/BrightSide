/// Login page of the app and of the web app (RF_GU_1).
library;

import 'package:material_ui/material_ui.dart';

import '../api/api_client.dart';
import '../api/api_exception.dart';
import '../theme/brightside_theme.dart';
import '../widgets/show_outcome.dart';
import 'user_gui.dart';

/// Page "Accedi al tuo account": e-mail, password and the "Accedi" button.
///
/// Narrower than [wideLayoutMinWidth] it follows the app's UI spec (page 1,
/// updated by the PMs on 30/11/2026), wider it follows the web app's (page
/// 1). Both use the colours of the app, light or dark as the system (issue
/// #12). Both have the labels above the fields, "Password dimenticata?" under
/// the password on the right, and the eye button that shows the password.
/// The page has no "Assistente" button: it appears after the login.
class LoginView extends StatefulWidget {
  /// Creates the page.
  ///
  /// [allowedRoles] are the `Role` names that may use this application,
  /// [onLogin] opens the first page after a successful login, and
  /// [onRegister] opens the registration (issue #13).
  const LoginView({
    required this.allowedRoles,
    required this.userGui,
    required this.onLogin,
    this.onRegister,
    super.key,
  });

  /// Role names (`CITIZEN`, `MUNICIPALITY`, ...) allowed in this application.
  final Set<String> allowedRoles;

  /// Sends the login to the backend and saves the session.
  final UserGUI userGui;

  /// Called after a successful login of an allowed role.
  final VoidCallback onLogin;

  /// Called by the "Registrati" link; when null the link shows "In arrivo",
  /// as in the web app, where only the citizens register (app).
  final VoidCallback? onRegister;

  /// Width from which the web layout is used.
  static const double wideLayoutMinWidth = 900;

  /// Title of the page.
  static const title = 'Accedi al tuo account';

  /// Label of the e-mail field.
  static const emailLabel = 'Email';

  /// Label of the password field.
  static const passwordLabel = 'Password';

  /// Label of the login button.
  static const submitLabel = 'Accedi';

  /// Link to the password recovery, not available yet.
  static const forgotPasswordLabel = 'Password dimenticata?';

  /// Text before the registration link.
  static const noAccountLabel = 'Non hai un account?';

  /// Link to the registration ([onRegister]).
  static const registerLabel = 'Registrati';

  /// Error under an empty field.
  static const requiredFieldMessage = 'Campo obbligatorio';

  /// Error for an account whose role cannot use this application.
  static const roleNotAllowedMessage =
      'Questo account non può accedere a questa applicazione';

  /// Message of the links whose feature is not ready yet (`RNF_US_1`).
  static const comingSoonMessage = 'In arrivo';

  /// Tooltip of the eye button while the password is hidden.
  static const showPasswordLabel = 'Mostra password';

  /// Tooltip of the eye button while the password is visible.
  static const hidePasswordLabel = 'Nascondi password';

  /// Key of the e-mail field.
  static const emailFieldKey = ValueKey<String>('login-email');

  /// Key of the password field.
  static const passwordFieldKey = ValueKey<String>('login-password');

  /// Key of the login button.
  static const submitKey = ValueKey<String>('login-submit');

  @override
  State<LoginView> createState() => _LoginViewState();
}

class _LoginViewState extends State<LoginView> {
  final TextEditingController _email = TextEditingController();
  final TextEditingController _password = TextEditingController();
  bool _loading = false;
  bool _passwordHidden = true;
  String? _emailError;
  String? _passwordError;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final String email = _email.text.trim();
    final String password = _password.text;
    setState(() {
      _error = null;
      _emailError = email.isEmpty ? LoginView.requiredFieldMessage : null;
      _passwordError = password.isEmpty ? LoginView.requiredFieldMessage : null;
    });
    if (_emailError != null || _passwordError != null) {
      return;
    }

    setState(() => _loading = true);
    try {
      final String role = await widget.userGui.login(email, password);
      if (!widget.allowedRoles.contains(role)) {
        await widget.userGui.logout();
        _showError(LoginView.roleNotAllowedMessage);
        return;
      }
      if (mounted) {
        setState(() => _loading = false);
      }
      widget.onLogin();
    } on ApiException catch (error) {
      _showError(
        error.message,
        email: error.fields.contains('username'),
        password: error.fields.contains('password'),
      );
    } catch (_) {
      // Any other failure, such as the device storage while saving the
      // session: the page must not stay on the spinner (RNF_US_1).
      _showError(ApiClient.systemErrorMessage);
    }
  }

  void _showError(String message, {bool email = false, bool password = false}) {
    if (!mounted) {
      return;
    }
    setState(() {
      _loading = false;
      _error = message;
      _emailError = email ? message : null;
      _passwordError = password ? message : null;
    });
  }

  void _comingSoon() => showOutcome(context, LoginView.comingSoonMessage);

  @override
  Widget build(BuildContext context) {
    return Theme(
      data: brightSideThemeFor(MediaQuery.platformBrightnessOf(context)),
      child: Builder(
        builder: (BuildContext context) => Scaffold(
          body: SafeArea(
            child: LayoutBuilder(
              builder: (BuildContext context, BoxConstraints constraints) =>
                  constraints.maxWidth >= LoginView.wideLayoutMinWidth
                  ? _wide(context)
                  : _narrow(context),
            ),
          ),
        ),
      ),
    );
  }

  /// App UI spec, page 1: logo on top, labels above the fields.
  Widget _narrow(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final OutlineInputBorder border = OutlineInputBorder(
      borderRadius: const BorderRadius.all(Radius.circular(10)),
      borderSide: BorderSide(color: colors.muted),
    );
    final TextStyle label = TextStyle(
      color: colors.textPrimary,
      fontSize: 14,
      height: 18 / 14,
      fontWeight: FontWeight.w600,
    );
    InputDecoration decoration(String? error, {Widget? suffix}) =>
        InputDecoration(
          errorText: error,
          suffixIcon: suffix,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 14,
          ),
          border: border,
          enabledBorder: border,
        );
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(24, 72, 24, 32),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          Center(child: _logo(context, 150)),
          const SizedBox(height: 24),
          Text(
            LoginView.title,
            textAlign: TextAlign.center,
            style: TextStyle(
              color: colors.textPrimary,
              fontSize: 26,
              height: 32 / 26,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 32),
          Padding(
            padding: const EdgeInsets.only(left: 4),
            child: Text(LoginView.emailLabel, style: label),
          ),
          const SizedBox(height: 6),
          TextField(
            key: LoginView.emailFieldKey,
            controller: _email,
            enabled: !_loading,
            keyboardType: TextInputType.emailAddress,
            autofillHints: const <String>[AutofillHints.email],
            textInputAction: TextInputAction.next,
            style: TextStyle(color: colors.textPrimary, fontSize: 15),
            decoration: decoration(_emailError),
          ),
          const SizedBox(height: 16),
          Padding(
            padding: const EdgeInsets.only(left: 4),
            child: Text(LoginView.passwordLabel, style: label),
          ),
          const SizedBox(height: 6),
          TextField(
            key: LoginView.passwordFieldKey,
            controller: _password,
            enabled: !_loading,
            obscureText: _passwordHidden,
            autofillHints: const <String>[AutofillHints.password],
            onSubmitted: (_) => _submit(),
            style: TextStyle(color: colors.textPrimary, fontSize: 15),
            decoration: decoration(
              _passwordError,
              suffix: _eyeButton(colors.textSecondary, size: 22),
            ),
          ),
          const SizedBox(height: 8),
          Align(
            alignment: Alignment.centerRight,
            child: _link(
              LoginView.forgotPasswordLabel,
              TextStyle(
                color: colors.textSecondary,
                fontSize: 14,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
          ..._errorMessage(context),
          const SizedBox(height: 24),
          _submitButton(context, height: 48, radius: 10, fontSize: 16),
          const SizedBox(height: 24),
          _registerRow(
            TextStyle(color: colors.textSecondary, fontSize: 14),
            TextStyle(
              color: colors.textPrimary,
              fontSize: 14,
              fontWeight: FontWeight.w700,
            ),
            gap: ' ',
          ),
        ],
      ),
    );
  }

  /// Web app UI spec, page 1: logo and title on the left, form on the right.
  Widget _wide(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final Color accent = Theme.of(context).colorScheme.primary;
    final OutlineInputBorder border = OutlineInputBorder(
      borderRadius: const BorderRadius.all(Radius.circular(22)),
      borderSide: BorderSide(color: accent, width: 3),
    );
    final TextStyle label = TextStyle(
      color: colors.textPrimary,
      fontSize: 18,
      height: 24 / 18,
      fontWeight: FontWeight.w600,
    );
    InputDecoration decoration(String? error, {Widget? suffix}) =>
        InputDecoration(
          errorText: error,
          suffixIcon: suffix,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 20,
            vertical: 22,
          ),
          border: border,
          enabledBorder: border,
          focusedBorder: border,
          disabledBorder: border,
        );
    final TextStyle linkStyle = TextStyle(
      color: accent,
      fontWeight: FontWeight.w600,
      decoration: TextDecoration.underline,
      decorationColor: accent,
    );
    return Row(
      children: <Widget>[
        Expanded(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(32),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: <Widget>[
                  _logo(context, 223),
                  const SizedBox(height: 44),
                  Text(
                    LoginView.title,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: colors.textPrimary,
                      fontSize: 46,
                      height: 56 / 46,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        Expanded(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(32),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 516),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: <Widget>[
                    Text(LoginView.emailLabel, style: label),
                    const SizedBox(height: 8),
                    TextField(
                      key: LoginView.emailFieldKey,
                      controller: _email,
                      enabled: !_loading,
                      keyboardType: TextInputType.emailAddress,
                      autofillHints: const <String>[AutofillHints.email],
                      textInputAction: TextInputAction.next,
                      style: TextStyle(color: colors.textPrimary, fontSize: 18),
                      decoration: decoration(_emailError),
                    ),
                    const SizedBox(height: 40),
                    Text(LoginView.passwordLabel, style: label),
                    const SizedBox(height: 8),
                    TextField(
                      key: LoginView.passwordFieldKey,
                      controller: _password,
                      enabled: !_loading,
                      obscureText: _passwordHidden,
                      autofillHints: const <String>[AutofillHints.password],
                      onSubmitted: (_) => _submit(),
                      style: TextStyle(color: colors.textPrimary, fontSize: 18),
                      decoration: decoration(
                        _passwordError,
                        suffix: _eyeButton(accent),
                      ),
                    ),
                    const SizedBox(height: 8),
                    Align(
                      alignment: Alignment.centerRight,
                      child: _link(
                        LoginView.forgotPasswordLabel,
                        linkStyle.copyWith(fontSize: 16),
                      ),
                    ),
                    ..._errorMessage(context),
                    const SizedBox(height: 72),
                    _submitButton(
                      context,
                      height: 68,
                      radius: 34,
                      fontSize: 20,
                    ),
                    const SizedBox(height: 24),
                    _registerRow(
                      TextStyle(
                        color: colors.textPrimary,
                        fontSize: 20,
                        fontWeight: FontWeight.w600,
                      ),
                      linkStyle.copyWith(fontSize: 20),
                      gap: '  ',
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  /// Eye button at the end of the password field: shows or hides it.
  Widget _eyeButton(Color color, {double size = 24}) => IconButton(
    tooltip: _passwordHidden
        ? LoginView.showPasswordLabel
        : LoginView.hidePasswordLabel,
    color: color,
    iconSize: size,
    icon: Icon(_passwordHidden ? Icons.visibility_off : Icons.visibility),
    onPressed: () => setState(() => _passwordHidden = !_passwordHidden),
  );

  Widget _logo(BuildContext context, double size) => Image.asset(
    BrightSideColors.of(context).logoAsset,
    width: size,
    height: size,
    semanticLabel: 'BrightSide',
  );

  List<Widget> _errorMessage(BuildContext context) {
    final String? error = _error;
    if (error == null) {
      return const <Widget>[];
    }
    return <Widget>[
      const SizedBox(height: 16),
      Text(
        error,
        textAlign: TextAlign.center,
        style: TextStyle(
          color: Theme.of(context).colorScheme.error,
          fontSize: 14,
          fontWeight: FontWeight.w600,
        ),
      ),
    ];
  }

  Widget _submitButton(
    BuildContext context, {
    required double height,
    required double radius,
    required double fontSize,
  }) {
    final ColorScheme scheme = Theme.of(context).colorScheme;
    return FilledButton(
      key: LoginView.submitKey,
      onPressed: _loading ? null : _submit,
      style: FilledButton.styleFrom(
        backgroundColor: scheme.primary,
        foregroundColor: scheme.onPrimary,
        disabledBackgroundColor: scheme.primary,
        minimumSize: Size.fromHeight(height),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(radius)),
        ),
        textStyle: TextStyle(fontSize: fontSize, fontWeight: FontWeight.w600),
      ),
      child: _loading
          ? SizedBox.square(
              dimension: 22,
              child: CircularProgressIndicator(
                strokeWidth: 2.5,
                color: scheme.onPrimary,
                semanticsLabel: 'Caricamento in corso',
              ),
            )
          : const Text(LoginView.submitLabel),
    );
  }

  Widget _link(String text, TextStyle style, {VoidCallback? onTap}) => InkWell(
    onTap: onTap ?? _comingSoon,
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Text(text, style: style),
    ),
  );

  Widget _registerRow(
    TextStyle textStyle,
    TextStyle linkStyle, {
    required String gap,
  }) {
    return Wrap(
      alignment: WrapAlignment.center,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: <Widget>[
        Text('${LoginView.noAccountLabel}$gap', style: textStyle),
        _link(LoginView.registerLabel, linkStyle, onTap: widget.onRegister),
      ],
    );
  }
}
