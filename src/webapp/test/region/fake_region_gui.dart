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
