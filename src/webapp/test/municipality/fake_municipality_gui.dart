import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';

/// The packages of the seed data.
const List<PackageOption> seedPackages = [
  PackageOption(1, 'Solo impianto'),
  PackageOption(2, 'Impianto + batteria'),
];

/// [MunicipalityGUI] without a backend: it records the created campaigns and
/// answers with [campaigns], or throws [createError] / [listError] / [packagesError].
class FakeMunicipalityGui extends MunicipalityGUI {
  FakeMunicipalityGui({List<CampaignSummary>? campaigns})
    : campaigns = campaigns ?? <CampaignSummary>[],
      super(ApiClient(baseUrl: 'http://localhost'));

  /// Campaigns returned by [listCampaigns].
  final List<CampaignSummary> campaigns;

  /// Data of every call of [createCampaign].
  final List<CampaignData> created = <CampaignData>[];

  /// Error thrown by [createCampaign], when not null.
  ApiException? createError;

  /// Error thrown by [listCampaigns], when not null.
  ApiException? listError;

  /// Error thrown by [getAvailablePackages], when not null.
  ApiException? packagesError;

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
}
