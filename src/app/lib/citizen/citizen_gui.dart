/// Calls of the Citizen Management subsystem: registration and ISEE band
/// (RF_GCI_12, RF_GCI_3), profile and credentials (RF_GCI_13, RF_GCI_11),
/// properties (RF_GCI_1), yearly consumption
/// (RF_GCI_2), size of the photovoltaic system (RF_GCI_7), energy sheet
/// generation (UC_GCI_15), campaigns of the citizen's municipalities and the
/// enrollments in them (RF_GCI_4, RF_GCI_5).
library;

import 'package:brightside_core/brightside_core.dart';

/// ISEE bands of the `IseeBand` enum and the labels the citizen reads
/// (`docs/conventions.md` section 2.2).
abstract final class IseeBands {
  /// Enum name → label, in increasing order.
  static const Map<String, String> labels = <String, String>{
    'LOW': 'fino a 9.530 €',
    'LOWER_MIDDLE': 'da 9.530 a 20.000 €',
    'UPPER_MIDDLE': 'da 20.000 a 40.000 €',
    'HIGH': 'oltre 40.000 €',
  };

  /// Label of the choice "no band" (null in the API).
  static const String preferNotToSay = 'Preferisco non indicarla';

  /// Label of [band], or [preferNotToSay] when it is null or unknown.
  static String labelOf(String? band) => labels[band] ?? preferNotToSay;
}

/// A property of the citizen, as `GET /api/citizen/properties` returns it
/// (issue #15). The data the citizen has not filled in yet are null.
class PropertyData {
  const PropertyData({
    required this.id,
    required this.address,
    this.municipalityId,
    this.roofType,
    this.roofOrientation,
    this.availableArea,
    this.contractedPower,
    this.annualConsumption,
    this.latitude,
    this.longitude,
  });

  /// Reads a property of the API, or returns null when [json] is not one.
  /// Every key of the response is checked, the coordinates too (PR #55
  /// review).
  static PropertyData? fromJson(Object? json) {
    if (json is! Map) {
      return null;
    }
    final Object? id = json['id'];
    final Object? address = json['address'];
    final Object? municipalityId = json['municipalityId'];
    final Object? roofType = json['roofType'];
    final Object? roofOrientation = json['roofOrientation'];
    if (id is! int ||
        address is! String ||
        (municipalityId != null && municipalityId is! int) ||
        (roofType != null && roofType is! String) ||
        (roofOrientation != null && roofOrientation is! String)) {
      return null;
    }
    final List<Object?> numbers = <Object?>[
      json['availableArea'],
      json['contractedPower'],
      json['annualConsumption'],
      json['latitude'],
      json['longitude'],
    ];
    if (numbers.any((Object? value) => value != null && value is! num)) {
      return null;
    }
    return PropertyData(
      id: id,
      address: address,
      municipalityId: municipalityId as int?,
      roofType: roofType as String?,
      roofOrientation: roofOrientation as String?,
      availableArea: (numbers[0] as num?)?.toDouble(),
      contractedPower: (numbers[1] as num?)?.toDouble(),
      annualConsumption: (numbers[2] as num?)?.toDouble(),
      latitude: (numbers[3] as num?)?.toDouble(),
      longitude: (numbers[4] as num?)?.toDouble(),
    );
  }

  /// Id of the property.
  final int id;

  /// Street and house number.
  final String address;

  /// Id of the municipality of the property; null for a property saved
  /// before the municipality was required (PR #59).
  final int? municipalityId;

  /// "a falda", "piano" or "a shed".
  final String? roofType;

  /// One of the eight compass directions, for example "sud-est".
  final String? roofOrientation;

  /// Roof area available for the panels, in m².
  final double? availableArea;

  /// Contracted power, in kW.
  final double? contractedPower;

  /// Yearly consumption, in kWh (issue #16).
  final double? annualConsumption;

  /// Latitude found by the map service; null when the address was not
  /// geocoded yet.
  final double? latitude;

  /// Longitude found by the map service; null as [latitude].
  final double? longitude;
}

/// The photovoltaic system suggested for a property, as
/// `GET /api/citizen/properties/<id>/plant` returns it (issue #51).
class PlantResult {
  const PlantResult({
    required this.systemSize,
    required this.annualYield,
    required this.estimatedProduction,
    required this.limitedBy,
    this.note,
  });

  /// Reads the answer of the API, or returns null when [json] is not one.
  static PlantResult? fromJson(Object? json) {
    if (json is! Map) {
      return null;
    }
    final Object? size = json['systemSize'];
    final Object? yieldPerKwp = json['annualYield'];
    final Object? production = json['estimatedProduction'];
    final Object? limitedBy = json['limitedBy'];
    final Object? note = json['note'];
    if (size is! num ||
        yieldPerKwp is! num ||
        production is! num ||
        (limitedBy != 'consumption' && limitedBy != 'roof') ||
        (note != null && note is! String)) {
      return null;
    }
    return PlantResult(
      systemSize: size.toDouble(),
      annualYield: yieldPerKwp.toDouble(),
      estimatedProduction: production.toDouble(),
      limitedBy: limitedBy! as String,
      note: note as String?,
    );
  }

  /// Size of the system, in kWp.
  final double systemSize;

  /// Yearly production of 1 kWp on this roof, in kWh.
  final double annualYield;

  /// Yearly production of the suggested system, in kWh.
  final double estimatedProduction;

  /// `consumption` or `roof`: what decided the size.
  final String limitedBy;

  /// "La potenza impegnata potrebbe dover essere aumentata", or null.
  final String? note;
}

/// Allowed values of the roof of a property, the same as the backend
/// (`ROOF_TYPES` and `ROOF_ORIENTATIONS` of `citizen_controller.py`).
abstract final class RoofValues {
  /// Values of `roofType`.
  static const List<String> types = <String>['a falda', 'piano', 'a shed'];

  /// Values of `roofOrientation`.
  static const List<String> orientations = <String>[
    'nord',
    'nord-est',
    'est',
    'sud-est',
    'sud',
    'sud-ovest',
    'ovest',
    'nord-ovest',
  ];
}

/// A municipality the citizen can choose for a property, as
/// `GET /api/citizen/municipalities` returns it (issue #15).
class MunicipalityData {
  const MunicipalityData({
    required this.id,
    required this.name,
    required this.province,
  });

  /// Reads a municipality of the API, or returns null when [json] is not one.
  static MunicipalityData? fromJson(Object? json) {
    if (json is! Map) {
      return null;
    }
    final Object? id = json['id'];
    final Object? name = json['name'];
    final Object? province = json['province'];
    if (id is! int || name is! String || province is! String) {
      return null;
    }
    return MunicipalityData(id: id, name: name, province: province);
  }

  /// Id of the municipality.
  final int id;

  /// Name, for example "Cicciano".
  final String name;

  /// Code of the province, for example "NA".
  final String province;

  /// "Cicciano (NA)".
  String get label => '$name ($province)';
}

/// The data of a property that the citizen fills in the form; null means not
/// filled in (only [address] and [municipalityId] are required).
class PropertyInput {
  const PropertyInput({
    required this.address,
    required this.municipalityId,
    this.roofType,
    this.roofOrientation,
    this.availableArea,
    this.contractedPower,
  });

  /// Street and house number.
  final String address;

  /// Id of the municipality of the property.
  final int municipalityId;

  /// One of [RoofValues.types].
  final String? roofType;

  /// One of [RoofValues.orientations].
  final String? roofOrientation;

  /// Roof area available for the panels, in m².
  final double? availableArea;

  /// Contracted power, in kW.
  final double? contractedPower;

  /// Body of `POST` and `PUT /api/citizen/properties`.
  Map<String, Object?> toJson() => <String, Object?>{
    'address': address,
    'municipalityId': municipalityId,
    'roofType': roofType,
    'roofOrientation': roofOrientation,
    'availableArea': availableArea,
    'contractedPower': contractedPower,
  };
}

/// Statuses of the `CampaignStatus` enum and the labels the citizen reads
/// (`docs/conventions.md` section 2.2).
abstract final class CampaignStatuses {
  /// Enum name → label.
  static const Map<String, String> labels = <String, String>{
    'SCHEDULED': 'Programmata',
    'OPEN': 'Aperta',
    'CANCELLED': 'Annullata',
    'CLOSED': 'Chiusa',
  };

  /// Name of the status of a campaign open to enrollments.
  static const String open = 'OPEN';

  /// Label of [status], or [status] itself when it is unknown.
  static String labelOf(String status) => labels[status] ?? status;
}

/// Package that a campaign admits.
class CampaignPackage {
  /// Creates the package.
  const CampaignPackage({
    required this.id,
    required this.name,
    required this.description,
  });

  /// Reads `{"id", "name", "description"}`.
  factory CampaignPackage.fromJson(Object? json) {
    final Map<String, Object?> map = _map(json);
    return CampaignPackage(
      id: _int(map['id']),
      name: _string(map['name']),
      description: _string(map['description']),
    );
  }

  /// Id of the package.
  final int id;

  /// Name, for example "Solo impianto".
  final String name;

  /// Description of the package.
  final String description;
}

/// Open campaign of one of the citizen's municipalities (RF_GCI_4).
class CitizenCampaign {
  /// Creates the campaign.
  const CitizenCampaign({
    required this.id,
    required this.name,
    required this.municipalityId,
    required this.municipality,
    required this.province,
    required this.openingDate,
    required this.closingDate,
    required this.minEnrollments,
    required this.enrollmentCount,
    required this.status,
    required this.packages,
  });

  /// Reads a campaign of `GET /api/citizen/campaigns`.
  factory CitizenCampaign.fromJson(Object? json) {
    final Map<String, Object?> map = _map(json);
    final Object? packages = map['packages'];
    if (packages is! List) {
      throw _invalidResponse;
    }
    return CitizenCampaign(
      id: _int(map['id']),
      name: _string(map['name']),
      municipalityId: _int(map['municipalityId']),
      municipality: _string(map['municipality']),
      province: _string(map['province']),
      openingDate: _date(map['openingDate']),
      closingDate: _date(map['closingDate']),
      minEnrollments: _int(map['minEnrollments']),
      enrollmentCount: _int(map['enrollmentCount']),
      status: _string(map['status']),
      packages: packages.map(CampaignPackage.fromJson).toList(),
    );
  }

  /// Id of the campaign.
  final int id;

  /// Name of the campaign.
  final String name;

  /// Id of the municipality that published it.
  final int municipalityId;

  /// Name of the municipality, for example "Cicciano".
  final String municipality;

  /// Code of the province, for example "NA".
  final String province;

  /// First day of enrollments.
  final DateTime openingDate;

  /// Last day of enrollments.
  final DateTime closingDate;

  /// Threshold of enrollments.
  final int minEnrollments;

  /// Active enrollments so far.
  final int enrollmentCount;

  /// Name of the `CampaignStatus`.
  final String status;

  /// Packages admitted by the campaign.
  final List<CampaignPackage> packages;

  /// Whether a citizen can still join it.
  bool get isOpen => status == CampaignStatuses.open;

  /// "Comune di Cicciano (NA)".
  String get municipalityLabel => 'Comune di $municipality ($province)';

  /// "42/50".
  String get enrollmentsLabel => '$enrollmentCount/$minEnrollments';

  /// "Solo impianto, Impianto + batteria".
  String get packageNames =>
      packages.map((CampaignPackage package) => package.name).join(', ');
}

/// Energy sheet of one of the citizen's properties (RF_GCI_5).
class EnergySheetSummary {
  /// Creates the summary.
  const EnergySheetSummary({
    required this.id,
    required this.generationDate,
    required this.systemSize,
    required this.address,
    this.propertyId,
    this.annualConsumption,
    this.municipalityId,
    this.municipality,
    this.province,
  });

  /// Reads a sheet of `GET /api/citizen/energy-sheets`.
  ///
  /// Every key of the response is checked, also `propertyId` and `recZone`,
  /// which the app does not show (PR #64 review).
  factory EnergySheetSummary.fromJson(Object? json) {
    final Map<String, Object?> map = _map(json);
    final Object? consumption = map['annualConsumption'];
    final Object? municipalityId = map['municipalityId'];
    final Object? municipality = map['municipality'];
    final Object? province = map['province'];
    final Object? recZone = map['recZone'];
    if (map['propertyId'] is! int ||
        (recZone != null && recZone is! String) ||
        (consumption != null && consumption is! num) ||
        (municipalityId != null && municipalityId is! int) ||
        (municipality != null && municipality is! String) ||
        (province != null && province is! String)) {
      throw _invalidResponse;
    }
    return EnergySheetSummary(
      id: _int(map['id']),
      generationDate: _date(map['generationDate']),
      systemSize: _number(map['systemSize']),
      address: _string(map['address']),
      propertyId: map['propertyId']! as int,
      annualConsumption: (consumption as num?)?.toDouble(),
      municipalityId: municipalityId as int?,
      municipality: municipality as String?,
      province: province as String?,
    );
  }

  /// Id of the sheet.
  final int id;

  /// Day the sheet was generated.
  final DateTime generationDate;

  /// Recommended size of the system, in kWp.
  final double systemSize;

  /// Address of the property.
  final String address;

  /// Id of the property of the sheet (issue #48: the sheets of a property in
  /// its details). Always set by [EnergySheetSummary.fromJson]; null only for
  /// a summary built without the API.
  final int? propertyId;

  /// Annual consumption of the property, in kWh; null when not filled in.
  final double? annualConsumption;

  /// Id of the municipality of the property; null when it has none.
  final int? municipalityId;

  /// Name of the municipality of the property.
  final String? municipality;

  /// Code of the province of the property.
  final String? province;
}

/// Outcome of `POST /api/citizen/enrollments` (RF_GCI_5).
class EnrollmentOutcome {
  /// Creates the outcome.
  const EnrollmentOutcome({
    required this.enrollmentId,
    required this.enrollmentCount,
    required this.message,
  });

  /// Id of the new enrollment.
  final int enrollmentId;

  /// Active enrollments of the campaign, the new one included.
  final int enrollmentCount;

  /// Success message of the API.
  final String message;
}

/// Summary of the data of a property before its energy sheet is generated
/// (UC_GCI_15, step 2), as
/// `GET /api/citizen/properties/<id>/energy-sheet/summary` returns it.
class SheetGenerationSummary {
  /// Creates the summary.
  const SheetGenerationSummary({required this.propertyData});

  /// Reads `{"propertyData": {...}}`, or returns null when [json] is not one.
  static SheetGenerationSummary? fromJson(Object? json) {
    if (json is! Map) {
      return null;
    }
    final PropertyData? data = PropertyData.fromJson(json['propertyData']);
    return data == null ? null : SheetGenerationSummary(propertyData: data);
  }

  /// Address, roof type and orientation, available area, contracted power
  /// and annual consumption of the property, all filled in.
  final PropertyData propertyData;
}

/// Outcome of `POST /api/citizen/properties/<id>/energy-sheet` (UC_GCI_15,
/// step 4).
class EnergySheetSaved {
  /// Creates the outcome.
  const EnergySheetSaved({required this.energySheetId, required this.message});

  /// Id of the new energy sheet.
  final int energySheetId;

  /// "Scheda energetica salvata con successo".
  final String message;
}

/// An energy sheet of the citizen, as `GET /api/citizen/energy-sheets/<id>`
/// returns it (issue #48).
class EnergySheetDetails {
  /// Creates the sheet.
  const EnergySheetDetails({
    required this.id,
    required this.generationDate,
    required this.systemSize,
    required this.propertyId,
    required this.address,
    this.batteryBenefit,
    this.incentives,
    this.recZone,
  });

  /// Reads a sheet of the API; every key is checked.
  factory EnergySheetDetails.fromJson(Object? json) {
    final Map<String, Object?> map = _map(json);
    final List<Object?> texts = <Object?>[
      map['batteryBenefit'],
      map['incentives'],
      map['recZone'],
    ];
    if (texts.any((Object? value) => value != null && value is! String)) {
      throw _invalidResponse;
    }
    return EnergySheetDetails(
      id: _int(map['id']),
      generationDate: _date(map['generationDate']),
      systemSize: _number(map['systemSize']),
      propertyId: _int(map['propertyId']),
      address: _string(map['address']),
      batteryBenefit: texts[0] as String?,
      incentives: texts[1] as String?,
      recZone: texts[2] as String?,
    );
  }

  /// Id of the sheet.
  final int id;

  /// Day the sheet was generated.
  final DateTime generationDate;

  /// Recommended size of the system, in kWp.
  final double systemSize;

  /// Id of the property of the sheet.
  final int propertyId;

  /// Address of the property.
  final String address;

  /// Benefit of a battery; null when not available.
  final String? batteryBenefit;

  /// Incentives the citizen can ask for; null when not available.
  final String? incentives;

  /// Zone of the renewable energy community; null when not available.
  final String? recZone;
}

/// The profile of the citizen, as `GET /api/citizen/profile` returns it
/// (RF_GCI_13, issue #49).
class CitizenProfile {
  /// Creates the profile.
  const CitizenProfile({
    required this.firstName,
    required this.lastName,
    required this.email,
    this.iseeBand,
  });

  /// Reads the profile of the API, or returns null when [json] is not one.
  static CitizenProfile? fromJson(Map<dynamic, dynamic> json) {
    final Object? firstName = json['firstName'];
    final Object? lastName = json['lastName'];
    final Object? email = json['email'];
    final Object? iseeBand = json['iseeBand'];
    if (firstName is! String ||
        lastName is! String ||
        email is! String ||
        (iseeBand != null && iseeBand is! String)) {
      return null;
    }
    return CitizenProfile(
      firstName: firstName,
      lastName: lastName,
      email: email,
      iseeBand: iseeBand as String?,
    );
  }

  /// First name.
  final String firstName;

  /// Last name.
  final String lastName;

  /// E-mail, which is also the username.
  final String email;

  /// Name of the `IseeBand`, such as `LOW`; null when the citizen prefers not
  /// to say.
  final String? iseeBand;
}

/// Date as the citizen reads it: `GG/MM/AAAA` (`docs/conventions.md` 3.3).
String formatDate(DateTime date) =>
    '${date.day.toString().padLeft(2, '0')}/'
    '${date.month.toString().padLeft(2, '0')}/'
    '${date.year}';

/// Registers citizens, changes their ISEE band, profile and credentials,
/// keeps their properties and joins them to the campaigns of their
/// municipalities through the REST API.
class CitizenGUI {
  /// Creates the component on [api], the same client of `UserGUI`, so that
  /// the calls after the login carry the token.
  CitizenGUI(this.api);

  /// Path of the registration endpoint (`docs/conventions.md` section 3.1).
  static const String registrationPath = '/api/citizen/registration';

  /// Path of the endpoint that changes the ISEE band.
  static const String iseeBandPath = '/api/citizen/profile/isee-band';

  /// Path of the profile of the logged-in citizen (RF_GCI_13, issue #49).
  static const String profilePath = '/api/citizen/profile';

  /// Path of the endpoint that changes e-mail and password (RF_GCI_11).
  static const String credentialsPath = '/api/citizen/credentials';

  /// Path of the properties of the logged-in citizen (issue #15).
  static const String propertiesPath = '/api/citizen/properties';

  /// Path of the municipalities a citizen can choose for a property.
  static const String municipalitiesPath = '/api/citizen/municipalities';

  /// Path of the campaigns of the citizen's municipalities (RF_GCI_4).
  static const String campaignsPath = '/api/citizen/campaigns';

  /// Path of the enrollments of the citizen (RF_GCI_5).
  static const String enrollmentsPath = '/api/citizen/enrollments';

  /// Path of the energy sheets of the citizen (RF_GCI_5).
  static const String energySheetsPath = '/api/citizen/energy-sheets';

  /// Client of the REST API.
  final ApiClient api;

  /// Registers a citizen and returns the id of the new citizen.
  ///
  /// [iseeBand] is a key of [IseeBands.labels], or null when the citizen
  /// prefers not to say. Throws [ApiException]: `INVALID_DATA` with the
  /// invalid `fields`, `CONFLICT` when the e-mail is already registered.
  Future<int> register({
    required String firstName,
    required String lastName,
    required String email,
    required String password,
    String? iseeBand,
  }) async {
    final dynamic body = await api.post(registrationPath, <String, Object?>{
      'firstName': firstName,
      'lastName': lastName,
      'email': email,
      'password': password,
      'iseeBand': iseeBand,
    });
    final dynamic citizenId = body is Map ? body['citizenId'] : null;
    if (citizenId is! int) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    return citizenId;
  }

  /// Changes the ISEE band of the logged-in citizen and returns the saved
  /// one (null for "Preferisco non indicarla").
  ///
  /// Throws [ApiException] with the message to show.
  Future<String?> updateIseeBand(String? band) async {
    final dynamic body = await api.put(iseeBandPath, <String, Object?>{
      'iseeBand': band,
    });
    final dynamic saved = body is Map ? body['iseeBand'] : null;
    if (body is! Map || (saved != null && saved is! String)) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    return saved as String?;
  }

  /// Returns the profile of the logged-in citizen (RF_GCI_13).
  ///
  /// Throws [ApiException] with the message to show.
  Future<CitizenProfile> getProfile() async {
    final dynamic body = await api.get(profilePath);
    final CitizenProfile? profile = body is Map
        ? CitizenProfile.fromJson(body)
        : null;
    if (profile == null) {
      throw _invalidResponse;
    }
    return profile;
  }

  /// Changes the first and last name of the logged-in citizen and returns
  /// the message to show (RF_GCI_13).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the invalid `fields`.
  Future<String> updateProfile({
    required String firstName,
    required String lastName,
  }) async {
    final dynamic body = await api.put(profilePath, <String, Object?>{
      'firstName': firstName,
      'lastName': lastName,
    });
    return _message(body);
  }

  /// Changes the e-mail, the password or both of the logged-in citizen and
  /// returns the message to show (RF_GCI_11).
  ///
  /// [newPassword] and [newEmail] are null when they do not change. Throws
  /// [ApiException]: `INVALID_DATA` on `currentPassword` (also when it is
  /// wrong), `newPassword` or `newEmail`; `CONFLICT` on `newEmail` when the
  /// e-mail is already registered.
  Future<String> updateCredentials({
    required String currentPassword,
    String? newPassword,
    String? newEmail,
  }) async {
    final dynamic body = await api.put(credentialsPath, <String, Object?>{
      'currentPassword': currentPassword,
      'newPassword': newPassword,
      'newEmail': newEmail,
    });
    return _message(body);
  }

  /// Returns the properties of the logged-in citizen, in the order they were
  /// added (RF_GCI_1).
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<PropertyData>> listProperties() async {
    final dynamic body = await api.get(propertiesPath);
    if (body is! List) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    final List<PropertyData?> properties = body
        .map(PropertyData.fromJson)
        .toList();
    if (properties.contains(null)) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    return properties.cast<PropertyData>();
  }

  /// Adds a property for the logged-in citizen and returns it as saved, with
  /// its id (RF_GCI_1).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the invalid `fields`, also
  /// when the address is not found; the message to show otherwise.
  Future<PropertyData> addProperty(PropertyInput data) async =>
      _property(await api.post(propertiesPath, data.toJson()));

  /// Changes the property [id] and returns it as saved (RF_GCI_1).
  ///
  /// Throws [ApiException] like [addProperty].
  Future<PropertyData> updateProperty(int id, PropertyInput data) async =>
      _property(await api.put('$propertiesPath/$id', data.toJson()));

  /// Deletes the property [id] (RF_GCI_1).
  ///
  /// Throws [ApiException] with the message to show.
  Future<void> removeProperty(int id) async {
    await api.delete('$propertiesPath/$id');
  }

  /// Path of the yearly consumption of the property [propertyId] (issue #16).
  static String consumptionPath(int propertyId) =>
      '$propertiesPath/$propertyId/consumption';

  /// Saves the yearly consumption of a property, in kWh, and returns the
  /// property with the new value (RF_GCI_2).
  ///
  /// Throws [ApiException]: `INVALID_DATA` on `annualConsumption` for a value
  /// that is not > 0 and <= 100,000; `FORBIDDEN` or `NOT_FOUND` for a
  /// property the citizen cannot change; the system error for a response
  /// that is not a property or has no consumption, since it was just saved
  /// (PR #57 review).
  Future<PropertyData> updateConsumption(int propertyId, double value) async {
    final PropertyData property = _property(
      await api.put(consumptionPath(propertyId), <String, Object?>{
        'annualConsumption': value,
      }),
    );
    if (property.annualConsumption == null) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    return property;
  }

  /// Path of the photovoltaic system of the property [propertyId] (issue #51).
  static String plantPath(int propertyId) =>
      '$propertiesPath/$propertyId/plant';

  /// Returns the photovoltaic system suggested for a property (RF_GCI_7).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the missing data in `fields`
  /// (camelCase), `EXTERNAL_SERVICE_ERROR` when PVGIS does not answer.
  Future<PlantResult> calculatePlant(int propertyId) async {
    final PlantResult? result = PlantResult.fromJson(
      await api.get(plantPath(propertyId)),
    );
    if (result == null) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    return result;
  }

  /// Path of the summary before the energy sheet of the property
  /// [propertyId] (issue #48).
  static String sheetSummaryPath(int propertyId) =>
      '$propertiesPath/$propertyId/energy-sheet/summary';

  /// Path that generates the energy sheet of the property [propertyId].
  static String sheetGenerationPath(int propertyId) =>
      '$propertiesPath/$propertyId/energy-sheet';

  /// Returns the data of a property before its energy sheet is generated
  /// (UC_GCI_15, steps 1-2).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the missing data in `fields`
  /// (camelCase, flow 2.a1), `FORBIDDEN` or `NOT_FOUND` for a property the
  /// citizen cannot use.
  Future<SheetGenerationSummary> startSheetGeneration(int propertyId) async {
    final SheetGenerationSummary? summary = SheetGenerationSummary.fromJson(
      await api.get(sheetSummaryPath(propertyId)),
    );
    if (summary == null) {
      throw _invalidResponse;
    }
    return summary;
  }

  /// Generates and saves the energy sheet of a property (UC_GCI_15, step 4).
  ///
  /// Throws [ApiException]: `INVALID_DATA` with the missing data in `fields`,
  /// `DATA_PERSISTENCE_ERROR` (flow 4.b1), `EXTERNAL_SERVICE_ERROR` when
  /// PVGIS does not answer.
  Future<EnergySheetSaved> generateEnergySheet(int propertyId) async {
    final dynamic body = await api.post(
      sheetGenerationPath(propertyId),
      <String, Object?>{},
    );
    return _parse(() {
      final Map<String, Object?> map = _map(body);
      return EnergySheetSaved(
        energySheetId: _int(map['energySheetId']),
        message: _string(map['message']),
      );
    });
  }

  /// Returns the energy sheet [id] of the citizen (issue #48).
  ///
  /// Throws [ApiException]: `FORBIDDEN` or `NOT_FOUND` for a sheet the
  /// citizen cannot read.
  Future<EnergySheetDetails> getEnergySheet(int id) async {
    final dynamic body = await api.get('$energySheetsPath/$id');
    return _parse(() => EnergySheetDetails.fromJson(body));
  }

  /// Returns the municipalities a citizen can choose for a property.
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<MunicipalityData>> listMunicipalities() async {
    final dynamic body = await api.get(municipalitiesPath);
    final List<MunicipalityData?> municipalities = body is List
        ? body.map(MunicipalityData.fromJson).toList()
        : <MunicipalityData?>[null];
    if (municipalities.contains(null)) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    return municipalities.cast<MunicipalityData>();
  }

  /// Reads the property the API saved, or throws the system error.
  static PropertyData _property(dynamic body) {
    final PropertyData? property = PropertyData.fromJson(body);
    if (property == null) {
      throw const ApiException(
        ApiClient.internalErrorCode,
        ApiClient.systemErrorMessage,
      );
    }
    return property;
  }

  /// Returns the open campaigns of the municipalities of the citizen's
  /// properties (RF_GCI_4).
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<CitizenCampaign>> listCampaigns() async {
    final dynamic body = await api.get(campaignsPath);
    return _list(body, CitizenCampaign.fromJson);
  }

  /// Returns the campaign [id], with its status and enrollments up to date.
  ///
  /// Throws [ApiException]: `FORBIDDEN` when it is no longer available.
  Future<CitizenCampaign> getCampaign(int id) async {
    final dynamic body = await api.get('$campaignsPath/$id');
    return _parse(() => CitizenCampaign.fromJson(body));
  }

  /// Joins the campaign [campaignId] with [packageId] and the energy sheet
  /// [energySheetId] (RF_GCI_5).
  ///
  /// Throws [ApiException]: `INVALID_DATA` or `CONFLICT` with the `fields`
  /// to highlight, `FORBIDDEN` for a campaign no longer available.
  Future<EnrollmentOutcome> joinCampaign({
    required int campaignId,
    required int packageId,
    required int energySheetId,
  }) async {
    final dynamic body = await api.post(enrollmentsPath, <String, Object?>{
      'campaignId': campaignId,
      'packageId': packageId,
      'energySheetId': energySheetId,
    });
    return _parse(() {
      final Map<String, Object?> map = _map(body);
      return EnrollmentOutcome(
        enrollmentId: _int(map['enrollmentId']),
        enrollmentCount: _int(map['enrollmentCount']),
        message: _string(map['message']),
      );
    });
  }

  /// Returns the energy sheets of the citizen's properties, the latest first.
  ///
  /// Throws [ApiException] with the message to show.
  Future<List<EnergySheetSummary>> listEnergySheets() async {
    final dynamic body = await api.get(energySheetsPath);
    return _list(body, EnergySheetSummary.fromJson);
  }
}

/// Error of a response that does not have the expected shape.
const ApiException _invalidResponse = ApiException(
  ApiClient.internalErrorCode,
  ApiClient.systemErrorMessage,
);

/// Runs [read], turning a malformed response into [_invalidResponse].
T _parse<T>(T Function() read) {
  try {
    return read();
  } on ApiException {
    rethrow;
  } on Object {
    throw _invalidResponse;
  }
}

/// Reads the `message` of an answer.
String _message(Object? body) {
  final Object? message = body is Map ? body['message'] : null;
  if (message is! String) {
    throw _invalidResponse;
  }
  return message;
}

/// Reads a JSON array with [read].
List<T> _list<T>(Object? body, T Function(Object?) read) {
  if (body is! List) {
    throw _invalidResponse;
  }
  return _parse(() => body.map(read).toList());
}

Map<String, Object?> _map(Object? json) {
  if (json is! Map<String, Object?>) {
    throw _invalidResponse;
  }
  return json;
}

int _int(Object? value) {
  if (value is! int) {
    throw _invalidResponse;
  }
  return value;
}

double _number(Object? value) {
  if (value is! num) {
    throw _invalidResponse;
  }
  return value.toDouble();
}

String _string(Object? value) {
  if (value is! String) {
    throw _invalidResponse;
  }
  return value;
}

DateTime _date(Object? value) {
  final DateTime? date = value is String ? DateTime.tryParse(value) : null;
  if (date == null) {
    throw _invalidResponse;
  }
  return date;
}
