/// Calls of the Region Management subsystem: registration of the installers
/// (RF_GR_4, UC_GR_4) and of the municipalities (RF_GR_5), with their
/// credentials, the changes of the profile of a municipality (RF_GR_1) and
/// its new credentials (RF_GR_2), and the disabling and enabling of a
/// municipality (RF_GR_3).
library;

import 'package:brightside_core/brightside_core.dart';

/// Operating areas of an installer: the whole region or one of its
/// provinces (`docs/conventions.md` section 2.2), and the labels the region
/// reads in the form and in the list.
abstract final class OperatingAreas {
  /// Value sent to the API → label, in the order of the form.
  static const Map<String, String> labels = <String, String>{
    'Campania': 'Campania - Tutte le province',
    'Avellino': 'Provincia di Avellino',
    'Benevento': 'Provincia di Benevento',
    'Caserta': 'Provincia di Caserta',
    'Napoli': 'Provincia di Napoli',
    'Salerno': 'Provincia di Salerno',
  };

  /// Label of [area], or [area] itself when it is unknown.
  static String labelOf(String area) => labels[area] ?? area;
}

/// An installer registered by the region, as the list shows it.
class InstallerSummary {
  /// Creates the summary of an installer.
  const InstallerSummary({
    required this.id,
    required this.companyName,
    required this.vatNumber,
    required this.certifiedEmail,
    required this.contactPerson,
    required this.operatingArea,
  });

  /// Id of the installer.
  final int id;

  /// Nome Azienda.
  final String companyName;

  /// Partita IVA, 11 digits.
  final String vatNumber;

  /// PEC Aziendale, which is also the username of the installer.
  final String certifiedEmail;

  /// Referente Aziendale.
  final String contactPerson;

  /// Area Operativa as stored, e.g. `Salerno`.
  final String operatingArea;

  /// Label of [operatingArea], e.g. "Provincia di Salerno".
  String get operatingAreaLabel => OperatingAreas.labelOf(operatingArea);
}

/// Data of the registration form (UC_GR_4, step 3).
class InstallerData {
  /// Creates the data of a new installer.
  const InstallerData({
    required this.companyName,
    required this.vatNumber,
    required this.certifiedEmail,
    required this.contactPerson,
    required this.operatingArea,
  });

  /// Nome Azienda.
  final String companyName;

  /// Partita IVA.
  final String vatNumber;

  /// PEC Aziendale.
  final String certifiedEmail;

  /// Referente Aziendale.
  final String contactPerson;

  /// Area Operativa, a key of [OperatingAreas.labels]; null when not chosen.
  final String? operatingArea;

  /// JSON body of `POST /api/region/installers`.
  Map<String, Object?> toJson() => <String, Object?>{
    'companyName': companyName,
    'vatNumber': vatNumber,
    'certifiedEmail': certifiedEmail,
    'contactPerson': contactPerson,
    'operatingArea': operatingArea,
  };
}

/// Outcome of a registered installer: its credentials, shown only once.
class InstallerRegistered {
  /// Creates the outcome.
  const InstallerRegistered({
    required this.installerId,
    required this.username,
    required this.password,
    required this.message,
  });

  /// Id of the new installer.
  final int installerId;

  /// Username of the credentials: the PEC of the company.
  final String username;

  /// Generated password, in clear text: the server does not keep it.
  final String password;

  /// "Azienda registrata con successo".
  final String message;
}

/// Provinces of Campania, the only region of the platform, by their
/// two-letter code (`docs/conventions.md` section 2.2, issue #37).
abstract final class Provinces {
  /// Code sent to the API → label, in the order of the form.
  static const Map<String, String> labels = <String, String>{
    'AV': 'Avellino (AV)',
    'BN': 'Benevento (BN)',
    'CE': 'Caserta (CE)',
    'NA': 'Napoli (NA)',
    'SA': 'Salerno (SA)',
  };

  /// Label of [code], or [code] itself when it is unknown.
  static String labelOf(String code) => labels[code] ?? code;
}

/// A municipality registered by the region, as the list shows it.
class MunicipalitySummary {
  /// Creates the summary of a municipality.
  const MunicipalitySummary({
    required this.id,
    required this.name,
    required this.province,
    required this.email,
    this.active = true,
  });

  /// Id of the municipality.
  final int id;

  /// Nome del Comune.
  final String name;

  /// Code of the province, e.g. `NA`.
  final String province;

  /// E-mail PEC, which is also the username of the municipality.
  final String email;

  /// False when the region disabled the municipality (RF_GR_3): it cannot
  /// log in, but its campaigns stay.
  final bool active;

  /// Label of [province], e.g. "Napoli (NA)".
  String get provinceLabel => Provinces.labelOf(province);
}

/// Data of the form of a municipality, new (RF_GR_5) or changed (RF_GR_1).
class MunicipalityData {
  /// Creates the data of a new municipality.
  const MunicipalityData({
    required this.name,
    required this.province,
    required this.email,
  });

  /// Nome del Comune.
  final String name;

  /// Provincia, a key of [Provinces.labels]; null when not chosen.
  final String? province;

  /// E-mail PEC.
  final String email;

  /// JSON body of `POST /api/region/municipalities` and of
  /// `PUT /api/region/municipalities/<id>`.
  Map<String, Object?> toJson() => <String, Object?>{
    'name': name,
    'province': province,
    'email': email,
  };
}

/// Outcome of a registered municipality, or of its new credentials
/// (RF_GR_2): its credentials, shown only once.
class MunicipalityRegistered {
  /// Creates the outcome.
  const MunicipalityRegistered({
    required this.municipalityId,
    required this.username,
    required this.password,
    required this.message,
  });

  /// Id of the municipality.
  final int municipalityId;

  /// Username of the credentials: the PEC of the municipality.
  final String username;

  /// Generated password, in clear text: the server does not keep it.
  final String password;

  /// "Comune registrato con successo" or "Nuove credenziali generate".
  final String message;
}

/// Registers and lists the installers and the municipalities of the region
/// through the REST API.
class RegionGUI {
  /// Creates the component on [api], the same client of `UserGUI`, so that
  /// the calls carry the token of the logged-in region.
  RegionGUI(this.api);

  /// Path of the installers of the region (`docs/conventions.md` 3.1).
  static const String installersPath = '/api/region/installers';

  /// Path of the municipalities of the region (`docs/conventions.md` 3.1).
  static const String municipalitiesPath = '/api/region/municipalities';

  /// Client of the REST API.
  final ApiClient api;

  /// Registers an installer and returns its credentials (UC_GR_4, step 5).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the invalid `fields` (also
  /// for a VAT number already registered), `CONFLICT` for a PEC already
  /// used, `DATABASE_CONNECTION_ERROR` when the database cannot be reached.
  Future<InstallerRegistered> registerInstaller(InstallerData data) async {
    final dynamic body = await api.post(installersPath, data.toJson());
    final dynamic id = body is Map ? body['installerId'] : null;
    final dynamic username = body is Map ? body['username'] : null;
    final dynamic password = body is Map ? body['password'] : null;
    final dynamic message = body is Map ? body['message'] : null;
    if (id is! int ||
        username is! String ||
        password is! String ||
        message is! String) {
      throw _badResponse;
    }
    return InstallerRegistered(
      installerId: id,
      username: username,
      password: password,
      message: message,
    );
  }

  /// Returns the installers registered by the region, by company name.
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<InstallerSummary>> listInstallers() async {
    final dynamic body = await api.get(installersPath);
    if (body is! List) {
      throw _badResponse;
    }
    return body.map(_installer).toList();
  }

  static InstallerSummary _installer(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final dynamic companyName = item['companyName'];
    final dynamic vatNumber = item['vatNumber'];
    final dynamic certifiedEmail = item['certifiedEmail'];
    final dynamic contactPerson = item['contactPerson'];
    final dynamic operatingArea = item['operatingArea'];
    if (id is! int ||
        companyName is! String ||
        vatNumber is! String ||
        certifiedEmail is! String ||
        contactPerson is! String ||
        operatingArea is! String) {
      throw _badResponse;
    }
    return InstallerSummary(
      id: id,
      companyName: companyName,
      vatNumber: vatNumber,
      certifiedEmail: certifiedEmail,
      contactPerson: contactPerson,
      operatingArea: operatingArea,
    );
  }

  /// Registers a municipality and returns its credentials (RF_GR_5).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the invalid `fields`,
  /// `CONFLICT` for a municipality or a PEC already registered,
  /// `DATABASE_CONNECTION_ERROR` when the database cannot be reached.
  Future<MunicipalityRegistered> createMunicipality(
    MunicipalityData data,
  ) async {
    final dynamic body = await api.post(municipalitiesPath, data.toJson());
    return _registered(body);
  }

  /// Generates a new password for the municipality [id] of the region and
  /// returns its credentials, shown only once (RF_GR_2, RF_GU_2). The old
  /// password stops working; the username, the PEC, does not change.
  ///
  /// Throws [ApiException]: `FORBIDDEN` for a municipality that is not of
  /// the region, `DATABASE_CONNECTION_ERROR` when the database cannot be
  /// reached.
  Future<MunicipalityRegistered> regenerateMunicipalityCredentials(
    int id,
  ) async {
    final dynamic body = await api.post(
      '$municipalitiesPath/$id/credentials',
      const <String, Object?>{},
    );
    return _registered(body);
  }

  static MunicipalityRegistered _registered(dynamic body) {
    final dynamic id = body is Map ? body['municipalityId'] : null;
    final dynamic username = body is Map ? body['username'] : null;
    final dynamic password = body is Map ? body['password'] : null;
    final dynamic message = body is Map ? body['message'] : null;
    if (id is! int ||
        username is! String ||
        password is! String ||
        message is! String) {
      throw _badResponse;
    }
    return MunicipalityRegistered(
      municipalityId: id,
      username: username,
      password: password,
      message: message,
    );
  }

  /// Changes the profile of the municipality [id] of the region and returns
  /// the message of the backend (RF_GR_1, RF_GU_3). The PEC is also the new
  /// username of the municipality.
  ///
  /// Throws [ApiException]: `FORBIDDEN` for a municipality that is not of
  /// the region, `INVALID_DATA` with the invalid `fields`, `CONFLICT` for a
  /// municipality or a PEC already registered, `DATABASE_CONNECTION_ERROR`
  /// when the database cannot be reached.
  Future<String> updateMunicipality(int id, MunicipalityData data) async {
    final dynamic body = await api.put(
      '$municipalitiesPath/$id',
      data.toJson(),
    );
    final dynamic message = body is Map ? body['message'] : null;
    if (message is! String) {
      throw _badResponse;
    }
    return message;
  }

  /// Disables the municipality [id] of the region and returns the message
  /// of the backend (RF_GR_3): it can no longer log in, its campaigns stay.
  ///
  /// Throws [ApiException]: `FORBIDDEN` for a municipality that is not of
  /// the region, `DATABASE_CONNECTION_ERROR` when the database cannot be
  /// reached.
  Future<String> disableMunicipality(int id) =>
      _setActive('$municipalitiesPath/$id/disable');

  /// Enables again the municipality [id] of the region and returns the
  /// message of the backend (RF_GR_3).
  ///
  /// Throws [ApiException] as [disableMunicipality].
  Future<String> enableMunicipality(int id) =>
      _setActive('$municipalitiesPath/$id/enable');

  Future<String> _setActive(String path) async {
    final dynamic body = await api.post(path, const <String, Object?>{});
    final dynamic message = body is Map ? body['message'] : null;
    if (message is! String) {
      throw _badResponse;
    }
    return message;
  }

  /// Returns the municipalities registered by the region, by name.
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<MunicipalitySummary>> listMunicipalities() async {
    final dynamic body = await api.get(municipalitiesPath);
    if (body is! List) {
      throw _badResponse;
    }
    return body.map(_municipality).toList();
  }

  static MunicipalitySummary _municipality(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final dynamic name = item['name'];
    final dynamic province = item['province'];
    final dynamic email = item['email'];
    // A backend without `active` (before issue #74) lists only active ones.
    final dynamic active = item.containsKey('active') ? item['active'] : true;
    if (id is! int ||
        name is! String ||
        province is! String ||
        email is! String ||
        active is! bool) {
      throw _badResponse;
    }
    return MunicipalitySummary(
      id: id,
      name: name,
      province: province,
      email: email,
      active: active,
    );
  }

  static const ApiException _badResponse = ApiException(
    ApiClient.internalErrorCode,
    ApiClient.systemErrorMessage,
  );
}
