import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/region/region_gui.dart';

/// The installers of the seed data.
const List<InstallerSummary> seedInstallers = [
  InstallerSummary(
    id: 2,
    companyName: 'Fotovoltaica Vesuviana S.r.l.',
    vatNumber: '07345120631',
    certifiedEmail: 'vesuviana@pec.example.com',
    contactPerson: 'Roberto',
    operatingArea: 'Napoli',
  ),
  InstallerSummary(
    id: 1,
    companyName: 'SoleSud S.r.l.',
    vatNumber: '01234567890',
    certifiedEmail: 'solesud@pec.example.com',
    contactPerson: 'Vincenzo',
    operatingArea: 'Campania',
  ),
];

/// Credentials returned by [FakeRegionGui.registerInstaller].
const InstallerRegistered fakeRegistered = InstallerRegistered(
  installerId: 3,
  username: 'solesud@pec.it',
  password: 'Xk7#pQ2m!aR9',
  message: 'Azienda registrata con successo',
);

/// The municipalities of the seed data, by name.
const List<MunicipalitySummary> seedMunicipalities = [
  MunicipalitySummary(
    id: 4,
    name: 'Battipaglia',
    province: 'SA',
    email: 'comune.battipaglia@example.com',
  ),
  MunicipalitySummary(
    id: 1,
    name: 'Cicciano',
    province: 'NA',
    email: 'comune.cicciano@example.com',
  ),
  MunicipalitySummary(
    id: 3,
    name: 'Nola',
    province: 'NA',
    email: 'comune.nola@example.com',
  ),
  MunicipalitySummary(
    id: 2,
    name: 'Ottaviano',
    province: 'NA',
    email: 'comune.ottaviano@example.com',
  ),
];

/// Credentials returned by [FakeRegionGui.createMunicipality].
const MunicipalityRegistered fakeMunicipalityRegistered =
    MunicipalityRegistered(
      municipalityId: 5,
      username: 'comune.pomigliano@pec.it',
      password: 'Mz4!tQ8w#Lp2',
      message: 'Comune registrato con successo',
    );

/// Credentials returned by [FakeRegionGui.regenerateMunicipalityCredentials]
/// for Cicciano (issue #74).
const MunicipalityRegistered fakeMunicipalityNewCredentials =
    MunicipalityRegistered(
      municipalityId: 1,
      username: 'comune.cicciano@example.com',
      password: 'Qr7#vN3x!Kb5',
      message: 'Nuove credenziali generate',
    );

/// [RegionGUI] without a backend: it records the registered installers and
/// answers with [installers] and [fakeRegistered], or throws [registerError]
/// / [listError]. When [pending] is set, [registerInstaller] waits for it.
class FakeRegionGui extends RegionGUI {
  FakeRegionGui({List<InstallerSummary>? installers})
    : installers = installers ?? <InstallerSummary>[],
      super(ApiClient(baseUrl: 'http://localhost'));

  /// Installers returned by [listInstallers].
  final List<InstallerSummary> installers;

  /// Data of every call of [registerInstaller].
  final List<InstallerData> registered = <InstallerData>[];

  /// Error thrown by [registerInstaller], when not null.
  ApiException? registerError;

  /// Error thrown by [listInstallers], when not null.
  ApiException? listError;

  /// What [registerInstaller] waits for, when not null.
  Completer<void>? pending;

  /// How many times [listInstallers] was called.
  int listCalls = 0;

  /// Municipalities returned by [listMunicipalities] (issue #37).
  List<MunicipalitySummary> municipalities = <MunicipalitySummary>[];

  /// Data of every call of [createMunicipality].
  final List<MunicipalityData> created = <MunicipalityData>[];

  /// Error thrown by [createMunicipality], when not null.
  ApiException? createMunicipalityError;

  /// Error thrown by [listMunicipalities], when not null.
  ApiException? listMunicipalitiesError;

  /// What [createMunicipality] waits for, when not null.
  Completer<void>? pendingMunicipality;

  /// How many times [listMunicipalities] was called.
  int listMunicipalitiesCalls = 0;

  /// Id and data of every call of [updateMunicipality] (issue #74).
  final List<(int, MunicipalityData)> updated = <(int, MunicipalityData)>[];

  /// Error thrown by [updateMunicipality], when not null.
  ApiException? updateError;

  /// What [updateMunicipality] waits for, when not null.
  Completer<void>? pendingUpdate;

  /// Id of every call of [regenerateMunicipalityCredentials] (issue #74).
  final List<int> regenerated = <int>[];

  /// Error thrown by [regenerateMunicipalityCredentials], when not null.
  ApiException? regenerateError;

  /// What [regenerateMunicipalityCredentials] waits for, when not null.
  Completer<void>? pendingRegenerate;

  /// Id and new `active` of every call of [disableMunicipality] and
  /// [enableMunicipality] (issue #74).
  final List<(int, bool)> toggled = <(int, bool)>[];

  /// Error thrown by [disableMunicipality] and [enableMunicipality], when
  /// not null.
  ApiException? toggleError;

  /// What [disableMunicipality] and [enableMunicipality] wait for, when not
  /// null.
  Completer<void>? pendingToggle;

  @override
  Future<InstallerRegistered> registerInstaller(InstallerData data) async {
    registered.add(data);
    await pending?.future;
    if (registerError != null) {
      throw registerError!;
    }
    return fakeRegistered;
  }

  @override
  Future<List<InstallerSummary>> listInstallers() async {
    listCalls++;
    if (listError != null) {
      throw listError!;
    }
    return installers;
  }

  @override
  Future<MunicipalityRegistered> createMunicipality(
    MunicipalityData data,
  ) async {
    created.add(data);
    await pendingMunicipality?.future;
    if (createMunicipalityError != null) {
      throw createMunicipalityError!;
    }
    return fakeMunicipalityRegistered;
  }

  @override
  Future<String> updateMunicipality(int id, MunicipalityData data) async {
    updated.add((id, data));
    await pendingUpdate?.future;
    if (updateError != null) {
      throw updateError!;
    }
    return 'Comune aggiornato con successo';
  }

  @override
  Future<MunicipalityRegistered> regenerateMunicipalityCredentials(
    int id,
  ) async {
    regenerated.add(id);
    await pendingRegenerate?.future;
    if (regenerateError != null) {
      throw regenerateError!;
    }
    return fakeMunicipalityNewCredentials;
  }

  @override
  Future<String> disableMunicipality(int id) =>
      _setActive(id, false, 'Comune disabilitato');

  @override
  Future<String> enableMunicipality(int id) =>
      _setActive(id, true, 'Comune riabilitato');

  /// Records the call and, on success, changes [municipalities] as the
  /// backend would, so that the list read again shows the new state.
  Future<String> _setActive(int id, bool active, String message) async {
    toggled.add((id, active));
    await pendingToggle?.future;
    if (toggleError != null) {
      throw toggleError!;
    }
    municipalities = [
      for (final MunicipalitySummary m in municipalities)
        m.id == id
            ? MunicipalitySummary(
                id: m.id,
                name: m.name,
                province: m.province,
                email: m.email,
                active: active,
              )
            : m,
    ];
    return message;
  }

  @override
  Future<List<MunicipalitySummary>> listMunicipalities() async {
    listMunicipalitiesCalls++;
    if (listMunicipalitiesError != null) {
      throw listMunicipalitiesError!;
    }
    return municipalities;
  }
}

/// [UserGUI] without a backend whose logout only clears the session and
/// counts the calls.
class LogoutCounter extends UserGUI {
  LogoutCounter(Session session)
    : super(ApiClient(baseUrl: 'http://localhost'), session);

  /// How many times [logout] was called.
  int logouts = 0;

  @override
  Future<void> logout() async {
    logouts++;
    session
      ..token = null
      ..role = null;
  }
}
