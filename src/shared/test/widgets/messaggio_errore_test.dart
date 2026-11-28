import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Widget _app(Widget child) => MaterialApp(home: Scaffold(body: child));

void main() {
  const messaggio = 'Impossibile connettersi al database, riprovare più tardi';

  testWidgets('shows the message and the error icon', (tester) async {
    await tester.pumpWidget(_app(const MessaggioErrore(messaggio: messaggio)));

    expect(find.text(messaggio), findsOneWidget);
    expect(find.byIcon(Icons.error_outline), findsOneWidget);
  });

  testWidgets('has no retry button when riprova is null', (tester) async {
    await tester.pumpWidget(_app(const MessaggioErrore(messaggio: messaggio)));

    expect(find.text('Riprova'), findsNothing);
    expect(find.byType(FilledButton), findsNothing);
  });

  testWidgets('calls riprova once when the retry button is pressed', (
    tester,
  ) async {
    var chiamate = 0;
    await tester.pumpWidget(
      _app(MessaggioErrore(messaggio: messaggio, riprova: () => chiamate++)),
    );

    await tester.tap(find.text('Riprova'));
    await tester.pump();

    expect(chiamate, 1);
  });
}
