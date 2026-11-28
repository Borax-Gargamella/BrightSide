import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// App with a button that calls [mostraEsito] with [messaggio] and [errore].
Widget _app(String messaggio, {bool? errore}) {
  return MaterialApp(
    home: Scaffold(
      body: Builder(
        builder: (context) => TextButton(
          onPressed: () => errore == null
              ? mostraEsito(context, messaggio)
              : mostraEsito(context, messaggio, errore: errore),
          child: const Text('azione'),
        ),
      ),
    ),
  );
}

Future<SnackBar> _premi(WidgetTester tester) async {
  await tester.tap(find.text('azione'));
  await tester.pump();
  return tester.widget<SnackBar>(find.byType(SnackBar));
}

void main() {
  testWidgets('shows a success message with the default colours', (
    tester,
  ) async {
    await tester.pumpWidget(_app('Campagna creata con successo'));

    final snackBar = await _premi(tester);

    expect(find.text('Campagna creata con successo'), findsOneWidget);
    expect(snackBar.backgroundColor, isNull);
  });

  testWidgets('shows an error message with the error colours', (tester) async {
    await tester.pumpWidget(
      _app('Errore di sistema, riprovare più tardi', errore: true),
    );

    final snackBar = await _premi(tester);
    final colori = Theme.of(tester.element(find.byType(SnackBar))).colorScheme;

    expect(find.text('Errore di sistema, riprovare più tardi'), findsOneWidget);
    expect(snackBar.backgroundColor, colori.error);
    final testo = tester.widget<Text>(
      find.text('Errore di sistema, riprovare più tardi'),
    );
    expect(testo.style?.color, colori.onError);
  });

  testWidgets('replaces the SnackBar already on screen', (tester) async {
    await tester.pumpWidget(_app('Offerta presentata con successo'));

    await _premi(tester);
    await _premi(tester);
    await tester.pumpAndSettle();

    expect(find.byType(SnackBar), findsOneWidget);
  });
}
