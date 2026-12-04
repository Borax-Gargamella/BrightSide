import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/installer/installer_gui.dart';
import 'package:flutter_test/flutter_test.dart';

/// [ApiClient] that records the requests and answers with [response].
class _RecordingApi extends ApiClient {
  _RecordingApi(this.response) : super(baseUrl: 'http://localhost');

  final dynamic response;
  final List<String> paths = <String>[];
  final List<Object?> bodies = <Object?>[];

  @override
  Future<dynamic> get(String path) async {
    paths.add(path);
    return response;
  }

  @override
  Future<dynamic> post(String path, Object body) async {
    paths.add('POST $path');
    bodies.add(body);
    return response;
  }

  @override
  Future<dynamic> put(String path, Object body) async {
    paths.add('PUT $path');
    bodies.add(body);
    return response;
  }

  @override
  Future<dynamic> delete(String path) async {
    paths.add('DELETE $path');
    return response;
  }
}

/// The offer of Fotovoltaica Vesuviana for "Lotto 2", as the backend sends it.
const Map<String, Object?> offer = <String, Object?>{
  'id': 7,
  'lotId': 2,
  'pricePerKwp': 1400,
  'warrantyYears': 10,
  'installationDays': 30,
  'status': 'SUBMITTED',
};

/// "Lotto 2" as `GET /api/installer/lots/2/offer` returns it.
const Map<String, Object?> offerLot = <String, Object?>{
  'id': 2,
  'name': 'Lotto 2',
  'campaign': 'Ottaviano Solare 2027',
  'municipality': 'Ottaviano',
  'memberCount': 12,
  'totalPowerKwp': 54,
  'packages': <Object?>['Solo impianto', 'Impianto + batteria'],
  'offersClosingDate': '2027-03-20',
};

/// "Ottaviano Solare 2027" as `GET /api/installer/campaigns` returns it.
const Map<String, Object?> ottaviano = <String, Object?>{
  'id': 2,
  'name': 'Ottaviano Solare 2027',
  'municipality': 'Ottaviano',
  'province': 'NA',
  'closingDate': '2027-03-31',
  'status': 'OPEN',
  'lotCount': 3,
};

/// "Lotto 2" as `GET /api/installer/campaigns/2/lots` returns it.
const Map<String, Object?> lot2 = <String, Object?>{
  'id': 2,
  'name': 'Lotto 2',
  'memberCount': 12,
  'totalPowerKwp': 54,
  'latitude': 40.8556,
  'longitude': 14.487,
  'status': 'OPEN',
  'offersClosingDate': '2027-03-20',
  'packages': <Object?>[
    <String, Object?>{'name': 'Solo impianto', 'count': 5},
    <String, Object?>{'name': 'Impianto + batteria', 'count': 7},
  ],
};

void main() {
  test('RF_GI_1 listCampaigns without a filter asks for the whole area and '
      'reads the campaigns', () async {
    final _RecordingApi api = _RecordingApi(<Object?>[ottaviano]);

    final List<InstallerCampaign> campaigns = await InstallerGUI(api)
        .listCampaigns('  ');

    expect(api.paths, <String>['/api/installer/campaigns']);
    final InstallerCampaign campaign = campaigns.single;
    expect(campaign.id, 2);
    expect(campaign.name, 'Ottaviano Solare 2027');
    expect(campaign.municipality, 'Ottaviano');
    expect(campaign.province, 'NA');
    expect(campaign.closingDate, DateTime(2027, 3, 31));
    expect(campaign.status, 'OPEN');
    expect(campaign.lotCount, 3);
  });

  test(
    'RF_GI_1 listCampaigns sends the filter in the query, encoded',
    () async {
      final _RecordingApi api = _RecordingApi(<Object?>[]);

      await InstallerGUI(api).listCampaigns(' Provincia di Napoli ');
      await InstallerGUI(api).listCampaigns('Sant\'Anastasia & co');

      expect(api.paths, <String>[
        '/api/installer/campaigns?geoFilter=Provincia+di+Napoli',
        '/api/installer/campaigns?geoFilter=Sant%27Anastasia+%26+co',
      ]);
    },
  );

  test(
    'RF_GI_1 listLots reads the campaign, the lots and the packages',
    () async {
      final _RecordingApi api = _RecordingApi(<String, Object?>{
        'campaign': <String, Object?>{...ottaviano}..remove('lotCount'),
        'lots': <Object?>[lot2],
      });

      final CampaignLots result = await InstallerGUI(api).listLots(2);

      expect(api.paths, <String>['/api/installer/campaigns/2/lots']);
      expect(result.campaign.name, 'Ottaviano Solare 2027');
      expect(result.campaign.lotCount, 0);
      final InstallerLot lot = result.lots.single;
      expect(lot.name, 'Lotto 2');
      expect(lot.memberCount, 12);
      expect(lot.totalPowerKwp, 54.0);
      expect((lot.latitude, lot.longitude), (40.8556, 14.487));
      expect(lot.isOpen, isTrue);
      expect(lot.offersClosingDate, DateTime(2027, 3, 20));
      expect(
        lot.packages.map((LotPackage p) => (p.name, p.count)),
        <(String, int)>[('Solo impianto', 5), ('Impianto + batteria', 7)],
      );
    },
  );

  test('RF_GI_1 a malformed response is a system error', () async {
    final List<Object?> bodies = <Object?>[
      null,
      <Object?>[
        <String, Object?>{...ottaviano, 'closingDate': 'ieri'},
      ],
      <Object?>[
        <String, Object?>{...ottaviano}..remove('lotCount'),
      ],
    ];
    for (final Object? body in bodies) {
      await expectLater(
        InstallerGUI(_RecordingApi(body)).listCampaigns(''),
        throwsA(
          isA<ApiException>().having(
            (ApiException e) => e.message,
            'message',
            ApiClient.systemErrorMessage,
          ),
        ),
      );
    }
    final List<Object?> lotBodies = <Object?>[
      <String, Object?>{'campaign': ottaviano},
      <String, Object?>{
        'campaign': ottaviano,
        'lots': <Object?>[
          <String, Object?>{...lot2, 'latitude': null},
        ],
      },
      <String, Object?>{
        'campaign': ottaviano,
        'lots': <Object?>[
          <String, Object?>{
            ...lot2,
            'packages': <Object?>[
              <String, Object?>{'name': 'Solo impianto'},
            ],
          },
        ],
      },
    ];
    for (final Object? body in lotBodies) {
      await expectLater(
        InstallerGUI(_RecordingApi(body)).listLots(2),
        throwsA(isA<ApiException>()),
      );
    }
  });

  test('RF_GI_1 getOperatingArea reads the company and the area', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{
      'companyName': 'Fotovoltaica Vesuviana S.r.l.',
      'operatingArea': 'Napoli',
    });

    final InstallerProfile profile = await InstallerGUI(api).getOperatingArea();

    expect(api.paths, <String>['/api/installer/profile']);
    expect(profile.companyName, 'Fotovoltaica Vesuviana S.r.l.');
    expect(profile.operatingArea, 'Napoli');
    await expectLater(
      InstallerGUI(_RecordingApi(<String, Object?>{})).getOperatingArea(),
      throwsA(isA<ApiException>()),
    );
  });

  test('RF_GI_1 lot statuses have Italian labels', () {
    expect(LotStatuses.labelOf('OPEN'), 'Aperto');
    expect(LotStatuses.labelOf('CLOSED'), 'Chiuso');
    expect(LotStatuses.labelOf('OTHER'), 'OTHER');
  });

  test('RF_GI_2 startOfferSubmission reads the lot without an offer', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{
      'lot': offerLot,
      'alreadySubmitted': false,
      'offer': null,
      'message': null,
    });

    final OfferForm form = await InstallerGUI(api).startOfferSubmission(2);

    expect(api.paths, <String>['/api/installer/lots/2/offer']);
    expect(form.alreadySubmitted, isFalse);
    expect(form.lot.name, 'Lotto 2');
    expect(form.lot.campaign, 'Ottaviano Solare 2027');
    expect(form.lot.totalPowerKwp, 54.0);
    expect(form.lot.packages, <String>['Solo impianto', 'Impianto + batteria']);
    expect(form.lot.offersClosingDate, DateTime(2027, 3, 20));
  });

  test(
    'TC_GI_2_3 startOfferSubmission reads the offer already submitted',
    () async {
      final _RecordingApi api = _RecordingApi(<String, Object?>{
        'lot': offerLot,
        'alreadySubmitted': true,
        'offer': offer,
        'message': "Hai già presentato un'offerta",
      });

      final OfferForm form = await InstallerGUI(api).startOfferSubmission(2);

      expect(form.alreadySubmitted, isTrue);
      expect(form.offer!.pricePerKwp, 1400.0);
      expect(form.offer!.warrantyYears, 10);
      expect(form.message, "Hai già presentato un'offerta");
    },
  );

  test(
    'RF_GI_2 submit, update and withdraw use the offer of the lot',
    () async {
      final _RecordingApi api = _RecordingApi(<String, Object?>{
        'offer': offer,
        'message': 'Offerta presentata con successo',
      });
      final InstallerGUI gui = InstallerGUI(api);
      const OfferInput input = OfferInput(
        pricePerKwp: 1400,
        warrantyYears: 10,
        installationDays: 30,
      );

      final OfferOutcome outcome = await gui.submitOffer(2, input);
      await gui.updateOffer(2, input);
      await gui.withdrawOffer(2);

      expect(api.paths, <String>[
        'POST /api/installer/lots/2/offer',
        'PUT /api/installer/lots/2/offer',
        'DELETE /api/installer/lots/2/offer',
      ]);
      expect(api.bodies, <Object?>[input.toJson(), input.toJson()]);
      expect(outcome.offer.status, 'SUBMITTED');
      expect(outcome.message, 'Offerta presentata con successo');
    },
  );

  test('RF_GI_2 an answer without the offer is a system error', () async {
    final _RecordingApi api = _RecordingApi(<String, Object?>{'message': 'x'});

    expect(
      () => InstallerGUI(api).submitOffer(
        2,
        const OfferInput(pricePerKwp: 1, warrantyYears: 1, installationDays: 1),
      ),
      throwsA(
        isA<ApiException>().having(
          (ApiException e) => e.message,
          'message',
          ApiClient.systemErrorMessage,
        ),
      ),
    );
  });

  test('RF_GI_2 OfferInput reads Italian numbers and keeps the wrong text', () {
    OfferInput read(String price, String years, String days) =>
        OfferInput.fromText(
          pricePerKwp: price,
          warrantyYears: years,
          installationDays: days,
        );

    expect(read('1.400', '10', '30').toJson(), <String, Object?>{
      'pricePerKwp': 1400,
      'warrantyYears': 10,
      'installationDays': 30,
    });
    expect(read('1.350,50', ' 10 ', '30').pricePerKwp, 1350.5);
    expect(read('1400.5', '10', '30').pricePerKwp, 1400.5);
    expect(read('1400', '10', '30').invalidFields, isEmpty);
    final OfferInput wrong = read('mille', '2,5', '');
    expect(wrong.toJson(), <String, Object?>{
      'pricePerKwp': 'mille',
      'warrantyYears': 2.5,
      'installationDays': null,
    });
    expect(wrong.invalidFields, OfferInput.fields);
    expect(read('0', '10', '-5').invalidFields, <String>[
      'pricePerKwp',
      'installationDays',
    ]);
    expect(read('1e9999', '10', '30').invalidFields, <String>['pricePerKwp']);
  });
}
