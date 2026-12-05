/// Calls of the Installer Management subsystem: the open campaigns of the
/// installer's operating area and their lots (RF_GI_1, UC_GI_1), and the
/// offer of the installer for a lot (RF_GI_2, UC_GI_2).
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

/// Labels of the offer statuses (`docs/conventions.md` section 2.2).
abstract final class OfferStatuses {
  /// Name of the `OfferStatus` → label.
  static const Map<String, String> labels = <String, String>{
    'SUBMITTED': 'Presentata',
    'WITHDRAWN': 'Ritirata',
  };

  /// Label of [status], or [status] itself when it is unknown.
  static String labelOf(String status) => labels[status] ?? status;
}

/// The lot shown above the offer form (UC_GI_2, step 2).
class OfferLot {
  /// Creates the summary of the lot.
  const OfferLot({
    required this.id,
    required this.name,
    required this.campaign,
    required this.municipality,
    required this.memberCount,
    required this.totalPowerKwp,
    required this.packages,
    required this.offersClosingDate,
  });

  /// Id of the lot.
  final int id;

  /// Name, e.g. "Lotto 2".
  final String name;

  /// Name of the campaign of the lot.
  final String campaign;

  /// Name of the municipality of the campaign.
  final String municipality;

  /// Number of homes in the lot.
  final int memberCount;

  /// Total power of the lot in kWp.
  final double totalPowerKwp;

  /// Names of the packages requested by the members.
  final List<String> packages;

  /// Last day of the offers.
  final DateTime offersClosingDate;
}

/// The offer of the logged-in installer for a lot.
class InstallerOffer {
  /// Creates the offer.
  const InstallerOffer({
    required this.id,
    required this.lotId,
    required this.pricePerKwp,
    required this.warrantyYears,
    required this.installationDays,
    required this.status,
  });

  /// Id of the offer.
  final int id;

  /// Id of the lot.
  final int lotId;

  /// Price per kWp, in euro.
  final double pricePerKwp;

  /// Years of warranty.
  final int warrantyYears;

  /// Days to install the plants.
  final int installationDays;

  /// Name of the `OfferStatus`: `SUBMITTED` or `WITHDRAWN`.
  final String status;
}

/// What the offer form of a lot opens with (UC_GI_2, step 2).
class OfferForm {
  /// Creates the start of the form of [lot].
  const OfferForm({required this.lot, this.offer, this.message});

  /// The lot of the offer.
  final OfferLot lot;

  /// The offer the installer already submitted (flow 2.a1), or null.
  final InstallerOffer? offer;

  /// Message of flow 2.a1, or null.
  final String? message;

  /// Whether the installer already submitted an offer for the lot.
  bool get alreadySubmitted => offer != null;
}

/// The data typed in the offer form (UC_GI_2, step 3).
///
/// A value is a number when the text is one, null when the field is empty,
/// and the text itself otherwise: the backend checks every field and lists
/// the wrong ones (flow 4.a1).
class OfferInput {
  /// Creates the data of the form.
  const OfferInput({
    required this.pricePerKwp,
    required this.warrantyYears,
    required this.installationDays,
  });

  /// Reads the texts of the form. The price accepts the Italian comma and
  /// the thousands dot: "1.400" and "1400,50".
  factory OfferInput.fromText({
    required String pricePerKwp,
    required String warrantyYears,
    required String installationDays,
  }) => OfferInput(
    pricePerKwp: _price(pricePerKwp),
    warrantyYears: _whole(warrantyYears),
    installationDays: _whole(installationDays),
  );

  /// Price per kWp, in euro.
  final Object? pricePerKwp;

  /// Years of warranty.
  final Object? warrantyYears;

  /// Days to install the plants.
  final Object? installationDays;

  /// JSON keys of the fields, in the order of the form.
  static const List<String> fields = <String>[
    'pricePerKwp',
    'warrantyYears',
    'installationDays',
  ];

  /// Keys of the fields that are empty, not finite numbers or not > 0; the
  /// years and days must also be whole numbers. The backend checks them again.
  List<String> get invalidFields => <String>[
    if (!_positive(pricePerKwp)) 'pricePerKwp',
    if (!_positive(warrantyYears) || warrantyYears is! int) 'warrantyYears',
    if (!_positive(installationDays) || installationDays is! int)
      'installationDays',
  ];

  /// The body of the request (`docs/conventions.md` 3.2).
  Map<String, Object?> toJson() => <String, Object?>{
    'pricePerKwp': pricePerKwp,
    'warrantyYears': warrantyYears,
    'installationDays': installationDays,
  };

  static bool _positive(Object? value) =>
      value is num && value.isFinite && value > 0;

  static Object? _price(String text) {
    final String value = text.trim().replaceAll(' ', '');
    if (value.isEmpty) {
      return null;
    }
    final String number = value.contains(',')
        ? value.replaceAll('.', '').replaceAll(',', '.')
        : RegExp(r'^\d{1,3}(\.\d{3})+$').hasMatch(value)
        ? value.replaceAll('.', '')
        : value;
    return num.tryParse(number) ?? value;
  }

  static Object? _whole(String text) {
    final String value = text.trim();
    if (value.isEmpty) {
      return null;
    }
    return int.tryParse(value) ??
        num.tryParse(value.replaceAll(',', '.')) ??
        value;
  }
}

/// The offer saved by the backend and the message to show.
class OfferOutcome {
  /// Creates the outcome.
  const OfferOutcome({required this.offer, required this.message});

  /// The offer as saved.
  final InstallerOffer offer;

  /// "Offerta presentata con successo" and the like.
  final String message;
}

/// Reads the campaigns and lots of the installer through the REST API, and
/// submits, changes and withdraws its offers.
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

  /// Path of the offer of the installer for the lot [lotId]
  /// (`docs/conventions.md` 3.1).
  static String offerPath(int lotId) => '/api/installer/lots/$lotId/offer';

  /// Opens the offer form of the lot [lotId] (UC_GI_2, step 2): its summary
  /// and, when the installer already submitted one, the offer (flow 2.a1).
  ///
  /// Throws [ApiException]: `CONFLICT` for a lot no longer open (flow 2.b1),
  /// `FORBIDDEN` for a lot outside the operating area.
  Future<OfferForm> startOfferSubmission(int lotId) async {
    final dynamic body = await api.get(offerPath(lotId));
    if (body is! Map) {
      throw _badResponse;
    }
    final dynamic offer = body['offer'];
    final dynamic message = body['message'];
    if (message is! String?) {
      throw _badResponse;
    }
    return OfferForm(
      lot: _offerLot(body['lot']),
      offer: offer == null ? null : _offer(offer),
      message: message,
    );
  }

  /// Submits the offer [input] for the lot [lotId] (UC_GI_2, steps 6-7).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the wrong fields (flow 4.a1),
  /// `CONFLICT` when the deadline has passed (4.b1) or the offer was already
  /// submitted (2.a1), `PERSISTENCE_ERROR` (7.a1).
  Future<OfferOutcome> submitOffer(int lotId, OfferInput input) async =>
      _outcome(await api.post(offerPath(lotId), input.toJson()));

  /// Changes the submitted offer of the lot [lotId], before the deadline
  /// (RF_GI_2). Throws [ApiException] as [submitOffer].
  Future<OfferOutcome> updateOffer(int lotId, OfferInput input) async =>
      _outcome(await api.put(offerPath(lotId), input.toJson()));

  /// Withdraws the submitted offer of the lot [lotId], before the deadline
  /// (RF_GI_2). Throws [ApiException]: `CONFLICT` after the deadline.
  Future<OfferOutcome> withdrawOffer(int lotId) async =>
      _outcome(await api.delete(offerPath(lotId)));

  static OfferOutcome _outcome(dynamic body) {
    final dynamic message = body is Map ? body['message'] : null;
    if (body is! Map || message is! String) {
      throw _badResponse;
    }
    return OfferOutcome(offer: _offer(body['offer']), message: message);
  }

  static OfferLot _offerLot(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final dynamic name = item['name'];
    final dynamic campaign = item['campaign'];
    final dynamic municipality = item['municipality'];
    final dynamic memberCount = item['memberCount'];
    final dynamic power = item['totalPowerKwp'];
    final dynamic packages = item['packages'];
    final DateTime? offersClosingDate = _date(item['offersClosingDate']);
    if (id is! int ||
        name is! String ||
        campaign is! String ||
        municipality is! String ||
        memberCount is! int ||
        power is! num ||
        packages is! List ||
        packages.any((dynamic package) => package is! String) ||
        offersClosingDate == null) {
      throw _badResponse;
    }
    return OfferLot(
      id: id,
      name: name,
      campaign: campaign,
      municipality: municipality,
      memberCount: memberCount,
      totalPowerKwp: power.toDouble(),
      packages: packages.cast<String>(),
      offersClosingDate: offersClosingDate,
    );
  }

  static InstallerOffer _offer(dynamic item) {
    if (item is! Map) {
      throw _badResponse;
    }
    final dynamic id = item['id'];
    final dynamic lotId = item['lotId'];
    final dynamic price = item['pricePerKwp'];
    final dynamic warrantyYears = item['warrantyYears'];
    final dynamic installationDays = item['installationDays'];
    final dynamic status = item['status'];
    if (id is! int ||
        lotId is! int ||
        price is! num ||
        warrantyYears is! int ||
        installationDays is! int ||
        status is! String) {
      throw _badResponse;
    }
    return InstallerOffer(
      id: id,
      lotId: lotId,
      pricePerKwp: price.toDouble(),
      warrantyYears: warrantyYears,
      installationDays: installationDays,
      status: status,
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
