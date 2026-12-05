/// Outcome of a registration with generated credentials (UC_GR_4, step 5).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// The message of a registration and the generated credentials, ready to
/// copy, with the note on how to send them (UC_GR_4, steps 5 and 6).
///
/// The same view serves every account that the region or the admin
/// registers (installers here; municipalities and the region in their own
/// issues): [title] and [note] change.
class RegistrationOutcomeView extends StatelessWidget {
  /// Creates the outcome; [onBack] leaves the page.
  const RegistrationOutcomeView({
    required this.title,
    required this.message,
    required this.username,
    required this.password,
    required this.note,
    required this.onBack,
    super.key,
  });

  /// Title of the page, e.g. "Credenziali del nuovo installatore".
  final String title;

  /// Message of the backend, e.g. "Azienda registrata con successo".
  final String message;

  /// Username of the credentials.
  final String username;

  /// Generated password, in clear text: it is shown only here.
  final String password;

  /// How to send the credentials, e.g. [installerNote].
  final String note;

  /// Leaves the page, e.g. back to the list.
  final VoidCallback onBack;

  /// Note of UC_GR_4, step 6.
  static const String installerNote =
      "Inviare le credenziali alla PEC dell'azienda dalla casella PEC della "
      'Regione.';

  /// Warning shown under the credentials: the server keeps only the hash.
  static const String onceWarning =
      'La password non sarà più visibile dopo aver lasciato questa pagina.';

  /// Label of the username.
  static const String usernameLabel = 'Username';

  /// Label of the password.
  static const String passwordLabel = 'Password';

  /// Label of the copy buttons.
  static const String copyLabel = 'Copia';

  /// Message shown when a value is copied (RNF_US_1).
  static const String copiedMessage = 'Copiato negli appunti';

  /// Label of the button that leaves the page.
  static const String backLabel = "Torna all'elenco";

  /// Key of the username value.
  static const Key usernameKey = ValueKey<String>('outcome-username');

  /// Key of the password value.
  static const Key passwordKey = ValueKey<String>('outcome-password');

  /// Key of "Copia" next to the username.
  static const Key copyUsernameKey = ValueKey<String>('outcome-copy-username');

  /// Key of "Copia" next to the password.
  static const Key copyPasswordKey = ValueKey<String>('outcome-copy-password');

  /// Key of "Torna all'elenco".
  static const Key backKey = ValueKey<String>('outcome-back');

  /// Narrowest page with the value and "Copia" side by side.
  static const double narrowWidth = 560;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return LayoutBuilder(
      builder: (context, constraints) {
        final bool narrow = constraints.maxWidth < narrowWidth;
        return SingleChildScrollView(
          padding: narrow
              ? const EdgeInsets.all(16)
              : const EdgeInsets.fromLTRB(72, 32, 24, 24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: TextStyle(
                  color: brightSideAmber,
                  fontSize: narrow ? 22 : 30,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  const Icon(
                    Icons.check_circle_outline,
                    color: brightSideAmber,
                    size: 28,
                  ),
                  const SizedBox(width: 10),
                  Flexible(
                    child: Text(
                      message,
                      style: TextStyle(
                        color: colors.textPrimary,
                        fontSize: 20,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 24),
              _Credential(
                label: usernameLabel,
                value: username,
                valueKey: usernameKey,
                copyKey: copyUsernameKey,
                narrow: narrow,
              ),
              const SizedBox(height: 16),
              _Credential(
                label: passwordLabel,
                value: password,
                valueKey: passwordKey,
                copyKey: copyPasswordKey,
                narrow: narrow,
              ),
              const SizedBox(height: 20),
              Text(
                note,
                style: TextStyle(
                  color: colors.textPrimary,
                  fontSize: 15,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                onceWarning,
                style: TextStyle(color: colors.textSecondary, fontSize: 15),
              ),
              const SizedBox(height: 28),
              FilledButton(
                key: backKey,
                onPressed: onBack,
                style: FilledButton.styleFrom(
                  backgroundColor: brightSideAmber,
                  foregroundColor: brightSideBlack,
                  minimumSize: const Size(129, 58),
                  shape: const RoundedRectangleBorder(
                    borderRadius: BorderRadius.all(Radius.circular(22)),
                  ),
                  textStyle: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                child: const Text(backLabel),
              ),
            ],
          ),
        );
      },
    );
  }
}

/// One credential: its label, its value in a gold box and "Copia".
class _Credential extends StatelessWidget {
  const _Credential({
    required this.label,
    required this.value,
    required this.valueKey,
    required this.copyKey,
    required this.narrow,
  });

  final String label;
  final String value;
  final Key valueKey;
  final Key copyKey;
  final bool narrow;

  Future<void> _copy(BuildContext context) async {
    await Clipboard.setData(ClipboardData(text: value));
    if (context.mounted) {
      showOutcome(context, RegistrationOutcomeView.copiedMessage);
    }
  }

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final Widget box = Container(
      constraints: const BoxConstraints(minHeight: 58),
      alignment: Alignment.centerLeft,
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      decoration: const BoxDecoration(
        border: Border.fromBorderSide(
          BorderSide(color: brightSideAmber, width: 2),
        ),
        borderRadius: BorderRadius.all(Radius.circular(27)),
      ),
      child: SelectableText(
        value,
        key: valueKey,
        style: TextStyle(
          color: colors.textPrimary,
          fontSize: 17,
          fontFamily: 'monospace',
          fontWeight: FontWeight.w600,
        ),
      ),
    );
    final Widget copy = OutlinedButton.icon(
      key: copyKey,
      onPressed: () => _copy(context),
      icon: const Icon(Icons.copy, size: 20),
      label: const Text(RegistrationOutcomeView.copyLabel),
      style: OutlinedButton.styleFrom(
        foregroundColor: brightSideAmber,
        minimumSize: const Size(128, 58),
        side: const BorderSide(color: brightSideAmber, width: 2),
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(22)),
        ),
        textStyle: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(left: 7, bottom: 6),
          child: Text(
            label,
            style: TextStyle(
              color: colors.textPrimary,
              fontSize: 15,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
        if (narrow) ...[
          box,
          const SizedBox(height: 8),
          copy,
        ] else
          Row(
            children: [
              Expanded(child: box),
              const SizedBox(width: 16),
              copy,
            ],
          ),
      ],
    );
  }
}
