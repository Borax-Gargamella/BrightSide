import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/installer/installer_gui.dart';

/// "Cicciano Solare" of the seed data: open, no lots.
final InstallerCampaign cicciano = InstallerCampaign(
  id: 1,
  name: 'Cicciano Solare',
  municipality: 'Cicciano',
  province: 'NA',
  closingDate: DateTime(2027, 1, 31),
  status: 'OPEN',
);

/// "Ottaviano Solare 2027" of the seed data: open, 3 lots.
final InstallerCampaign ottaviano = InstallerCampaign(
  id: 2,
  name: 'Ottaviano Solare 2027',
  municipality: 'Ottaviano',
  province: 'NA',
  closingDate: DateTime(2027, 3, 31),
  status: 'OPEN',
  lotCount: 3,
);

/// The lots of "Ottaviano Solare 2027" in the seed data.
final List<InstallerLot> ottavianoLots = <InstallerLot>[
  InstallerLot(
    id: 1,
    name: 'Lotto 1',
    memberCount: 8,
    totalPowerKwp: 36,
    latitude: 40.8497,
    longitude: 14.4785,
    status: 'OPEN',
    offersClosingDate: DateTime(2027, 3, 20),
    packages: const <LotPackage>[LotPackage(name: 'Solo impianto', count: 8)],
  ),
  InstallerLot(
    id: 2,
    name: 'Lotto 2',
    memberCount: 12,
    totalPowerKwp: 54,
    latitude: 40.8556,
    longitude: 14.4870,
    status: 'OPEN',
    offersClosingDate: DateTime(2027, 3, 20),
    packages: const <LotPackage>[
      LotPackage(name: 'Solo impianto', count: 5),
      LotPackage(name: 'Impianto + batteria', count: 7),
    ],
  ),
  InstallerLot(
    id: 3,
    name: 'Lotto 3',
    memberCount: 6,
    totalPowerKwp: 27,
    latitude: 40.8440,
    longitude: 14.4690,
    status: 'CLOSED',
    offersClosingDate: DateTime(2027, 3, 20),
    packages: const <LotPackage>[
      LotPackage(name: 'Solo impianto', count: 4),
      LotPackage(name: 'Impianto + batteria', count: 2),
    ],
  ),
];

/// Messages of the backend (`docs/conventions.md` 4.2).
const String invalidFilterMessage =
    'Filtro non valido: «Napolii» non è una Provincia o un Comune della '
    'Campania. Modificare o rimuovere il filtro.';
const String outsideAreaMessage =
    'Il territorio «Salerno» è esterno alla tua area operativa (Provincia di '
    'Napoli). Modificare o rimuovere il filtro.';
const String databaseMessage =
    'Impossibile connettersi al database, riprovare più tardi';

/// [InstallerGUI] without a backend, with the answers of the seed data for
/// Fotovoltaica Vesuviana (area: province of Napoli) and the test plan.
///
/// [listCampaigns] answers "Napolii" with the invalid filter, "Salerno" with
/// the filter outside the area, "Nola" with no campaign, "Ottaviano" with its
/// campaign and an empty filter with both campaigns; [listLots] answers with
/// the lots of [ottaviano] or none. [campaignsError] and [lotsError], when
/// set, are thrown instead.
class FakeInstallerGui extends InstallerGUI {
  FakeInstallerGui() : super(ApiClient(baseUrl: 'http://localhost'));

  /// Filters of every call of [listCampaigns].
  final List<String> filters = <String>[];

  /// Campaign ids of every call of [listLots].
  final List<int> lotRequests = <int>[];

  /// Error thrown by [listCampaigns], when not null.
  ApiException? campaignsError;

  /// Error thrown by [listLots], when not null.
  ApiException? lotsError;

  /// What [listCampaigns] waits for, when not null.
  Completer<void>? pending;

  /// Operating area returned by [getOperatingArea].
  String operatingArea = 'Napoli';

  @override
  Future<InstallerProfile> getOperatingArea() async => InstallerProfile(
    companyName: 'Fotovoltaica Vesuviana S.r.l.',
    operatingArea: operatingArea,
  );

  @override
  Future<List<InstallerCampaign>> listCampaigns(String geoFilter) async {
    final String filter = geoFilter.trim();
    filters.add(filter);
    await pending?.future;
    final ApiException? error = campaignsError;
    if (error != null) {
      throw error;
    }
    return switch (filter.toLowerCase()) {
      'napolii' => throw const ApiException(
        'INVALID_DATA',
        invalidFilterMessage,
        <String>['geoFilter'],
      ),
      'salerno' => throw const ApiException(
        'INVALID_DATA',
        outsideAreaMessage,
        <String>['geoFilter'],
      ),
      'ottaviano' => <InstallerCampaign>[ottaviano],
      'saviano' => <InstallerCampaign>[],
      '' || 'napoli' => <InstallerCampaign>[cicciano, ottaviano],
      _ => <InstallerCampaign>[],
    };
  }

  @override
  Future<CampaignLots> listLots(int campaignId) async {
    lotRequests.add(campaignId);
    final ApiException? error = lotsError;
    if (error != null) {
      throw error;
    }
    return campaignId == ottaviano.id
        ? CampaignLots(campaign: ottaviano, lots: ottavianoLots)
        : CampaignLots(campaign: cicciano, lots: const <InstallerLot>[]);
  }
}
