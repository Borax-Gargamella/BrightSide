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
const String deadlineMessage =
    'Il termine per la presentazione delle offerte è scaduto';
const String alreadySubmittedMessage =
    "Hai già presentato un'offerta per questo lotto. Puoi modificarla o "
    'ritirarla fino alla chiusura';
const String submittedMessage = 'Offerta presentata con successo';
const String updatedMessage = 'Offerta modificata con successo';
const String withdrawnMessage = 'Offerta ritirata con successo';
const String saveFailedMessage =
    "Impossibile salvare l'offerta, riprovare più tardi";

/// [InstallerGUI] without a backend, with the answers of the seed data for
/// Fotovoltaica Vesuviana (area: province of Napoli) and the test plan.
///
/// [listCampaigns] answers "Napolii" with the invalid filter, "Salerno" with
/// the filter outside the area, "Nola" with no campaign, "Ottaviano" with its
/// campaign and an empty filter with both campaigns; [listLots] answers with
/// the lots of [ottaviano] or none. [campaignsError] and [lotsError], when
/// set, are thrown instead.
///
/// The offers (UC_GI_2) are kept in [offers], by lot id: [startOfferSubmission]
/// throws [startError] when set, [submitOffer], [updateOffer] and
/// [withdrawOffer] throw [saveError]; every call is in [offerCalls].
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

  /// Submitted offers of the installer, by lot id.
  final Map<int, InstallerOffer> offers = <int, InstallerOffer>{};

  /// Calls of the offer methods: "start 2", "submit 2", "update 2",
  /// "withdraw 2".
  final List<String> offerCalls = <String>[];

  /// Inputs of every [submitOffer] and [updateOffer].
  final List<OfferInput> inputs = <OfferInput>[];

  /// Error thrown by [startOfferSubmission], when not null.
  ApiException? startError;

  /// Error thrown by the saves, when not null.
  ApiException? saveError;

  @override
  Future<OfferForm> startOfferSubmission(int lotId) async {
    offerCalls.add('start $lotId');
    final ApiException? error = startError;
    if (error != null) {
      throw error;
    }
    final InstallerLot lot = ottavianoLots.firstWhere(
      (InstallerLot lot) => lot.id == lotId,
    );
    final InstallerOffer? offer = offers[lotId];
    return OfferForm(
      lot: OfferLot(
        id: lot.id,
        name: lot.name,
        campaign: ottaviano.name,
        municipality: ottaviano.municipality,
        memberCount: lot.memberCount,
        totalPowerKwp: lot.totalPowerKwp,
        packages: lot.packages.map((LotPackage p) => p.name).toList(),
        offersClosingDate: lot.offersClosingDate,
      ),
      offer: offer,
      message: offer == null ? null : alreadySubmittedMessage,
    );
  }

  @override
  Future<OfferOutcome> submitOffer(int lotId, OfferInput input) =>
      _save('submit', lotId, input, submittedMessage);

  @override
  Future<OfferOutcome> updateOffer(int lotId, OfferInput input) =>
      _save('update', lotId, input, updatedMessage);

  @override
  Future<OfferOutcome> withdrawOffer(int lotId) async {
    offerCalls.add('withdraw $lotId');
    final ApiException? error = saveError;
    if (error != null) {
      throw error;
    }
    final InstallerOffer offer = offers.remove(lotId)!;
    return OfferOutcome(
      offer: InstallerOffer(
        id: offer.id,
        lotId: lotId,
        pricePerKwp: offer.pricePerKwp,
        warrantyYears: offer.warrantyYears,
        installationDays: offer.installationDays,
        status: 'WITHDRAWN',
      ),
      message: withdrawnMessage,
    );
  }

  Future<OfferOutcome> _save(
    String call,
    int lotId,
    OfferInput input,
    String message,
  ) async {
    offerCalls.add('$call $lotId');
    inputs.add(input);
    final ApiException? error = saveError;
    if (error != null) {
      throw error;
    }
    final InstallerOffer offer = InstallerOffer(
      id: 10,
      lotId: lotId,
      pricePerKwp: (input.pricePerKwp! as num).toDouble(),
      warrantyYears: input.warrantyYears! as int,
      installationDays: input.installationDays! as int,
      status: 'SUBMITTED',
    );
    offers[lotId] = offer;
    return OfferOutcome(offer: offer, message: message);
  }
}
