/// "Modulo registrazione nuovo installatore" (UC_GR_4, steps 2 to 5).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'region_gui.dart';
import 'registration_outcome_view.dart';

/// Form that registers an installer of the region and shows its
/// credentials.
///
/// As in the campaign form of the municipality, an error is shown once, in
/// red under "ATTENZIONE!" at the top of the form, and the fields named by
/// the API (`fieldErrors`) get a red border; the values typed stay in the
/// fields (flows 4.a2 and 4.b2). After the registration the form gives way to
/// [RegistrationOutcomeView].
class InstallerRegistrationFormView extends StatefulWidget {
  /// Creates the form on [gui].
  ///
  /// [onDone] leaves the outcome for the list of the installers; [onCancel]
  /// returns to it without registering (flow 4.a3); [onSessionExpired] gets
  /// the message of a 401 and opens the login page.
  const InstallerRegistrationFormView({
    required this.gui,
    required this.onDone,
    required this.onCancel,
    required this.onSessionExpired,
    super.key,
  });

  /// Calls of the Region Management subsystem.
  final RegionGUI gui;

  /// Returns to the list after the credentials were shown.
  final VoidCallback onDone;

  /// Returns to the list without registering.
  final VoidCallback onCancel;

  /// Clears the session and opens the login page with the message of a 401.
  final ValueChanged<String> onSessionExpired;

  /// Title of the page.
  static const String title = 'Modulo registrazione nuovo installatore';

  /// Title of [RegistrationOutcomeView] after the registration.
  static const String outcomeTitle = 'Credenziali del nuovo installatore';

  /// Label of the company name, without the asterisk.
  static const String companyNameLabel = 'Nome Azienda';

  /// Label of the VAT number.
  static const String vatNumberLabel = 'Partita IVA (11 cifre)';

  /// Label of the PEC.
  static const String certifiedEmailLabel = 'PEC Aziendale';

  /// Label of the contact person.
  static const String contactPersonLabel = 'Referente Aziendale';

  /// Label of the operating area.
  static const String operatingAreaLabel = 'Area Operativa';

  /// Text of the list of the areas before one is chosen.
  static const String operatingAreaHint = "Selezionare l'area";

  /// Title of the error block.
  static const String warningTitle = 'ATTENZIONE!';

  /// Label of the button that registers the installer.
  static const String confirmLabel = 'Genera Credenziali';

  /// Label of the cancel button.
  static const String cancelLabel = 'Annulla';

  /// Key of the company name field.
  static const Key companyNameKey = ValueKey<String>('installer-company-name');

  /// Key of the VAT number field.
  static const Key vatNumberKey = ValueKey<String>('installer-vat-number');

  /// Key of the PEC field.
  static const Key certifiedEmailKey = ValueKey<String>(
    'installer-certified-email',
  );

  /// Key of the contact person field.
  static const Key contactPersonKey = ValueKey<String>(
    'installer-contact-person',
  );

  /// Key of the list of the operating areas.
  static const Key operatingAreaKey = ValueKey<String>(
    'installer-operating-area',
  );

  /// Key of "Genera Credenziali".
  static const Key confirmKey = ValueKey<String>('installer-confirm');

  /// Key of "Annulla".
  static const Key cancelKey = ValueKey<String>('installer-cancel');

  /// Key of the error block.
  static const Key warningKey = ValueKey<String>('installer-warning');

  /// Narrowest page with two fields side by side; below it they are one
  /// under the other and the margins get smaller.
  static const double narrowWidth = 560;

  @override
  State<InstallerRegistrationFormView> createState() =>
      InstallerRegistrationFormViewState();
}

/// State of [InstallerRegistrationFormView].
class InstallerRegistrationFormViewState
    extends State<InstallerRegistrationFormView> {
  final TextEditingController _companyName = TextEditingController();
  final TextEditingController _vatNumber = TextEditingController();
  final TextEditingController _certifiedEmail = TextEditingController();
  final TextEditingController _contactPerson = TextEditingController();
  String? _operatingArea;
  Set<String> _invalidFields = <String>{};
  String? _warning;
  bool _sending = false;
  InstallerRegistered? _registered;

  @override
  void dispose() {
    _companyName.dispose();
    _vatNumber.dispose();
    _certifiedEmail.dispose();
    _contactPerson.dispose();
    super.dispose();
  }

  /// Sends the data of the form (UC_GR_4, steps 3 and 4).
  Future<void> enterDataAndGenerateCredentials() async {
    if (_sending) {
      return;
    }
    final InstallerData data = InstallerData(
      companyName: _companyName.text,
      vatNumber: _vatNumber.text,
      certifiedEmail: _certifiedEmail.text,
      contactPerson: _contactPerson.text,
      operatingArea: _operatingArea,
    );
    setState(() {
      _sending = true;
      _warning = null;
      _invalidFields = <String>{};
    });
    try {
      final InstallerRegistered registered = await widget.gui.registerInstaller(
        data,
      );
      if (mounted) {
        showCredentials(registered);
      }
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      if (error.code == ApiClient.unauthorizedCode) {
        widget.onSessionExpired(error.message);
      } else {
        highlightFieldsAndShowError(error);
      }
    } finally {
      if (mounted) {
        setState(() => _sending = false);
      }
    }
  }

  /// Highlights the fields of [error] and shows its message (flows 4.a2 and
  /// 4.b2); with no fields, it shows only the message (flow 4.c1).
  void highlightFieldsAndShowError(ApiException error) {
    setState(() {
      _invalidFields = fieldErrors(error).keys.toSet();
      _warning = error.message;
    });
  }

  /// Replaces the form with the credentials (step 5).
  void showCredentials(InstallerRegistered registered) {
    setState(() => _registered = registered);
  }

  /// Returns to the list without registering (flow 4.a3).
  void selectCancel() => widget.onCancel();

  @override
  Widget build(BuildContext context) {
    final InstallerRegistered? registered = _registered;
    if (registered != null) {
      return RegistrationOutcomeView(
        title: InstallerRegistrationFormView.outcomeTitle,
        message: registered.message,
        username: registered.username,
        password: registered.password,
        note: RegistrationOutcomeView.installerNote,
        onBack: widget.onDone,
      );
    }
    return LayoutBuilder(
      builder: (context, constraints) => _form(
        context,
        narrow:
            constraints.maxWidth < InstallerRegistrationFormView.narrowWidth,
      ),
    );
  }

  Widget _form(BuildContext context, {required bool narrow}) {
    Widget pair(Widget first, Widget second) => narrow
        ? Column(children: [first, const SizedBox(height: 16), second])
        : Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: first),
              const SizedBox(width: 40),
              Expanded(child: second),
            ],
          );
    return SingleChildScrollView(
      padding: narrow
          ? const EdgeInsets.fromLTRB(16, 16, 16, 16)
          : const EdgeInsets.fromLTRB(72, 20, 24, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (_warning != null)
            _Warning(
              key: InstallerRegistrationFormView.warningKey,
              message: _warning!,
            ),
          const SizedBox(height: 12),
          Text(
            InstallerRegistrationFormView.title,
            style: TextStyle(
              color: brightSideAmber,
              fontSize: narrow ? 22 : 30,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 16),
          _textField(
            label: InstallerRegistrationFormView.companyNameLabel,
            key: InstallerRegistrationFormView.companyNameKey,
            controller: _companyName,
            field: 'companyName',
          ),
          const SizedBox(height: 16),
          pair(
            _textField(
              label: InstallerRegistrationFormView.vatNumberLabel,
              key: InstallerRegistrationFormView.vatNumberKey,
              controller: _vatNumber,
              field: 'vatNumber',
              keyboardType: TextInputType.number,
            ),
            _textField(
              label: InstallerRegistrationFormView.certifiedEmailLabel,
              key: InstallerRegistrationFormView.certifiedEmailKey,
              controller: _certifiedEmail,
              field: 'certifiedEmail',
              keyboardType: TextInputType.emailAddress,
            ),
          ),
          const SizedBox(height: 16),
          pair(
            _textField(
              label: InstallerRegistrationFormView.contactPersonLabel,
              key: InstallerRegistrationFormView.contactPersonKey,
              controller: _contactPerson,
              field: 'contactPerson',
            ),
            _areaField(context),
          ),
          const SizedBox(height: 28),
          Wrap(
            spacing: 24,
            runSpacing: 12,
            children: [
              FilledButton(
                key: InstallerRegistrationFormView.confirmKey,
                onPressed: _sending ? null : enterDataAndGenerateCredentials,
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
                child: _sending
                    ? const SizedBox.square(
                        dimension: 22,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text(InstallerRegistrationFormView.confirmLabel),
              ),
              OutlinedButton(
                key: InstallerRegistrationFormView.cancelKey,
                onPressed: _sending ? null : selectCancel,
                style: OutlinedButton.styleFrom(
                  foregroundColor: brightSideAmber,
                  minimumSize: const Size(128, 58),
                  side: const BorderSide(color: brightSideAmber, width: 2),
                  shape: const RoundedRectangleBorder(
                    borderRadius: BorderRadius.all(Radius.circular(22)),
                  ),
                  textStyle: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                child: const Text(InstallerRegistrationFormView.cancelLabel),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _label(BuildContext context, String text) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return Padding(
      padding: const EdgeInsets.only(left: 7, bottom: 6),
      child: Text.rich(
        TextSpan(
          text: text,
          children: const [
            TextSpan(
              text: '*',
              style: TextStyle(color: brightSideAmber),
            ),
          ],
        ),
        style: TextStyle(
          color: colors.textPrimary,
          fontSize: 15,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }

  InputDecoration _decoration(bool invalid, {String? hint}) {
    final OutlineInputBorder border = OutlineInputBorder(
      borderRadius: const BorderRadius.all(Radius.circular(27)),
      borderSide: BorderSide(
        color: invalid ? brightSideError : brightSideAmber,
        width: 2,
      ),
    );
    return InputDecoration(
      hintText: hint,
      contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 17),
      enabledBorder: border,
      focusedBorder: border,
      disabledBorder: border,
      border: border,
    );
  }

  Widget _textField({
    required String label,
    required Key key,
    required TextEditingController controller,
    required String field,
    TextInputType? keyboardType,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _label(context, label),
        TextField(
          key: key,
          controller: controller,
          enabled: !_sending,
          keyboardType: keyboardType,
          decoration: _decoration(_invalidFields.contains(field)),
        ),
      ],
    );
  }

  Widget _areaField(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _label(context, InstallerRegistrationFormView.operatingAreaLabel),
        DropdownButtonFormField<String>(
          key: InstallerRegistrationFormView.operatingAreaKey,
          initialValue: _operatingArea,
          isExpanded: true,
          iconEnabledColor: brightSideAmber,
          style: TextStyle(color: colors.textPrimary, fontSize: 16),
          decoration: _decoration(
            _invalidFields.contains('operatingArea'),
            hint: InstallerRegistrationFormView.operatingAreaHint,
          ),
          items: [
            for (final MapEntry<String, String> area
                in OperatingAreas.labels.entries)
              DropdownMenuItem<String>(
                value: area.key,
                child: Text(area.value),
              ),
          ],
          onChanged: _sending
              ? null
              : (area) => setState(() => _operatingArea = area),
        ),
      ],
    );
  }
}

/// "ATTENZIONE!" and the message, in the error colour, as in the campaign
/// form of the municipality.
class _Warning extends StatelessWidget {
  const _Warning({required this.message, super.key});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(left: 7),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            InstallerRegistrationFormView.warningTitle,
            style: TextStyle(
              color: brightSideError,
              fontSize: 15,
              fontWeight: FontWeight.w700,
            ),
          ),
          Text(
            message,
            style: const TextStyle(color: brightSideError, fontSize: 15),
          ),
        ],
      ),
    );
  }
}
