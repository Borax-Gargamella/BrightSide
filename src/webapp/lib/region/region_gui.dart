/// Calls of the Region Management subsystem: registration of the installers
/// and their credentials (RF_GR_4, UC_GR_4).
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

/// Registers and lists the installers of the region through the REST API.
class RegionGUI {
  /// Creates the component on [api], the same client of `UserGUI`, so that
  /// the calls carry the token of the logged-in region.
  RegionGUI(this.api);

  /// Path of the installers of the region (`docs/conventions.md` 3.1).
  static const String installersPath = '/api/region/installers';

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

  static const ApiException _badResponse = ApiException(
    ApiClient.internalErrorCode,
    ApiClient.systemErrorMessage,
  );
}
