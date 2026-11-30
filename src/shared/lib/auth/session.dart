/// Session of the logged-in user, kept on the device.
library;

import 'package:shared_preferences/shared_preferences.dart';

/// Access token, role and profile id of the logged-in user, saved with
/// `shared_preferences` so that the user stays logged in after a restart.
class Session {
  /// Creates a session; every value is null when nobody is logged in.
  Session({this.token, this.role, this.userId});

  static const _tokenKey = 'brightside.session.token';
  static const _roleKey = 'brightside.session.role';
  static const _userIdKey = 'brightside.session.userId';

  /// Access token returned by the login.
  String? token;

  /// Role of the user: citizen, municipality, installer, region or admin.
  String? role;

  /// Id of the user's citizen, municipality, installer or region profile;
  /// null for the admin, who has no profile (`userId` of the login, issue
  /// #12).
  int? userId;

  /// Whether a user is logged in.
  bool get isLoggedIn => token != null;

  /// Saves [token], [role] and [userId] on the device; a null value removes
  /// the saved one.
  Future<void> save() async {
    final preferences = await SharedPreferences.getInstance();
    await _write(preferences, _tokenKey, token);
    await _write(preferences, _roleKey, role);
    final id = userId;
    if (id == null) {
      await preferences.remove(_userIdKey);
    } else {
      await preferences.setInt(_userIdKey, id);
    }
  }

  /// Reads the saved values into [token], [role] and [userId].
  Future<void> load() async {
    final preferences = await SharedPreferences.getInstance();
    token = preferences.getString(_tokenKey);
    role = preferences.getString(_roleKey);
    userId = preferences.getInt(_userIdKey);
  }

  /// Clears the session, in memory and on the device.
  Future<void> logout() async {
    token = null;
    role = null;
    userId = null;
    final preferences = await SharedPreferences.getInstance();
    await preferences.remove(_tokenKey);
    await preferences.remove(_roleKey);
    await preferences.remove(_userIdKey);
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
