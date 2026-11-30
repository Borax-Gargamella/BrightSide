/// Login and logout calls of the User Management subsystem (RF_GU_1, RF_GU_4).
library;

import '../api/api_client.dart';
import '../api/api_exception.dart';
import '../auth/session.dart';

/// Name of the `Role` of the admin, the only one without a profile.
const _adminRole = 'ADMIN';

/// Whether [json] has the `userId` of [role] (`docs/conventions.md` section
/// 3.1): always present, null for the admin, an integer for every other role.
bool _hasUserIdOf(Map<dynamic, dynamic> json, dynamic role) =>
    json.containsKey('userId') &&
    (role == _adminRole ? json['userId'] == null : json['userId'] is int);

/// Logs the user in and out through the REST API and keeps [session] and the
/// token of [api] in step.
class UserGUI {
  /// Creates the component for [api] and [session]; [api] starts with the
  /// token of [session], so that a saved login keeps working after a restart.
  UserGUI(this.api, this.session) {
    api.token = session.token;
  }

  /// Path of the login endpoint (`docs/conventions.md` section 3.1).
  static const loginPath = '/api/user/login';

  /// Path of the logout endpoint.
  static const logoutPath = '/api/user/logout';

  /// Client of the REST API.
  final ApiClient api;

  /// Session saved on the device.
  final Session session;

  /// Logs in with [username] and [password], saves the session and returns
  /// the role, the name of the `Role` enum (`CITIZEN`, `MUNICIPALITY`, ...).
  ///
  /// Throws [ApiException] with the message to show: wrong credentials,
  /// disabled account, server not reachable.
  Future<String> login(String username, String password) async {
    final dynamic body = await api.post(loginPath, <String, String>{
      'username': username,
      'password': password,
    });
    final dynamic token = body is Map ? body['token'] : null;
    final dynamic role = body is Map ? body['role'] : null;
    final dynamic userId = body is Map ? body['userId'] : null;
    if (token is! String ||
        role is! String ||
        body is! Map ||
        !_hasUserIdOf(body, role)) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    api.token = token;
    session
      ..token = token
      ..role = role
      ..userId = userId as int?;
    await session.save();
    return role;
  }

  /// Path of the endpoint that describes the logged-in user.
  static const mePath = '/api/user/me';

  /// Returns what the backend knows about the logged-in user: the role, and
  /// for a citizen the name, the e-mail and the municipality.
  ///
  /// Throws [ApiException] with the message to show.
  Future<UserProfile> me() async {
    final dynamic body = await api.get(mePath);
    final UserProfile? profile = body is Map
        ? UserProfile.fromJson(body)
        : null;
    if (profile == null) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    return profile;
  }

  /// Logs out: tells the backend to stop accepting the token, then clears the
  /// session on the device.
  ///
  /// The session is cleared even when the backend cannot be reached, so the
  /// user is always logged out on this device.
  Future<void> logout() async {
    if (api.token != null) {
      try {
        await api.post(logoutPath, const <String, String>{});
      } on ApiException {
        // Expired token or no connection: the device logs out anyway.
      }
    }
    api.token = null;
    await session.logout();
  }
}

/// The logged-in user, as `GET /api/user/me` describes it.
class UserProfile {
  /// Creates a profile; the citizen fields are null for the other roles.
  const UserProfile({
    required this.role,
    this.userId,
    this.firstName,
    this.lastName,
    this.email,
    this.municipality,
    this.province,
  });

  /// Reads the JSON body of `GET /api/user/me`; null when it is not valid.
  static UserProfile? fromJson(Map<dynamic, dynamic> json) {
    final dynamic role = json['role'];
    final dynamic userId = json['userId'];
    String? text(String key) =>
        json[key] is String ? json[key] as String : null;
    if (role is! String || !_hasUserIdOf(json, role)) {
      return null;
    }
    return UserProfile(
      role: role,
      userId: userId as int?,
      firstName: text('firstName'),
      lastName: text('lastName'),
      email: text('email'),
      municipality: text('municipality'),
      province: text('province'),
    );
  }

  /// Name of the `Role` enum, such as `CITIZEN`.
  final String role;

  /// Id of the citizen, municipality, installer or region; null for the admin.
  final int? userId;

  /// First name of the citizen.
  final String? firstName;

  /// Last name of the citizen.
  final String? lastName;

  /// E-mail of the citizen.
  final String? email;

  /// Name of the citizen's municipality, such as "Cicciano".
  final String? municipality;

  /// Province of the municipality, such as "NA".
  final String? province;

  /// "Nome Cognome", or the parts that are known.
  String get fullName =>
      <String?>[firstName, lastName].whereType<String>().join(' ');

  /// Initials of the name, such as "GE", for the avatar.
  String get initials => <String?>[firstName, lastName]
      .whereType<String>()
      .where((String part) => part.isNotEmpty)
      .map((String part) => part[0].toUpperCase())
      .join();

  /// "Cicciano (NA)", or null when the municipality is not known.
  String? get municipalityLabel {
    final String? name = municipality;
    if (name == null) {
      return null;
    }
    return province == null ? name : '$name ($province)';
  }
}
