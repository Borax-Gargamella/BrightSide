/// Calls of the Admin Management subsystem: the accounts of the regions
/// (RF_GA_1, RF_GA_2).
library;

import 'package:brightside_core/brightside_core.dart';

/// A region, as the list of the admin shows it.
class RegionSummary {
  /// Creates the summary of a region.
  const RegionSummary({
    required this.id,
    required this.name,
    required this.email,
  });

  /// Id of the region.
  final int id;

  /// Name, e.g. "Regione Campania".
  final String name;

  /// E-mail, which is also the username of the region.
  final String email;
}

/// Data of the form that creates or changes a region.
class RegionData {
  /// Creates the data of a new region.
  const RegionData({required this.name, required this.email});

  /// Nome.
  final String name;

  /// E-mail.
  final String email;

  /// JSON body of `POST /api/admin/regions` and
  /// `PUT /api/admin/regions/<id>`.
  Map<String, Object?> toJson() => <String, Object?>{
    'name': name,
    'email': email,
  };
}

/// Outcome of a created region, or of new credentials of a region: the
/// credentials, shown only once.
class RegionRegistered {
  /// Creates the outcome.
  const RegionRegistered({
    required this.regionId,
    required this.username,
    required this.password,
    required this.message,
  });

  /// Id of the new region.
  final int regionId;

  /// Username of the credentials: the e-mail of the region.
  final String username;

  /// Generated password, in clear text: the server does not keep it.
  final String password;

  /// "Regione registrata con successo" or "Nuove credenziali generate con
  /// successo".
  final String message;
}

/// Creates, lists and changes the regions through the REST API.
class AdminGUI {
  /// Creates the component on [api], the same client of `UserGUI`, so that
  /// the calls carry the token of the logged-in admin.
  AdminGUI(this.api);

  /// Path of the regions (`docs/conventions.md` 3.1).
  static const String regionsPath = '/api/admin/regions';

  /// Client of the REST API.
  final ApiClient api;

  /// Creates a region and returns its credentials (RF_GA_1).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the invalid `fields`,
  /// `CONFLICT` for an e-mail already used, `DATABASE_CONNECTION_ERROR` when
  /// the database cannot be reached.
  Future<RegionRegistered> createRegion(RegionData data) async {
    final dynamic body = await api.post(regionsPath, data.toJson());
    return _registered(body);
  }

  /// Changes the name and the e-mail of the region [regionId] and returns
  /// the message of the backend, "Regione aggiornata con successo" (RF_GA_2).
  ///
  /// The e-mail is also the new username of the region.
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the invalid `fields`,
  /// `NOT_FOUND` for a region that no longer exists, `CONFLICT` for an e-mail
  /// used by another account, `DATABASE_CONNECTION_ERROR` when the database
  /// cannot be reached.
  Future<String> updateRegion(int regionId, RegionData data) async {
    final dynamic body = await api.put('$regionsPath/$regionId', data.toJson());
    final dynamic message = body is Map ? body['message'] : null;
    if (message is! String) {
      throw _badResponse;
    }
    return message;
  }

  /// Generates a new password for the region [regionId] and returns its
  /// credentials, shown only once (RF_GA_2, RF_GU_3). The old password stops
  /// working.
  ///
  /// Throws [ApiException]: `NOT_FOUND` for a region that no longer exists,
  /// `DATABASE_CONNECTION_ERROR` when the database cannot be reached.
  Future<RegionRegistered> regenerateRegionCredentials(int regionId) async {
    final dynamic body = await api.post(
      '$regionsPath/$regionId/credentials',
      const <String, Object?>{},
    );
    return _registered(body);
  }

  static RegionRegistered _registered(dynamic body) {
    final dynamic id = body is Map ? body['regionId'] : null;
    final dynamic username = body is Map ? body['username'] : null;
    final dynamic password = body is Map ? body['password'] : null;
    final dynamic message = body is Map ? body['message'] : null;
    if (id is! int ||
        username is! String ||
        password is! String ||
        message is! String) {
      throw _badResponse;
    }
    return RegionRegistered(
      regionId: id,
      username: username,
      password: password,
      message: message,
    );
  }

  /// Returns every region, by name.
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<RegionSummary>> listRegions() async {
    final dynamic body = await api.get(regionsPath);
    if (body is! List) {
      throw _badResponse;
    }
    return body.map(_region).toList();
  }

  static RegionSummary _region(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final dynamic name = item['name'];
    final dynamic email = item['email'];
    if (id is! int || name is! String || email is! String) {
      throw _badResponse;
    }
    return RegionSummary(id: id, name: name, email: email);
  }

  static const ApiException _badResponse = ApiException(
    ApiClient.internalErrorCode,
    ApiClient.systemErrorMessage,
  );
}
