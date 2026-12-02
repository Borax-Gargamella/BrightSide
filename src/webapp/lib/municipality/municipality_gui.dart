/// Calls of the Municipality Management subsystem: campaign creation
/// (RF_GCO_1, UC_GCO_1) and monitoring of the enrollments (RF_GCO_4).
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

/// Members of the enrollment status enum and the labels the municipality
/// reads (`docs/conventions.md` section 2.2).
abstract final class EnrollmentStatuses {
  /// Enum name → label.
  static const Map<String, String> labels = <String, String>{
    'ACTIVE': 'Attiva',
    'WITHDRAWN': 'Ritirata',
  };

  /// Label of [status], or [status] itself when it is unknown.
  static String labelOf(String status) => labels[status] ?? status;
}

/// Members of the ISEE band enum and the labels the municipality reads
/// (`docs/conventions.md` section 2.2).
abstract final class IseeBands {
  /// Enum name → label.
  static const Map<String, String> labels = <String, String>{
    'LOW': 'fino a 9.530 €',
    'LOWER_MIDDLE': 'da 9.530 a 20.000 €',
    'UPPER_MIDDLE': 'da 20.000 a 40.000 €',
    'HIGH': 'oltre 40.000 €',
  };

  /// Label shown when the citizen did not give the band.
  static const String notGiven = 'Non indicata';

  /// Label of [band]: [notGiven] when null, [band] itself when unknown.
  static String labelOf(String? band) =>
      band == null ? notGiven : labels[band] ?? band;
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

/// An enrollment of a campaign, as the monitoring lists it (RF_GCO_4).
class CampaignEnrollment {
  /// Creates the enrollment.
  const CampaignEnrollment({
    required this.enrollmentDate,
    required this.status,
    required this.package,
    required this.address,
    required this.iseeBand,
  });

  /// Date of the enrollment.
  final DateTime enrollmentDate;

  /// Name of the enrollment status, e.g. `ACTIVE`.
  final String status;

  /// Name of the chosen package.
  final String package;

  /// Address of the property.
  final String address;

  /// Name of the ISEE band, or null when not given.
  final String? iseeBand;
}

/// Statistics of the enrollments of a campaign (RF_GCO_4).
class EnrollmentStatistics {
  /// Creates the statistics.
  const EnrollmentStatistics({
    required this.byStatus,
    required this.byPackage,
    required this.lowIseeShare,
    required this.activeEnrollments,
    required this.minEnrollments,
    required this.thresholdReached,
  });

  /// Number of enrollments for each status name.
  final Map<String, int> byStatus;

  /// Number of enrollments for each package name.
  final Map<String, int> byPackage;

  /// Share of the ACTIVE enrollments whose citizen is in IseeBand.LOW, from 0 to 1 (#42).
  final double lowIseeShare;

  /// Number of active enrollments.
  final int activeEnrollments;

  /// Minimum number of enrollments of the campaign.
  final int minEnrollments;

  /// Whether [activeEnrollments] reached [minEnrollments].
  final bool thresholdReached;

  /// [lowIseeShare] as a rounded percentage.
  int get lowIseePercent => (lowIseeShare * 100).round();
}

/// The enrollments of a campaign on the map (RF_GCO_4).
class EnrollmentMap {
  /// Creates the map data.
  const EnrollmentMap({required this.points, required this.withoutLocation});

  /// Enrollments with a position.
  final List<EnrollmentMapPoint> points;

  /// Number of enrollments without a position.
  final int withoutLocation;
}

/// An enrollment on the map: its position, package and status only.
class EnrollmentMapPoint {
  /// Creates the point.
  const EnrollmentMapPoint({
    required this.latitude,
    required this.longitude,
    required this.package,
    required this.status,
  });

  /// Latitude in decimal degrees.
  final double latitude;

  /// Longitude in decimal degrees.
  final double longitude;

  /// Name of the chosen package.
  final String package;

  /// Name of the enrollment status.
  final String status;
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

/// Creates and lists the campaigns of the municipality and reads their
/// enrollments through the REST API.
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

  /// Returns the enrollments of the campaign [campaignId].
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<CampaignEnrollment>> listEnrollments(int campaignId) async {
    final dynamic body = await api.get(
      '$campaignsPath/$campaignId/enrollments',
    );
    return _list(body).map(_enrollment).toList();
  }

  /// Returns the statistics of the enrollments of the campaign [campaignId].
  ///
  /// Throws [ApiException] with the message to show.
  Future<EnrollmentStatistics> getEnrollmentStatistics(int campaignId) async {
    final dynamic body = await api.get('$campaignsPath/$campaignId/statistics');
    if (body is! Map) {
      throw _badResponse;
    }
    final Map<String, int>? byStatus = _counts(body['byStatus']);
    final Map<String, int>? byPackage = _counts(body['byPackage']);
    final dynamic lowIseeShare = body['lowIseeShare'];
    final dynamic active = body['activeEnrollments'];
    final dynamic minEnrollments = body['minEnrollments'];
    final dynamic thresholdReached = body['thresholdReached'];
    if (byStatus == null ||
        byPackage == null ||
        lowIseeShare is! num ||
        active is! int ||
        minEnrollments is! int ||
        thresholdReached is! bool) {
      throw _badResponse;
    }
    return EnrollmentStatistics(
      byStatus: byStatus,
      byPackage: byPackage,
      lowIseeShare: lowIseeShare.toDouble(),
      activeEnrollments: active,
      minEnrollments: minEnrollments,
      thresholdReached: thresholdReached,
    );
  }

  /// Returns the enrollments of the campaign [campaignId] to show on the map.
  ///
  /// Throws [ApiException] with the message to show.
  Future<EnrollmentMap> getEnrollmentMap(int campaignId) async {
    final dynamic body = await api.get('$campaignsPath/$campaignId/map');
    final dynamic points = body is Map ? body['points'] : null;
    final dynamic withoutLocation = body is Map
        ? body['withoutLocation']
        : null;
    if (points is! List || withoutLocation is! int) {
      throw _badResponse;
    }
    return EnrollmentMap(
      points: points.map(_mapPoint).toList(),
      withoutLocation: withoutLocation,
    );
  }

  static CampaignEnrollment _enrollment(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final DateTime? date = _date(item['enrollmentDate']);
    final dynamic status = item['status'];
    final dynamic package = item['package'];
    final dynamic address = item['address'];
    final dynamic iseeBand = item['iseeBand'];
    if (date == null ||
        status is! String ||
        package is! String ||
        address is! String ||
        (iseeBand != null && iseeBand is! String)) {
      throw _badResponse;
    }
    return CampaignEnrollment(
      enrollmentDate: date,
      status: status,
      package: package,
      address: address,
      iseeBand: iseeBand as String?,
    );
  }

  static EnrollmentMapPoint _mapPoint(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic latitude = item['latitude'];
    final dynamic longitude = item['longitude'];
    final dynamic package = item['package'];
    final dynamic status = item['status'];
    if (latitude is! num ||
        longitude is! num ||
        package is! String ||
        status is! String) {
      throw _badResponse;
    }
    return EnrollmentMapPoint(
      latitude: latitude.toDouble(),
      longitude: longitude.toDouble(),
      package: package,
      status: status,
    );
  }

  /// Name → count map of [value], or null when it is not one.
  static Map<String, int>? _counts(dynamic value) {
    if (value is! Map ||
        value.entries.any(
          (MapEntry<dynamic, dynamic> entry) =>
              entry.key is! String || entry.value is! int,
        )) {
      return null;
    }
    return Map<String, int>.from(value);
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
