/// Summary of an offer before it is sent: "Conferma" or "Annulla" (UC_GI_2,
/// steps 5-6).
library;

import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import '../municipality/municipality_gui.dart' show italianDate;
import 'installer_gui.dart';
import 'lot_details_view.dart';

/// The data of the offer for [lot], with "Conferma" and "Annulla".
///
/// "Annulla" closes the form without saving (flow 6.a1); "Conferma" sends the
/// offer. Both are disabled while [sending].
class OfferSummaryView extends StatelessWidget {
  /// Creates the summary of [input] for [lot].
  const OfferSummaryView({
    required this.lot,
    required this.input,
    required this.sending,
    required this.onConfirm,
    required this.onCancel,
    super.key,
  });

  /// The lot of the offer.
  final OfferLot lot;

  /// The data of the form, already checked.
  final OfferInput input;

  /// Whether the offer is being sent.
  final bool sending;

  /// Sends the offer.
  final VoidCallback onConfirm;

  /// Closes the form without saving.
  final VoidCallback onCancel;

  /// Title of the summary.
  static const String title = "Riepilogo dell'offerta";

  /// Line under the title.
  static const String subtitle =
      "Controlla i dati e conferma: l'offerta viene salvata subito e potrai "
      'modificarla o ritirarla fino alla scadenza.';

  /// Label of the lot.
  static const String lotLabel = 'Lotto';

  /// Label of the price.
  static const String priceLabel = 'Prezzo per kWp';

  /// Label of the warranty.
  static const String warrantyLabel = 'Garanzia';

  /// Label of the installation time.
  static const String installationLabel = 'Tempi di installazione';

  /// Label of the button that sends the offer.
  static const String confirmLabel = 'Conferma';

  /// Label of the button that closes the form.
  static const String cancelLabel = 'Annulla';

  /// Key of [confirmLabel].
  static const Key confirmKey = ValueKey<String>('offer-confirm');

  /// Key of [cancelLabel].
  static const Key cancelKey = ValueKey<String>('offer-cancel');

  /// [euro] per kWp in Italian: "1.400 €/kWp", "1.350,50 €/kWp".
  static String price(num euro) {
    final bool whole = euro == euro.roundToDouble();
    final List<String> parts = euro.toStringAsFixed(whole ? 0 : 2).split('.');
    final String integer = parts.first.replaceAllMapped(
      RegExp(r'(\d)(?=(\d{3})+$)'),
      (Match match) => '${match[1]}.',
    );
    return '$integer${whole ? '' : ',${parts.last}'} €/kWp';
  }

  /// "10 anni", "1 anno".
  static String years(num count) => '$count ${count == 1 ? 'anno' : 'anni'}';

  /// "30 giorni", "1 giorno".
  static String days(num count) => '$count ${count == 1 ? 'giorno' : 'giorni'}';

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    final TextStyle text = TextStyle(color: colors.textPrimary, fontSize: 15);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          title,
          style: text.copyWith(fontSize: 22, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 4),
        Text(subtitle, style: text.copyWith(color: colors.textSecondary)),
        const SizedBox(height: 12),
        OfferField(
          lotLabel,
          '${lot.name} · ${lot.campaign} · '
          '${LotDetailsView.offersClosingLabel} '
          '${italianDate(lot.offersClosingDate)}',
        ),
        OfferField(priceLabel, price(input.pricePerKwp! as num)),
        OfferField(warrantyLabel, years(input.warrantyYears! as num)),
        OfferField(installationLabel, days(input.installationDays! as num)),
        const SizedBox(height: 20),
        Wrap(
          spacing: 16,
          runSpacing: 12,
          children: [
            OfferButton(
              key: confirmKey,
              label: confirmLabel,
              onPressed: sending ? null : onConfirm,
              busy: sending,
            ),
            OfferButton(
              key: cancelKey,
              label: cancelLabel,
              onPressed: sending ? null : onCancel,
              outlined: true,
            ),
          ],
        ),
      ],
    );
  }
}

/// A line "label: value" of the offer pages.
class OfferField extends StatelessWidget {
  /// Creates the line.
  const OfferField(this.label, this.value, {super.key});

  /// Name of the data.
  final String label;

  /// The data.
  final String value;

  @override
  Widget build(BuildContext context) {
    final BrightSideColors colors = BrightSideColors.of(context);
    return Padding(
      padding: const EdgeInsets.only(top: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 190,
            child: Text(
              '$label:',
              style: TextStyle(
                color: colors.textSecondary,
                fontSize: 13,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: TextStyle(
                color: colors.textPrimary,
                fontSize: 14,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// A button of the offer pages: gold, or outlined in gold.
class OfferButton extends StatelessWidget {
  /// Creates the button.
  const OfferButton({
    required this.label,
    required this.onPressed,
    this.outlined = false,
    this.busy = false,
    super.key,
  });

  /// Text of the button.
  final String label;

  /// Action; null disables the button.
  final VoidCallback? onPressed;

  /// Whether the button is outlined instead of filled.
  final bool outlined;

  /// Whether to show a progress indicator instead of [label].
  final bool busy;

  @override
  Widget build(BuildContext context) {
    const RoundedRectangleBorder shape = RoundedRectangleBorder(
      borderRadius: BorderRadius.all(Radius.circular(12)),
    );
    const TextStyle text = TextStyle(fontSize: 15, fontWeight: FontWeight.w600);
    final Widget child = busy
        ? const SizedBox.square(
            dimension: 18,
            child: CircularProgressIndicator(strokeWidth: 2),
          )
        : Text(label);
    if (outlined) {
      return OutlinedButton(
        onPressed: onPressed,
        style: OutlinedButton.styleFrom(
          foregroundColor: brightSideAmber,
          side: const BorderSide(color: brightSideAmber, width: 2),
          shape: shape,
          textStyle: text,
        ),
        child: child,
      );
    }
    return FilledButton(
      onPressed: onPressed,
      style: FilledButton.styleFrom(
        backgroundColor: brightSideAmber,
        foregroundColor: brightSideBlack,
        shape: shape,
        textStyle: text,
      ),
      child: child,
    );
  }
}
