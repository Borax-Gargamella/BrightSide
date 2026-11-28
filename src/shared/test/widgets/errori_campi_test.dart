import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  const messaggio = 'Dati non validi, controllare i campi evidenziati';

  test('maps every invalid field to the error message', () {
    const eccezione = ApiException('INVALID_DATA', messaggio, [
      'name',
      'opening_date',
    ]);

    expect(erroriCampi(eccezione), {
      'name': messaggio,
      'opening_date': messaggio,
    });
  });

  test('is empty when the error is not about fields', () {
    const eccezione = ApiException(
      'DATABASE_CONNECTION_ERROR',
      'Impossibile connettersi al database, riprovare più tardi',
    );

    expect(erroriCampi(eccezione), isEmpty);
  });

  testWidgets('shows the error under the invalid TextFormField only', (
    tester,
  ) async {
    const eccezione = ApiException('INVALID_DATA', messaggio, ['name']);
    final errori = erroriCampi(eccezione);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Column(
            children: [
              TextFormField(
                decoration: InputDecoration(errorText: errori['name']),
              ),
              TextFormField(
                decoration: InputDecoration(errorText: errori['closing_date']),
              ),
            ],
          ),
        ),
      ),
    );

    expect(find.text(messaggio), findsOneWidget);
  });
}
