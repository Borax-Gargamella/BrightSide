/// Calls of the Municipality Management subsystem: campaign creation
/// (RF_GCO_1, UC_GCO_1).
library;

import 'package:brightside_core/brightside_core.dart';

/// Members of the `CampaignStatus` enum and the labels the municipality
/// reads (`docs/conventions.md` section 2.2).
abstract final class CampaignStatuses {
  /// Enum name → label.
  static const Map<String, String> labels = <String, String>{
    'SCHEDULED': 'Programmata',
    'OPEN': 'Aperta',
    'CANCELLED': 'Annullata',
    'CLOSED': 'Chiusa',
  };

  /// Label of [status], or [status] itself when it is unknown.
  static String labelOf(String status) => labels[status] ?? status;
}

/// A package the municipality can admit in a campaign.
class PackageOption {
  /// Creates the package [id] with [name] and [description].
  const PackageOption(this.id, this.name, [this.description = '']);

  /// Id to send in `packageIds`.
  final int id;

  /// Name shown next to the checkbox, e.g. "Solo impianto".
  final String name;

  /// Longer description of the package.
  final String description;
}

/// A campaign of the municipality, as listed on the dashboard.
class CampaignSummary {
  /// Creates the summary of a campaign.
  const CampaignSummary({
    required this.id,
    required this.name,
    required this.openingDate,
    required this.closingDate,
    required this.minEnrollments,
    required this.status,
    required this.packages,
  });

  /// Id of the campaign.
  final int id;

  /// Name of the campaign.
  final String name;

  /// Opening date.
  final DateTime openingDate;

  /// Closing date.
  final DateTime closingDate;

  /// Minimum number of enrollments.
  final int minEnrollments;

  /// Name of the `CampaignStatus`, e.g. `OPEN`.
  final String status;

  /// Names of the admitted packages.
  final List<String> packages;

  /// Label of [status], e.g. "Aperta".
  String get statusLabel => CampaignStatuses.labelOf(status);
}

/// Data of the creation form (SD_GCO_1, step 3).
class CampaignData {
  /// Creates the data of a new campaign.
  const CampaignData({
    required this.name,
    required this.openingDate,
    required this.closingDate,
    required this.minEnrollments,
    required this.packageIds,
  });

  /// Nome Campagna.
  final String name;

  /// Data di Apertura; null when not chosen.
  final DateTime? openingDate;

  /// Data di Chiusura; null when not chosen.
  final DateTime? closingDate;

  /// Soglia Minima di Adesioni as typed: an integer when it is one, the text
  /// otherwise, so that the backend reports it (null when empty).
  final Object? minEnrollments;

  /// Ids of the admitted packages.
  final List<int> packageIds;

  /// JSON body of `POST /api/municipality/campaigns`.
  Map<String, Object?> toJson() => <String, Object?>{
    'name': name,
    'openingDate': openingDate == null ? null : isoDate(openingDate!),
    'closingDate': closingDate == null ? null : isoDate(closingDate!),
    'minEnrollments': minEnrollments,
    'packageIds': packageIds,
  };
}

/// Outcome of a created campaign.
class CampaignCreated {
  /// Creates the outcome.
  const CampaignCreated(this.campaignId, this.status, this.message);

  /// Id of the new campaign.
  final int campaignId;

  /// Name of its initial `CampaignStatus`: `OPEN` or `SCHEDULED`.
  final String status;

  /// "Campagna creata con successo".
  final String message;
}

/// `YYYY-MM-DD` of [date] (`docs/conventions.md` section 3.3).
String isoDate(DateTime date) =>
    '${date.year.toString().padLeft(4, '0')}-'
    '${date.month.toString().padLeft(2, '0')}-'
    '${date.day.toString().padLeft(2, '0')}';

/// `GG/MM/AAAA` of [date], as the municipality reads it.
String italianDate(DateTime date) =>
    '${date.day.toString().padLeft(2, '0')}/'
    '${date.month.toString().padLeft(2, '0')}/'
    '${date.year.toString().padLeft(4, '0')}';

/// Creates and lists the campaigns of the municipality through the REST API.
class MunicipalityGUI {
  /// Creates the component on [api], the same client of `UserGUI`, so that
  /// the calls carry the token of the logged-in municipality.
  MunicipalityGUI(this.api);

  /// Path of the packages (`docs/conventions.md` section 3.1).
  static const String packagesPath = '/api/municipality/packages';

  /// Path of the campaigns of the municipality.
  static const String campaignsPath = '/api/municipality/campaigns';

  /// Client of the REST API.
  final ApiClient api;

  /// Returns the packages the form offers, ordered by id.
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<PackageOption>> getAvailablePackages() async {
    final dynamic body = await api.get(packagesPath);
    return _list(body).map((dynamic item) {
      final dynamic id = item is Map ? item['id'] : null;
      final dynamic name = item is Map ? item['name'] : null;
      final dynamic description = item is Map ? item['description'] : null;
      if (id is! int || name is! String) {
        throw _badResponse;
      }
      return PackageOption(id, name, description is String ? description : '');
    }).toList();
  }

  /// Creates a campaign of the logged-in municipality.
  ///
  /// Throws [ApiException]: `INVALID_DATA` or `INCONSISTENT_DATES` with the
  /// invalid `fields`, `DATA_PERSISTENCE_ERROR` when the save fails.
  Future<CampaignCreated> createCampaign(CampaignData data) async {
    final dynamic body = await api.post(campaignsPath, data.toJson());
    final dynamic id = body is Map ? body['campaignId'] : null;
    final dynamic status = body is Map ? body['status'] : null;
    final dynamic message = body is Map ? body['message'] : null;
    if (id is! int || status is! String || message is! String) {
      throw _badResponse;
    }
    return CampaignCreated(id, status, message);
  }

  /// Returns the campaigns of the logged-in municipality, latest first.
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<CampaignSummary>> listCampaigns() async {
    final dynamic body = await api.get(campaignsPath);
    return _list(body).map(_campaign).toList();
  }

  static CampaignSummary _campaign(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final dynamic name = item['name'];
    final DateTime? opening = _date(item['openingDate']);
    final DateTime? closing = _date(item['closingDate']);
    final dynamic minEnrollments = item['minEnrollments'];
    final dynamic status = item['status'];
    final dynamic packages = item['packages'];
    if (id is! int ||
        name is! String ||
        opening == null ||
        closing == null ||
        minEnrollments is! int ||
        status is! String ||
        packages is! List ||
        packages.any((dynamic package) => package is! String)) {
      throw _badResponse;
    }
    return CampaignSummary(
      id: id,
      name: name,
      openingDate: opening,
      closingDate: closing,
      minEnrollments: minEnrollments,
      status: status,
      packages: packages.cast<String>(),
    );
  }

  static List<dynamic> _list(dynamic body) {
    if (body is! List) {
      throw _badResponse;
    }
    return body;
  }

  static DateTime? _date(dynamic value) {
    if (value is! String) {
      return null;
    }
    final DateTime? date = DateTime.tryParse(value);
    return date == null ? null : DateTime(date.year, date.month, date.day);
  }

  static const ApiException _badResponse = ApiException(
    ApiClient.internalErrorCode,
    ApiClient.systemErrorMessage,
  );
}
