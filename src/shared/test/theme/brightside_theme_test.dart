import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  // Literal values from UIXFORLLM/mobile_mockup.md and webapp_mockup.md
  // (THEME TOKENS), not the constants, so a wrong constant cannot pass by
  // comparing it with itself.
  test(
    'RF_GU_1 both themes use the gold and the text on gold of the mockups',
    () {
      for (final ThemeData theme in [
        buildBrightSideTheme(),
        buildBrightSideDarkTheme(),
      ]) {
        expect(theme.colorScheme.primary, const Color(0xFFF4AF25)); // --accent
        // --text-on-accent
        expect(theme.colorScheme.onPrimary, const Color(0xFF17171A));
      }
    },
  );

  test('RF_GU_1 both themes use the error red of the mockups', () {
    for (final ThemeData theme in [
      buildBrightSideTheme(),
      buildBrightSideDarkTheme(),
    ]) {
      expect(theme.colorScheme.error, const Color(0xFF941C1C)); // --error
    }
  });

  test('RF_GU_1 the page and the card colours follow the mockups', () {
    final ThemeData light = buildBrightSideTheme();
    final ThemeData dark = buildBrightSideDarkTheme();
    expect(light.scaffoldBackgroundColor, const Color(0xFFFFFFFF)); // --bg
    expect(dark.scaffoldBackgroundColor, const Color(0xFF17171A)); // --bg
    expect(brightSideDarkSurface, const Color(0xFF17171A)); // --surface-card
    expect(brightSideCardBorder, const Color(0xFF4C4C4C)); // --border-card
    expect(brightSideDarkCardBorder, const Color(0xFFB8B8B9)); // --border-card
    expect(brightSideDivider, const Color(0xFFA3A3A4)); // --border-divider
    expect(brightSideDarkDivider, const Color(0xFF727274)); // --border-divider
  });
}
