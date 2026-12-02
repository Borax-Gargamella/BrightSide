import 'package:brightside_core/brightside_core.dart';
import 'package:brightside_webapp/municipality/enrollment_monitoring_view.dart';
import 'package:brightside_webapp/municipality/municipality_gui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fake_municipality_gui.dart';

/// The campaign under monitoring, with a threshold of 2 enrollments.
final CampaignSummary campaign = CampaignSummary(
  id: 7,
  name: 'Cicciano Solare',
  openingDate: DateTime(2026, 3, 1),
  closingDate: DateTime(2026, 6, 30),
  minEnrollments: 2,
  status: 'OPEN',
  packages: const <String>['Solo impianto', 'Impianto + batteria'],
);

/// Three enrollments of the campaign.
final List<CampaignEnrollment> enrollments = <CampaignEnrollment>[
  CampaignEnrollment(
    enrollmentDate: DateTime(2026, 3, 2),
    status: 'ACTIVE',
    package: 'Solo impianto',
    address: 'Via Roma 1, Cicciano',
    iseeBand: 'LOW',
  ),
  CampaignEnrollment(
    enrollmentDate: DateTime(2026, 3, 5),
    status: 'ACTIVE',
    package: 'Solo impianto',
    address: 'Via Garibaldi 2, Cicciano',
    iseeBand: null,
  ),
  CampaignEnrollment(
    enrollmentDate: DateTime(2026, 3, 9),
    status: 'ACTIVE',
    package: 'Impianto + batteria',
    address: 'Corso Italia 3, Cicciano',
    iseeBand: 'HIGH',
  ),
];

/// Statistics of [enrollments].
const EnrollmentStatistics statistics = EnrollmentStatistics(
  byStatus: <String, int>{'ACTIVE': 3},
  byPackage: <String, int>{'Solo impianto': 2, 'Impianto + batteria': 1},
  lowIseeShare: 0.33,
  activeEnrollments: 3,
  minEnrollments: 2,
  thresholdReached: true,
);

/// Statistics of a campaign without enrollments.
const EnrollmentStatistics noStatistics = EnrollmentStatistics(
  byStatus: <String, int>{},
  byPackage: <String, int>{},
  lowIseeShare: 0,
  activeEnrollments: 0,
  minEnrollments: 2,
  thresholdReached: false,
);

/// Points of [enrollments] on the map.
const EnrollmentMap enrollmentMap = EnrollmentMap(
  points: <EnrollmentMapPoint>[
    EnrollmentMapPoint(
      latitude: 40.93,
      longitude: 14.53,
      package: 'Solo impianto',
      status: 'ACTIVE',
    ),
    EnrollmentMapPoint(
      latitude: 40.94,
      longitude: 14.54,
      package: 'Solo impianto',
      status: 'ACTIVE',
    ),
    EnrollmentMapPoint(
      latitude: 40.95,
      longitude: 14.55,
      package: 'Impianto + batteria',
      status: 'ACTIVE',
    ),
  ],
  withoutLocation: 0,
);

/// Pumps the monitoring of [campaign] on [gui] in a wide window.
Future<void> pumpMonitoring(
  WidgetTester tester,
  FakeMunicipalityGui gui,
) async {
  tester.view.physicalSize = const Size(1440, 1400);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      theme: buildBrightSideTheme(),
      home: Scaffold(
        body: EnrollmentMonitoringView(
          gui: gui,
          campaign: campaign,
          onSessionExpired: (_) {},
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('RF_GCO_4 shows counters, list and map points', (tester) async {
    await pumpMonitoring(
      tester,
      FakeMunicipalityGui(
        enrollments: enrollments,
        statistics: statistics,
        enrollmentMap: enrollmentMap,
      ),
    );

    expect(find.text('Attiva: 3'), findsOneWidget);
    expect(find.text('Solo impianto: 2'), findsOneWidget);
    expect(find.text('Impianto + batteria: 1'), findsOneWidget);
    expect(find.text('Quota ISEE basso: 33%'), findsOneWidget);
    expect(find.text('Adesioni 3 / soglia 2'), findsOneWidget);
    expect(
      find.descendant(
        of: find.byKey(EnrollmentMonitoringView.thresholdIndicatorKey),
        matching: find.text('Soglia raggiunta'),
      ),
      findsOneWidget,
    );
    for (final CampaignEnrollment enrollment in enrollments) {
      expect(find.text(enrollment.address), findsOneWidget);
    }
    expect(find.text('Non indicata'), findsOneWidget);
    expect(tester.widget<MapWidget>(find.byType(MapWidget)).points.length, 3);
  });

  testWidgets('RF_GCO_4 empty campaign shows zero counters and empty message', (
    tester,
  ) async {
    await pumpMonitoring(tester, FakeMunicipalityGui(statistics: noStatistics));

    expect(find.text('Adesioni 0 / soglia 2'), findsOneWidget);
    expect(
      find.descendant(
        of: find.byKey(EnrollmentMonitoringView.thresholdIndicatorKey),
        matching: find.text('Soglia non raggiunta'),
      ),
      findsOneWidget,
    );
    expect(find.text('Quota ISEE basso: 0%'), findsOneWidget);
    expect(find.text(EnrollmentMonitoringView.emptyMessage), findsOneWidget);
    expect(tester.widget<MapWidget>(find.byType(MapWidget)).points, isEmpty);
  });

  testWidgets('RF_GCO_4 map error keeps counters and list', (tester) async {
    final FakeMunicipalityGui gui =
        FakeMunicipalityGui(enrollments: enrollments, statistics: statistics)
          ..mapError = const ApiException(
            'EXTERNAL_SERVICE_ERROR',
            'Impossibile connettersi al Servizio Mappe, riprovare più tardi',
          );
    await pumpMonitoring(tester, gui);

    expect(
      find.descendant(
        of: find.byKey(EnrollmentMonitoringView.mapAreaKey),
        matching: find.byType(ErrorMessage),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(EnrollmentMonitoringView.mapAreaKey),
        matching: find.text(
          'Impossibile connettersi al Servizio Mappe, riprovare più tardi',
        ),
      ),
      findsOneWidget,
    );
    expect(find.byType(MapWidget), findsNothing);
    expect(find.text('Adesioni 3 / soglia 2'), findsOneWidget);
    for (final CampaignEnrollment enrollment in enrollments) {
      expect(find.text(enrollment.address), findsOneWidget);
    }
  });
}
