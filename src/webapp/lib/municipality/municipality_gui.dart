/// Calls of the Municipality Management subsystem: campaign creation
/// (RF_GCO_1, UC_GCO_1), editing (RF_GCO_2) and cancellation (RF_GCO_3),
/// monitoring of the enrollments (RF_GCO_4) and manual lot management
/// (RF_GCO_6).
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

  /// JSON body of `POST /api/municipality/campaigns` and of
  /// `PUT /api/municipality/campaigns/<id>`.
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

/// Outcome of a cancelled campaign (RF_GCO_3).
class CampaignCancelled {
  /// Creates the outcome.
  const CampaignCancelled(
    this.campaignId,
    this.status,
    this.notification,
    this.message,
  );

  /// Value of [notification] when the e-mails to the members could not be
  /// sent: the campaign is cancelled all the same.
  static const String notSent = 'NOT_SENT';

  /// Id of the cancelled campaign.
  final int campaignId;

  /// Name of its `CampaignStatus`: `CANCELLED`.
  final String status;

  /// Outcome of the e-mails to the members: `SENT`, [notSent] or
  /// `NO_MEMBERS`.
  final String notification;

  /// "Campagna annullata con successo".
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

/// The campaign whose lots are managed (RF_GCO_6).
class LotCampaign {
  /// Creates the campaign.
  const LotCampaign({
    required this.id,
    required this.name,
    required this.status,
    required this.closingDate,
  });

  /// Id of the campaign.
  final int id;

  /// Name of the campaign.
  final String name;

  /// Name of the `CampaignStatus`, e.g. `OPEN`.
  final String status;

  /// Closing date of the enrollments.
  final DateTime closingDate;

  /// Label of [status], e.g. "Aperta".
  String get statusLabel => CampaignStatuses.labelOf(status);

  /// Whether the campaign is cancelled: it accepts no new lots.
  bool get isCancelled => status == 'CANCELLED';
}

/// An active enrollment of the campaign, in a lot or free (RF_GCO_6).
class LotEnrollment {
  /// Creates the enrollment.
  const LotEnrollment({
    required this.id,
    required this.enrollmentDate,
    required this.packageId,
    required this.package,
    required this.address,
    required this.lotId,
    required this.latitude,
    required this.longitude,
    required this.systemSize,
  });

  /// Id to send in `enrollmentIds`.
  final int id;

  /// Date of the enrollment.
  final DateTime enrollmentDate;

  /// Id of the chosen package.
  final int packageId;

  /// Name of the chosen package.
  final String package;

  /// Address of the property; empty without an energy sheet.
  final String address;

  /// Id of the lot of the enrollment, or null when it is in no lot.
  final int? lotId;

  /// Latitude of the property, or null when it has none.
  final double? latitude;

  /// Longitude of the property, or null when it has none.
  final double? longitude;

  /// Power of the system of the energy sheet in kWp, or null without one.
  final double? systemSize;

  /// Whether the enrollment is in no lot.
  bool get isFree => lotId == null;

  /// Whether the property has a position on the map.
  bool get hasLocation => latitude != null && longitude != null;
}

/// A lot of the campaign, as the municipality manages it (RF_GCO_6).
class ManagedLot {
  /// Creates the lot.
  const ManagedLot({
    required this.id,
    required this.name,
    required this.memberCount,
    required this.totalPowerKwp,
    required this.latitude,
    required this.longitude,
    required this.status,
    required this.offersClosingDate,
    required this.packages,
    required this.hasOffers,
    required this.enrollmentIds,
  });

  /// Id of the lot.
  final int id;

  /// Name, e.g. "Lotto Nord".
  final String name;

  /// Number of members saved with the lot.
  final int memberCount;

  /// Total power of the lot in kWp.
  final double totalPowerKwp;

  /// Latitude of the centre of the lot.
  final double latitude;

  /// Longitude of the centre of the lot.
  final double longitude;

  /// Name of the `LotStatus`: `OPEN` or `CLOSED`.
  final String status;

  /// Last day of the offers.
  final DateTime offersClosingDate;

  /// Packages requested by the members.
  final List<PackageOption> packages;

  /// Whether an installer has submitted an offer, withdrawn ones too.
  final bool hasOffers;

  /// Ids of the active enrollments of the lot.
  final List<int> enrollmentIds;

  /// Whether the lot accepts offers.
  bool get isOpen => status == 'OPEN';

  /// Whether the lot can still be changed or deleted: open and without
  /// offers.
  bool get isEditable => isOpen && !hasOffers;
}

/// The lots of a campaign and its active enrollments (RF_GCO_6).
class CampaignLotsData {
  /// Creates the data of the lots page.
  const CampaignLotsData({
    required this.campaign,
    required this.lots,
    required this.enrollments,
  });

  /// The campaign.
  final LotCampaign campaign;

  /// The lots, in the order they were formed.
  final List<ManagedLot> lots;

  /// The active enrollments, in a lot or free.
  final List<LotEnrollment> enrollments;
}

/// Data of the lot form (RF_GCO_6).
class LotData {
  /// Creates the data of a lot.
  const LotData({
    required this.name,
    required this.enrollmentIds,
    required this.offersClosingDate,
  });

  /// Name of the lot; it is sent only when the lot is created.
  final String name;

  /// Ids of the chosen enrollments.
  final List<int> enrollmentIds;

  /// Last day of the offers; null when not chosen.
  final DateTime? offersClosingDate;

  /// JSON body of `POST /api/municipality/campaigns/<id>/lots`.
  Map<String, Object?> toJson() => <String, Object?>{
    'name': name,
    ...toUpdateJson(),
  };

  /// JSON body of `PUT /api/municipality/lots/<id>`: the name does not
  /// change.
  Map<String, Object?> toUpdateJson() => <String, Object?>{
    'enrollmentIds': enrollmentIds,
    'offersClosingDate': offersClosingDate == null
        ? null
        : isoDate(offersClosingDate!),
  };
}

/// Outcome of a created or changed lot.
class LotSaved {
  /// Creates the outcome.
  const LotSaved(this.lot, this.message);

  /// The lot, with the values computed by the backend.
  final ManagedLot lot;

  /// "Lotto creato con successo" or "Lotto aggiornato con successo".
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

  /// Path of the lots of the municipality (RF_GCO_6).
  static const String lotsPath = '/api/municipality/lots';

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

  /// Changes the campaign [campaignId] of the logged-in municipality
  /// according to its status (RF_GCO_2): every field of a scheduled
  /// campaign, only the closing date of an open one. Returns the message to
  /// show, "Campagna modificata con successo".
  ///
  /// Throws [ApiException]: `INVALID_DATA` or `INCONSISTENT_DATES` with the
  /// invalid `fields`, `FORBIDDEN` for a campaign of another municipality,
  /// `CONFLICT` for a cancelled or closed campaign, `DATA_PERSISTENCE_ERROR`
  /// when the save fails.
  Future<String> updateCampaign(int campaignId, CampaignData data) async {
    final dynamic body = await api.put(
      '$campaignsPath/$campaignId',
      data.toJson(),
    );
    final dynamic message = body is Map ? body['message'] : null;
    if (message is! String) {
      throw _badResponse;
    }
    return message;
  }

  /// Cancels the scheduled or open campaign [campaignId] of the logged-in
  /// municipality (RF_GCO_3). Its lots and enrollments do not change.
  ///
  /// Throws [ApiException]: `FORBIDDEN` for a campaign of another
  /// municipality, `CONFLICT` for a cancelled or closed campaign,
  /// `DATA_PERSISTENCE_ERROR` when the save fails.
  Future<CampaignCancelled> cancelCampaign(int campaignId) async {
    final dynamic body = await api.post(
      '$campaignsPath/$campaignId/cancellation',
      const <String, Object?>{},
    );
    final dynamic id = body is Map ? body['campaignId'] : null;
    final dynamic status = body is Map ? body['status'] : null;
    final dynamic notification = body is Map ? body['notification'] : null;
    final dynamic message = body is Map ? body['message'] : null;
    if (id is! int ||
        status is! String ||
        notification is! String ||
        message is! String) {
      throw _badResponse;
    }
    return CampaignCancelled(id, status, notification, message);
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

  /// Returns the campaign [campaignId], its lots and its active enrollments
  /// (RF_GCO_6).
  ///
  /// Throws [ApiException] with the message to show.
  Future<CampaignLotsData> listCampaignLots(int campaignId) async {
    final dynamic body = await api.get('$campaignsPath/$campaignId/lots');
    final dynamic campaign = body is Map ? body['campaign'] : null;
    final dynamic lots = body is Map ? body['lots'] : null;
    final dynamic enrollments = body is Map ? body['enrollments'] : null;
    if (campaign is! Map || lots is! List || enrollments is! List) {
      throw _badResponse;
    }
    final dynamic id = campaign['id'];
    final dynamic name = campaign['name'];
    final dynamic status = campaign['status'];
    final DateTime? closing = _date(campaign['closingDate']);
    if (id is! int || name is! String || status is! String || closing == null) {
      throw _badResponse;
    }
    return CampaignLotsData(
      campaign: LotCampaign(
        id: id,
        name: name,
        status: status,
        closingDate: closing,
      ),
      lots: lots.map(_lot).toList(),
      enrollments: enrollments.map(_lotEnrollment).toList(),
    );
  }

  /// Forms a lot of the campaign [campaignId] (RF_GCO_6).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the invalid `fields`,
  /// `CONFLICT` for a cancelled campaign or an enrollment already in a lot.
  Future<LotSaved> createLot(int campaignId, LotData data) async {
    final dynamic body = await api.post(
      '$campaignsPath/$campaignId/lots',
      data.toJson(),
    );
    return _saved(body);
  }

  /// Changes the enrollments and the offers deadline of the lot [lotId]; the
  /// name does not change (RF_GCO_6).
  ///
  /// Throws [ApiException]: as [createLot], and `CONFLICT` for a closed lot
  /// or a lot with offers.
  Future<LotSaved> updateLot(int lotId, LotData data) async {
    final dynamic body = await api.put('$lotsPath/$lotId', data.toUpdateJson());
    return _saved(body);
  }

  /// Deletes the lot [lotId]: its enrollments are free again (RF_GCO_6).
  ///
  /// Throws [ApiException]: `CONFLICT` for a closed lot or a lot with offers.
  Future<void> deleteLot(int lotId) async {
    await api.delete('$lotsPath/$lotId');
  }

  static LotSaved _saved(dynamic body) {
    final dynamic message = body is Map ? body['message'] : null;
    if (message is! String) {
      throw _badResponse;
    }
    return LotSaved(_lot(body), message);
  }

  static ManagedLot _lot(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final dynamic name = item['name'];
    final dynamic memberCount = item['memberCount'];
    final dynamic power = item['totalPowerKwp'];
    final dynamic latitude = item['latitude'];
    final dynamic longitude = item['longitude'];
    final dynamic status = item['status'];
    final DateTime? deadline = _date(item['offersClosingDate']);
    final dynamic packages = item['packages'];
    final dynamic hasOffers = item['hasOffers'];
    final dynamic enrollmentIds = item['enrollmentIds'];
    if (id is! int ||
        name is! String ||
        memberCount is! int ||
        power is! num ||
        latitude is! num ||
        longitude is! num ||
        status is! String ||
        deadline == null ||
        packages is! List ||
        hasOffers is! bool ||
        enrollmentIds is! List ||
        enrollmentIds.any((dynamic value) => value is! int)) {
      throw _badResponse;
    }
    return ManagedLot(
      id: id,
      name: name,
      memberCount: memberCount,
      totalPowerKwp: power.toDouble(),
      latitude: latitude.toDouble(),
      longitude: longitude.toDouble(),
      status: status,
      offersClosingDate: deadline,
      packages: packages.map((dynamic package) {
        final dynamic packageId = package is Map ? package['id'] : null;
        final dynamic packageName = package is Map ? package['name'] : null;
        if (packageId is! int || packageName is! String) {
          throw _badResponse;
        }
        return PackageOption(packageId, packageName);
      }).toList(),
      hasOffers: hasOffers,
      enrollmentIds: enrollmentIds.cast<int>(),
    );
  }

  static LotEnrollment _lotEnrollment(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final DateTime? date = _date(item['enrollmentDate']);
    final dynamic packageId = item['packageId'];
    final dynamic package = item['package'];
    final dynamic address = item['address'];
    final dynamic lotId = item['lotId'];
    final dynamic latitude = item['latitude'];
    final dynamic longitude = item['longitude'];
    final dynamic systemSize = item['systemSize'];
    if (id is! int ||
        date == null ||
        packageId is! int ||
        package is! String ||
        (address != null && address is! String) ||
        (lotId != null && lotId is! int) ||
        (latitude != null && latitude is! num) ||
        (longitude != null && longitude is! num) ||
        (systemSize != null && systemSize is! num)) {
      throw _badResponse;
    }
    return LotEnrollment(
      id: id,
      enrollmentDate: date,
      packageId: packageId,
      package: package,
      address: address as String? ?? '',
      lotId: lotId as int?,
      latitude: (latitude as num?)?.toDouble(),
      longitude: (longitude as num?)?.toDouble(),
      systemSize: (systemSize as num?)?.toDouble(),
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
