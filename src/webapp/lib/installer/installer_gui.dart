/// Calls of the Installer Management subsystem: the open campaigns of the
/// installer's operating area and their lots (RF_GI_1, UC_GI_1).
library;

import 'package:brightside_core/brightside_core.dart';

/// Labels of the lot statuses (`docs/conventions.md` section 2.2).
abstract final class LotStatuses {
  /// Name of the `LotStatus` → label.
  static const Map<String, String> labels = <String, String>{
    'OPEN': 'Aperto',
    'CLOSED': 'Chiuso',
  };

  /// Label of [status], or [status] itself when it is unknown.
  static String labelOf(String status) => labels[status] ?? status;
}

/// The logged-in installer: its company and its operating area.
class InstallerProfile {
  /// Creates the profile.
  const InstallerProfile({
    required this.companyName,
    required this.operatingArea,
  });

  /// Nome Azienda.
  final String companyName;

  /// Area Operativa as stored: "Campania" or the name of a province.
  final String operatingArea;
}

/// An open campaign of the operating area, as the list shows it.
class InstallerCampaign {
  /// Creates the campaign.
  const InstallerCampaign({
    required this.id,
    required this.name,
    required this.municipality,
    required this.province,
    required this.closingDate,
    required this.status,
    this.lotCount = 0,
  });

  /// Id of the campaign.
  final int id;

  /// Name, e.g. "Ottaviano Solare 2027".
  final String name;

  /// Name of the municipality that published it.
  final String municipality;

  /// Code of the province of the municipality, e.g. `NA`.
  final String province;

  /// Last day of the enrollments.
  final DateTime closingDate;

  /// Name of the `CampaignStatus`, e.g. `OPEN`.
  final String status;

  /// Number of lots, open or closed.
  final int lotCount;
}

/// A package of a lot with the active enrollments that chose it.
class LotPackage {
  /// Creates the package of a lot.
  const LotPackage({required this.name, required this.count});

  /// Name of the package, e.g. "Solo impianto".
  final String name;

  /// Active enrollments of the lot with this package.
  final int count;
}

/// A lot of a campaign, with its position (UC_GI_1, step 4).
class InstallerLot {
  /// Creates the lot.
  const InstallerLot({
    required this.id,
    required this.name,
    required this.memberCount,
    required this.totalPowerKwp,
    required this.latitude,
    required this.longitude,
    required this.status,
    required this.offersClosingDate,
    required this.packages,
  });

  /// Id of the lot.
  final int id;

  /// Name, e.g. "Lotto 2".
  final String name;

  /// Number of homes in the lot.
  final int memberCount;

  /// Total power of the lot in kWp.
  final double totalPowerKwp;

  /// Latitude of the lot, saved in the database.
  final double latitude;

  /// Longitude of the lot, saved in the database.
  final double longitude;

  /// Name of the `LotStatus`: `OPEN` or `CLOSED`.
  final String status;

  /// Last day of the offers.
  final DateTime offersClosingDate;

  /// Packages requested by the members, with their enrollments.
  final List<LotPackage> packages;

  /// Whether the lot accepts offers.
  bool get isOpen => status == 'OPEN';
}

/// A campaign with its lots.
class CampaignLots {
  /// Creates the lots of [campaign].
  const CampaignLots({required this.campaign, required this.lots});

  /// The campaign; [InstallerCampaign.lotCount] is not sent and stays 0.
  final InstallerCampaign campaign;

  /// The lots, in the order they were formed; empty when it has none.
  final List<InstallerLot> lots;
}

/// Reads the campaigns and lots of the installer through the REST API.
class InstallerGUI {
  /// Creates the component on [api], the same client of `UserGUI`, so that
  /// the calls carry the token of the logged-in installer.
  InstallerGUI(this.api);

  /// Path of the campaigns of the installer (`docs/conventions.md` 3.1).
  static const String campaignsPath = '/api/installer/campaigns';

  /// Client of the REST API.
  final ApiClient api;

  /// Returns the company and the operating area of the installer, shown on
  /// the page of the campaigns.
  ///
  /// Throws [ApiException] with the message to show.
  Future<InstallerProfile> getOperatingArea() async {
    final dynamic body = await api.get('/api/installer/profile');
    final dynamic companyName = body is Map ? body['companyName'] : null;
    final dynamic operatingArea = body is Map ? body['operatingArea'] : null;
    if (companyName is! String || operatingArea is! String) {
      throw _badResponse;
    }
    return InstallerProfile(
      companyName: companyName,
      operatingArea: operatingArea,
    );
  }

  /// Returns the open campaigns of the operating area that match
  /// [geoFilter], a province or a municipality; all of them when it is empty
  /// (UC_GI_1, steps 1-2).
  ///
  /// Throws [ApiException]: `INVALID_DATA` on `geoFilter` for a filter that
  /// names no territory or one outside the area (flow 1.a2),
  /// `DATABASE_CONNECTION_ERROR` (flow 2.b1).
  Future<List<InstallerCampaign>> listCampaigns(String geoFilter) async {
    final String filter = geoFilter.trim();
    final String path = filter.isEmpty
        ? campaignsPath
        : '$campaignsPath?geoFilter=${Uri.encodeQueryComponent(filter)}';
    final dynamic body = await api.get(path);
    if (body is! List) {
      throw _badResponse;
    }
    return body.map((dynamic item) => _campaign(item, withLots: true)).toList();
  }

  /// Returns a campaign of the operating area with its lots (UC_GI_1,
  /// steps 3-4).
  ///
  /// Throws [ApiException]: `FORBIDDEN` for a campaign outside the area,
  /// `DATABASE_CONNECTION_ERROR` (flow 2.b1).
  Future<CampaignLots> listLots(int campaignId) async {
    final dynamic body = await api.get('$campaignsPath/$campaignId/lots');
    final dynamic lots = body is Map ? body['lots'] : null;
    if (body is! Map || lots is! List) {
      throw _badResponse;
    }
    return CampaignLots(
      campaign: _campaign(body['campaign'], withLots: false),
      lots: lots.map(_lot).toList(),
    );
  }

  static InstallerCampaign _campaign(dynamic item, {required bool withLots}) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final dynamic name = item['name'];
    final dynamic municipality = item['municipality'];
    final dynamic province = item['province'];
    final DateTime? closingDate = _date(item['closingDate']);
    final dynamic status = item['status'];
    final dynamic lotCount = withLots ? item['lotCount'] : 0;
    if (id is! int ||
        name is! String ||
        municipality is! String ||
        province is! String ||
        closingDate == null ||
        status is! String ||
        lotCount is! int) {
      throw _badResponse;
    }
    return InstallerCampaign(
      id: id,
      name: name,
      municipality: municipality,
      province: province,
      closingDate: closingDate,
      status: status,
      lotCount: lotCount,
    );
  }

  static InstallerLot _lot(dynamic item) {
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
    final DateTime? offersClosingDate = _date(item['offersClosingDate']);
    final dynamic packages = item['packages'];
    if (id is! int ||
        name is! String ||
        memberCount is! int ||
        power is! num ||
        latitude is! num ||
        longitude is! num ||
        status is! String ||
        offersClosingDate == null ||
        packages is! List) {
      throw _badResponse;
    }
    return InstallerLot(
      id: id,
      name: name,
      memberCount: memberCount,
      totalPowerKwp: power.toDouble(),
      latitude: latitude.toDouble(),
      longitude: longitude.toDouble(),
      status: status,
      offersClosingDate: offersClosingDate,
      packages: packages.map(_package).toList(),
    );
  }

  static LotPackage _package(dynamic item) {
    final dynamic name = item is Map ? item['name'] : null;
    final dynamic count = item is Map ? item['count'] : null;
    if (name is! String || count is! int) {
      throw _badResponse;
    }
    return LotPackage(name: name, count: count);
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
