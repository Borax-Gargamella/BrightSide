import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  const message = 'Dati non validi, controllare i campi evidenziati';

  test('maps every invalid field to the error message', () {
    const exception = ApiException('INVALID_DATA', message, [
      'name',
      'opening_date',
    ]);

    expect(fieldErrors(exception), {'name': message, 'opening_date': message});
  });

  test('is empty when the error is not about fields', () {
    const exception = ApiException(
      'DATABASE_CONNECTION_ERROR',
      'Impossibile connettersi al database, riprovare più tardi',
    );

    expect(fieldErrors(exception), isEmpty);
  });

  testWidgets('shows the error under the invalid TextFormField only', (
    tester,
  ) async {
    const exception = ApiException('INVALID_DATA', message, ['name']);
    final errors = fieldErrors(exception);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Column(
            children: [
              TextFormField(
                decoration: InputDecoration(errorText: errors['name']),
              ),
              TextFormField(
                decoration: InputDecoration(errorText: errors['closing_date']),
              ),
            ],
          ),
        ),
      ),
    );

    expect(find.text(message), findsOneWidget);
  });
}
