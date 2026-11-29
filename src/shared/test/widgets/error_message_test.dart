import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Widget _app(Widget child) => MaterialApp(home: Scaffold(body: child));

void main() {
  const message = 'Impossibile connettersi al database, riprovare più tardi';

  testWidgets('shows the message and the error icon', (tester) async {
    await tester.pumpWidget(_app(const ErrorMessage(message: message)));

    expect(find.text(message), findsOneWidget);
    expect(find.byIcon(Icons.error_outline), findsOneWidget);
  });

  testWidgets('has no retry button when onRetry is null', (tester) async {
    await tester.pumpWidget(_app(const ErrorMessage(message: message)));

    expect(find.text('Riprova'), findsNothing);
    expect(find.byType(FilledButton), findsNothing);
  });

  testWidgets('calls onRetry once when the retry button is pressed', (
    tester,
  ) async {
    var calls = 0;
    await tester.pumpWidget(
      _app(ErrorMessage(message: message, onRetry: () => calls++)),
    );

    await tester.tap(find.text('Riprova'));
    await tester.pump();

    expect(calls, 1);
  });
}
