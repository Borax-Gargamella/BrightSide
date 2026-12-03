/// Calls of the Citizen Management subsystem: registration and ISEE band
/// (RF_GCI_12, RF_GCI_3), properties (RF_GCI_1).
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

/// Registers citizens, changes their ISEE band and keeps their properties
/// through the REST API.
class CitizenGUI {
  /// Creates the component on [api], the same client of `UserGUI`, so that
  /// the calls after the login carry the token.
  CitizenGUI(this.api);

  /// Path of the registration endpoint (`docs/conventions.md` section 3.1).
  static const String registrationPath = '/api/citizen/registration';

  /// Path of the endpoint that changes the ISEE band.
  static const String iseeBandPath = '/api/citizen/profile/isee-band';

  /// Path of the properties of the logged-in citizen (issue #15).
  static const String propertiesPath = '/api/citizen/properties';

  /// Path of the municipalities a citizen can choose for a property.
  static const String municipalitiesPath = '/api/citizen/municipalities';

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
}
