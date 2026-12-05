import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/admin/admin_gui.dart';

/// The region of the seed data.
const RegionSummary seedRegion = RegionSummary(
  id: 1,
  name: 'Regione Campania',
  email: 'regione.campania@example.com',
);

/// Credentials returned by [FakeAdminGui.createRegion].
const RegionRegistered fakeRegistered = RegionRegistered(
  regionId: 2,
  username: 'regione.lazio@example.com',
  password: 'Xk7#pQ2m!aR9',
  message: 'Regione registrata con successo',
);

/// [AdminGUI] without a backend: it records the created regions and answers
/// with [regions] and [fakeRegistered], or throws [createError] /
/// [listError]. When [pending] is set, [createRegion] waits for it.
class FakeAdminGui extends AdminGUI {
  FakeAdminGui({List<RegionSummary>? regions})
    : regions = regions ?? <RegionSummary>[],
      super(ApiClient(baseUrl: 'http://localhost'));

  /// Regions returned by [listRegions].
  final List<RegionSummary> regions;

  /// Data of every call of [createRegion].
  final List<RegionData> created = <RegionData>[];

  /// Error thrown by [createRegion], when not null.
  ApiException? createError;

  /// Error thrown by [listRegions], when not null.
  ApiException? listError;

  /// What [createRegion] waits for, when not null.
  Completer<void>? pending;

  /// How many times [listRegions] was called.
  int listCalls = 0;

  @override
  Future<RegionRegistered> createRegion(RegionData data) async {
    created.add(data);
    await pending?.future;
    if (createError != null) {
      throw createError!;
    }
    return fakeRegistered;
  }

  @override
  Future<List<RegionSummary>> listRegions() async {
    listCalls++;
    if (listError != null) {
      throw listError!;
    }
    return regions;
  }
}
