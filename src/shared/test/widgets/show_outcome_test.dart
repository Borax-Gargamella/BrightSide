import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// App with a button that calls [showOutcome] with [message] and [isError].
Widget _app(String message, {bool? isError}) {
  return MaterialApp(
    home: Scaffold(
      body: Builder(
        builder: (context) => TextButton(
          onPressed: () => isError == null
              ? showOutcome(context, message)
              : showOutcome(context, message, isError: isError),
          child: const Text('azione'),
        ),
      ),
    ),
  );
}

Future<SnackBar> _tap(WidgetTester tester) async {
  await tester.tap(find.text('azione'));
  await tester.pump();
  return tester.widget<SnackBar>(find.byType(SnackBar));
}

void main() {
  testWidgets('shows a success message with the default colours', (
    tester,
  ) async {
    await tester.pumpWidget(_app('Campagna creata con successo'));

    final snackBar = await _tap(tester);

    expect(find.text('Campagna creata con successo'), findsOneWidget);
    expect(snackBar.backgroundColor, isNull);
  });

  testWidgets('shows an error message with the error colours', (tester) async {
    await tester.pumpWidget(
      _app('Errore di sistema, riprovare più tardi', isError: true),
    );

    final snackBar = await _tap(tester);
    final colors = Theme.of(tester.element(find.byType(SnackBar))).colorScheme;

    expect(find.text('Errore di sistema, riprovare più tardi'), findsOneWidget);
    expect(snackBar.backgroundColor, colors.error);
    final text = tester.widget<Text>(
      find.text('Errore di sistema, riprovare più tardi'),
    );
    expect(text.style?.color, colors.onError);
  });

  testWidgets('replaces the SnackBar already on screen', (tester) async {
    await tester.pumpWidget(_app('Offerta presentata con successo'));

    await _tap(tester);
    await _tap(tester);
    await tester.pumpAndSettle();

    expect(find.byType(SnackBar), findsOneWidget);
  });
}
