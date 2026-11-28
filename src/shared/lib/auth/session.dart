/// Session of the logged-in user, kept on the device.
library;

import 'package:shared_preferences/shared_preferences.dart';

/// Access token and role of the logged-in user, saved with
/// `shared_preferences` so that the user stays logged in after a restart.
class Session {
  /// Creates a session; both values are null when nobody is logged in.
  Session({this.token, this.role});

  static const _tokenKey = 'brightside.session.token';
  static const _roleKey = 'brightside.session.role';

  /// Access token returned by the login.
  String? token;

  /// Role of the user: citizen, municipality, installer, region or admin.
  String? role;

  /// Whether a user is logged in.
  bool get isLoggedIn => token != null;

  /// Saves [token] and [role] on the device; a null value removes the
  /// saved one.
  Future<void> save() async {
    final preferences = await SharedPreferences.getInstance();
    await _write(preferences, _tokenKey, token);
    await _write(preferences, _roleKey, role);
  }

  /// Reads the saved token and role into [token] and [role].
  Future<void> load() async {
    final preferences = await SharedPreferences.getInstance();
    token = preferences.getString(_tokenKey);
    role = preferences.getString(_roleKey);
  }

  /// Clears the session, in memory and on the device.
  Future<void> logout() async {
    token = null;
    role = null;
    final preferences = await SharedPreferences.getInstance();
    await preferences.remove(_tokenKey);
    await preferences.remove(_roleKey);
  }

  static Future<void> _write(
    SharedPreferences preferences,
    String key,
    String? value,
  ) async {
    if (value == null) {
      await preferences.remove(key);
    } else {
      await preferences.setString(key, value);
    }
  }
}
