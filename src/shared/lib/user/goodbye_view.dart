/// Page shown after the logout, in the app and in the web app (RF_GU_4).
library;

import 'package:material_ui/material_ui.dart';

import '../theme/brightside_theme.dart';
import 'login_view.dart';

/// "Arrivederci!" page: logo, farewell message and an "Accedi" button that
/// opens the login again.
///
/// The UI specs have no button on this page: the PMs added "Accedi" at the
/// bottom centre (issue #12). The layout changes at the same width as
/// [LoginView]; the colours are the app's in both.
class GoodbyeView extends StatelessWidget {
  /// Creates the page; [onLogin] opens the login page.
  const GoodbyeView({required this.onLogin, this.assistantButton, super.key});

  /// Opens the login page.
  final VoidCallback onLogin;

  /// "Assistente" button of the app (UC_AI_1); the web app has none.
  final Widget? assistantButton;

  /// Title of the page.
  static const title = 'Arrivederci!';

  /// Message under the title, on two lines.
  static const message = 'Ti sei disconnesso con successo.\nA presto!';

  /// Label of the button that opens the login.
  static const loginLabel = 'Accedi';

  @override
  Widget build(BuildContext context) {
    return Theme(
      data: brightSideThemeFor(MediaQuery.platformBrightnessOf(context)),
      child: Builder(
        builder: (BuildContext context) => Scaffold(
          floatingActionButton: assistantButton,
          body: SafeArea(
            child: LayoutBuilder(
              builder: (BuildContext context, BoxConstraints constraints) =>
                  _page(
                    context,
                    wide: constraints.maxWidth >= LoginView.wideLayoutMinWidth,
                  ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _page(BuildContext context, {required bool wide}) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final ColorScheme scheme = Theme.of(context).colorScheme;
    return Column(
      children: <Widget>[
        Expanded(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: <Widget>[
                  Image.asset(
                    colors.logoAsset,
                    width: wide ? 198 : 160,
                    height: wide ? 198 : 160,
                    semanticLabel: 'BrightSide',
                  ),
                  SizedBox(height: wide ? 38 : 24),
                  Text(
                    title,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: colors.textPrimary,
                      fontSize: wide ? 64 : 28,
                      height: wide ? 72 / 64 : 34 / 28,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  SizedBox(height: wide ? 6 : 24),
                  Text(
                    message,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: wide ? colors.textPrimary : colors.textSecondary,
                      fontSize: wide ? 20 : 17,
                      height: wide ? 29 / 20 : 24 / 17,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        Padding(
          // Above the "Assistente" button of the app, which sits bottom right.
          padding: EdgeInsets.fromLTRB(24, 16, 24, wide ? 48 : 104),
          child: SizedBox(
            width: wide ? 516 : double.infinity,
            child: FilledButton(
              onPressed: onLogin,
              style: FilledButton.styleFrom(
                backgroundColor: scheme.primary,
                foregroundColor: scheme.onPrimary,
                minimumSize: Size.fromHeight(wide ? 68 : 48),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.all(
                    Radius.circular(wide ? 34 : 10),
                  ),
                ),
                textStyle: TextStyle(
                  fontSize: wide ? 20 : 16,
                  fontWeight: FontWeight.w600,
                ),
              ),
              child: const Text(loginLabel),
            ),
          ),
        ),
      ],
    );
  }
}
