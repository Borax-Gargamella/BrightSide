import 'package:brightside_core/brightside_core.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  test('a new session has nobody logged in', () async {
    final session = Session();
    await session.load();

    expect(session.token, isNull);
    expect(session.role, isNull);
    expect(session.isLoggedIn, isFalse);
  });

  test('save and load keep token and role across restarts', () async {
    await Session(token: 'abc123', role: 'municipality').save();

    final restored = Session();
    await restored.load();

    expect(restored.token, 'abc123');
    expect(restored.role, 'municipality');
    expect(restored.isLoggedIn, isTrue);
  });

  test('logout clears the session in memory and on the device', () async {
    final session = Session(token: 'abc123', role: 'citizen');
    await session.save();

    await session.logout();

    expect(session.token, isNull);
    expect(session.role, isNull);
    final restored = Session();
    await restored.load();
    expect(restored.isLoggedIn, isFalse);
    final preferences = await SharedPreferences.getInstance();
    expect(preferences.getKeys(), isEmpty);
  });
}
