import 'dart:async';

import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';

/// The packages of the seed data.
const List<PackageOption> seedPackages = [
  PackageOption(1, 'Solo impianto'),
  PackageOption(2, 'Impianto + batteria'),
];

/// [MunicipalityGUI] without a backend: it records the created campaigns and
/// answers with [campaigns], [enrollments], [statistics] and [enrollmentMap],
/// or throws [createError] / [listError] / [packagesError] / [mapError].
class FakeMunicipalityGui extends MunicipalityGUI {
  FakeMunicipalityGui({
    List<CampaignSummary>? campaigns,
    this.enrollments = const <CampaignEnrollment>[],
    this.statistics = const EnrollmentStatistics(
      byStatus: <String, int>{},
      byPackage: <String, int>{},
      lowIseeShare: 0,
      activeEnrollments: 0,
      minEnrollments: 0,
      thresholdReached: false,
    ),
    this.enrollmentMap = const EnrollmentMap(
      points: <EnrollmentMapPoint>[],
      withoutLocation: 0,
    ),
  }) : campaigns = campaigns ?? <CampaignSummary>[],
       super(ApiClient(baseUrl: 'http://localhost'));

  /// Campaigns returned by [listCampaigns].
  final List<CampaignSummary> campaigns;

  /// Enrollments returned by [listEnrollments].
  final List<CampaignEnrollment> enrollments;

  /// Statistics returned by [getEnrollmentStatistics].
  final EnrollmentStatistics statistics;

  /// Map data returned by [getEnrollmentMap].
  final EnrollmentMap enrollmentMap;

  /// Data of every call of [createCampaign].
  final List<CampaignData> created = <CampaignData>[];

  /// Error thrown by [createCampaign], when not null.
  ApiException? createError;

  /// Error thrown by [listCampaigns], when not null.
  ApiException? listError;

  /// Error thrown by [getAvailablePackages], when not null.
  ApiException? packagesError;

  /// Error thrown by [getEnrollmentMap], when not null.
  ApiException? mapError;

  /// How many times [listCampaigns] was called.
  int listCalls = 0;

  @override
  Future<List<PackageOption>> getAvailablePackages() async {
    if (packagesError != null) {
      throw packagesError!;
    }
    return seedPackages;
  }

  @override
  Future<CampaignCreated> createCampaign(CampaignData data) async {
    created.add(data);
    if (createError != null) {
      throw createError!;
    }
    return const CampaignCreated(
      9,
      'SCHEDULED',
      'Campagna creata con successo',
    );
  }

  @override
  Future<List<CampaignSummary>> listCampaigns() async {
    listCalls++;
    if (listError != null) {
      throw listError!;
    }
    return campaigns;
  }

  @override
  Future<List<CampaignEnrollment>> listEnrollments(int campaignId) async =>
      enrollments;

  @override
  Future<EnrollmentStatistics> getEnrollmentStatistics(int campaignId) async =>
      statistics;

  @override
  Future<EnrollmentMap> getEnrollmentMap(int campaignId) async {
    if (mapError != null) {
      throw mapError!;
    }
    return enrollmentMap;
  }

  // --- Lots (RF_GCO_6, issue #46) ------------------------------------------

  /// Data returned by [listCampaignLots]; tests change it between calls.
  CampaignLotsData? lotsData;

  /// When not null, [listCampaignLots] waits for it before answering.
  Completer<void>? lotsGate;

  /// Error thrown by [listCampaignLots], when not null.
  ApiException? lotsError;

  /// Ids of the campaigns of every call of [listCampaignLots].
  final List<int> lotsCalls = <int>[];

  /// Campaign id and data of every call of [createLot].
  final List<(int, LotData)> createdLots = <(int, LotData)>[];

  /// Lot id and data of every call of [updateLot].
  final List<(int, LotData)> updatedLots = <(int, LotData)>[];

  /// Lot ids of every call of [deleteLot].
  final List<int> deletedLots = <int>[];

  /// Error thrown by [createLot], when not null.
  ApiException? createLotError;

  /// Error thrown by [updateLot], when not null.
  ApiException? updateLotError;

  /// Error thrown by [deleteLot], when not null.
  ApiException? deleteLotError;

  /// When not null, [deleteLot] waits for it before answering.
  Completer<void>? deleteGate;

  @override
  Future<CampaignLotsData> listCampaignLots(int campaignId) async {
    lotsCalls.add(campaignId);
    final Completer<void>? gate = lotsGate;
    if (gate != null) {
      await gate.future;
    }
    if (lotsError != null) {
      throw lotsError!;
    }
    return lotsData!;
  }

  @override
  Future<LotSaved> createLot(int campaignId, LotData data) async {
    createdLots.add((campaignId, data));
    if (createLotError != null) {
      throw createLotError!;
    }
    return LotSaved(_savedLot(99, data), 'Lotto creato con successo');
  }

  @override
  Future<LotSaved> updateLot(int lotId, LotData data) async {
    updatedLots.add((lotId, data));
    if (updateLotError != null) {
      throw updateLotError!;
    }
    return LotSaved(_savedLot(lotId, data), 'Lotto aggiornato con successo');
  }

  @override
  Future<void> deleteLot(int lotId) async {
    deletedLots.add(lotId);
    final Completer<void>? gate = deleteGate;
    if (gate != null) {
      await gate.future;
    }
    if (deleteLotError != null) {
      throw deleteLotError!;
    }
  }

  // --- Campaign editing (RF_GCO_2, issue #75) ------------------------------

  /// Campaign id and data of every call of [updateCampaign].
  final List<(int, CampaignData)> updatedCampaigns = <(int, CampaignData)>[];

  /// Error thrown by [updateCampaign], when not null.
  ApiException? updateError;

  @override
  Future<String> updateCampaign(int campaignId, CampaignData data) async {
    updatedCampaigns.add((campaignId, data));
    if (updateError != null) {
      throw updateError!;
    }
    return 'Campagna modificata con successo';
  }

  // --- Campaign cancellation (RF_GCO_3, issue #75) -------------------------

  /// Ids of the campaigns of every call of [cancelCampaign].
  final List<int> cancelled = <int>[];

  /// Error thrown by [cancelCampaign], when not null.
  ApiException? cancelError;

  /// `notification` of the outcome of [cancelCampaign].
  String cancelNotification = 'SENT';

  /// When not null, [cancelCampaign] waits for it before answering.
  Completer<void>? cancelGate;

  /// Records the call and, without [cancelError], answers with
  /// [cancelNotification]; the campaign becomes `CANCELLED` in [campaigns].
  @override
  Future<CampaignCancelled> cancelCampaign(int campaignId) async {
    cancelled.add(campaignId);
    final Completer<void>? gate = cancelGate;
    if (gate != null) {
      await gate.future;
    }
    if (cancelError != null) {
      throw cancelError!;
    }
    final int index = campaigns.indexWhere(
      (CampaignSummary campaign) => campaign.id == campaignId,
    );
    if (index >= 0) {
      final CampaignSummary campaign = campaigns[index];
      campaigns[index] = CampaignSummary(
        id: campaign.id,
        name: campaign.name,
        openingDate: campaign.openingDate,
        closingDate: campaign.closingDate,
        minEnrollments: campaign.minEnrollments,
        status: 'CANCELLED',
        packages: campaign.packages,
      );
    }
    return CampaignCancelled(
      campaignId,
      'CANCELLED',
      cancelNotification,
      'Campagna annullata con successo',
    );
  }

  static ManagedLot _savedLot(int id, LotData data) => ManagedLot(
    id: id,
    name: data.name,
    memberCount: data.enrollmentIds.length,
    totalPowerKwp: 0,
    latitude: 40.96,
    longitude: 14.54,
    status: 'OPEN',
    offersClosingDate: data.offersClosingDate ?? DateTime(2027),
    packages: const <PackageOption>[],
    hasOffers: false,
    enrollmentIds: data.enrollmentIds,
  );
}
