// Black-box tests of MapWidget, written from the specification (issue #11, part 2).
//
// Oracles: issue #11 (acceptance criteria: two points give two markers, attribution
// text present) and docs/conventions.md section 5.1 (row of lib/widgets/map_widget.dart).
// Tiles come from a fake HTTP client: no test touches the network.

import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:brightside_core/brightside_core.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart' as http_testing;

const attribution = '© OpenStreetMap contributors';
const unavailable =
    'Impossibile connettersi al Servizio Mappe, riprovare più tardi';

/// A valid 1x1 PNG, served as every tile by [workingTiles].
final tilePng = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==',
);

Widget host(Widget child) => WidgetsApp(
  color: const Color(0xFF000000),
  builder: (context, _) =>
      Overlay(initialEntries: [OverlayEntry(builder: (context) => child)]),
);

/// Tile server that never answers.
http.Client pendingTiles() =>
    http_testing.MockClient((request) => Completer<http.Response>().future);

/// Tile server that fails every request with the given status.
http.Client brokenTiles(List<Uri> requested, {int status = 503}) =>
    http_testing.MockClient((request) async {
      requested.add(request.url);
      return http.Response('unavailable', status);
    });

/// Tile server whose connection fails.
http.Client unreachableTiles(List<Uri> requested) =>
    http_testing.MockClient((request) async {
      requested.add(request.url);
      throw http.ClientException('connection refused', request.url);
    });

/// Tile server that answers every request with a valid image.
http.Client workingTiles(List<Uri> requested) =>
    http_testing.MockClient((request) async {
      requested.add(request.url);
      return http.Response.bytes(
        tilePng,
        200,
        headers: {'content-type': 'image/png'},
      );
    });

const cicciano = MapPoint(40.9584, 14.5402, 'Via Roma 10, Cicciano');
const ottaviano = MapPoint(40.8506, 14.4797, 'Piazza Municipio 1, Ottaviano');
const nola = MapPoint(40.9262, 14.5275, 'Corso Tommaso Vitale 5, Nola');

MapOptions optionsOf(WidgetTester tester) =>
    tester.widget<FlutterMap>(find.byType(FlutterMap)).options;

/// Lets the tile downloads (outside the fake clock) run until [done] or a time limit.
Future<void> settleTiles(WidgetTester tester, bool Function() done) async {
  for (var i = 0; i < 50 && !done(); i++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 100)),
    );
    await tester.pump(const Duration(milliseconds: 100));
  }
}

/// Runs [body] with debugPrint silenced, as flutter_map prints failed tiles.
Future<void> quietly(Future<void> Function() body) async {
  final original = debugPrint;
  debugPrint = (message, {wrapWidth}) {};
  try {
    await body();
  } finally {
    debugPrint = original;
  }
}

void main() {
  late Directory cache;

  setUpAll(() async {
    cache = Directory.systemTemp.createTempSync('brightside_map_spec');
    BuiltInMapCachingProvider.getOrCreateInstance(cacheDirectory: cache.path);
  });

  setUp(() {
    imageCache.clear();
    imageCache.clearLiveImages();
  });

  tearDownAll(() async {
    try {
      await BuiltInMapCachingProvider.getOrCreateInstance().destroy(
        deleteCache: true,
      );
    } on FileSystemException {
      // Cache files still held by Windows: it is a temporary folder.
    }
    try {
      cache.deleteSync(recursive: true);
    } on FileSystemException {
      // Temporary folder still held by Windows.
    }
  });

  group('markers', () {
    testWidgets('SPEC two points give exactly two markers', (tester) async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano, ottaviano],
            client: pendingTiles(),
          ),
        ),
      );

      expect(find.byType(RawTooltip), findsNWidgets(2));
      expect(find.byType(FlutterMap), findsOneWidget);
    });

    testWidgets('SPEC three points give three markers with their labels', (
      tester,
    ) async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano, ottaviano, nola],
            client: pendingTiles(),
          ),
        ),
      );

      final tooltips = tester
          .widgetList<RawTooltip>(find.byType(RawTooltip))
          .map((tooltip) => tooltip.semanticsTooltip)
          .toSet();
      expect(tooltips, {cicciano.label, ottaviano.label, nola.label});
    });

    testWidgets('SPEC tapping each marker shows its own label', (tester) async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano, ottaviano],
            client: pendingTiles(),
          ),
        ),
      );
      expect(find.text(cicciano.label), findsNothing);
      expect(find.text(ottaviano.label), findsNothing);

      final markers = find.byType(RawTooltip);
      for (var i = 0; i < 2; i++) {
        final label = tester.widget<RawTooltip>(markers.at(i)).semanticsTooltip;
        await tester.tap(markers.at(i), warnIfMissed: false);
        await tester.pump(const Duration(milliseconds: 200));
        expect(find.text(label!), findsOneWidget);
        await tester.pump(const Duration(seconds: 3));
      }
    });

    testWidgets('SPEC MapPoint keeps latitude, longitude and label', (
      tester,
    ) async {
      expect(cicciano.latitude, 40.9584);
      expect(cicciano.longitude, 14.5402);
      expect(cicciano.label, 'Via Roma 10, Cicciano');
    });
  });

  group('attribution', () {
    testWidgets('SPEC attribution text is visible with points', (tester) async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano, ottaviano],
            client: pendingTiles(),
          ),
        ),
      );

      expect(find.text(attribution), findsOneWidget);
    });

    testWidgets('SPEC attribution text is visible without points', (
      tester,
    ) async {
      await tester.pumpWidget(
        host(MapWidget(points: const [], client: pendingTiles())),
      );

      expect(find.text(attribution), findsOneWidget);
    });

    testWidgets('SPEC attribution stays visible once the tiles are loaded', (
      tester,
    ) async {
      final requested = <Uri>[];
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano],
            // A zoom used by no other test: tiles that load are cached on disk.
            zoom: 5,
            client: workingTiles(requested),
          ),
        ),
      );
      await settleTiles(tester, () => requested.length >= 4);

      expect(find.text(attribution), findsOneWidget);
    });
  });

  group('tiles', () {
    testWidgets('SPEC tiles are downloaded from OpenStreetMap', (tester) async {
      final requested = <Uri>[];
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano],
            // A zoom used by no other test: tiles that load are cached on disk.
            zoom: 7,
            client: workingTiles(requested),
          ),
        ),
      );
      await settleTiles(tester, () => requested.isNotEmpty);

      expect(requested, isNotEmpty);
      for (final url in requested) {
        expect(url.host, endsWith('openstreetmap.org'));
      }
    });

    testWidgets('SPEC tiles that load show no error message', (tester) async {
      final requested = <Uri>[];
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano],
            // A zoom used by no other test: tiles that load are cached on disk.
            zoom: 9,
            client: workingTiles(requested),
          ),
        ),
      );
      await settleTiles(tester, () => false);

      expect(requested, isNotEmpty);
      expect(find.text(unavailable), findsNothing);
    });

    testWidgets('SPEC tiles failing with HTTP 503 show the map service error', (
      tester,
    ) async {
      await quietly(() async {
        final requested = <Uri>[];
        await tester.pumpWidget(
          host(
            MapWidget(points: const [cicciano], client: brokenTiles(requested)),
          ),
        );
        final message = find.text(unavailable);
        await settleTiles(tester, () => message.evaluate().isNotEmpty);

        expect(requested, isNotEmpty);
        expect(message, findsOneWidget);
        expect(find.text(attribution), findsOneWidget);
      });
    });

    testWidgets('SPEC unreachable tile server shows the map service error', (
      tester,
    ) async {
      await quietly(() async {
        final requested = <Uri>[];
        await tester.pumpWidget(
          host(
            MapWidget(
              points: const [cicciano, ottaviano],
              client: unreachableTiles(requested),
            ),
          ),
        );
        final message = find.text(unavailable);
        await settleTiles(tester, () => message.evaluate().isNotEmpty);

        expect(requested, isNotEmpty);
        expect(message, findsOneWidget);
        expect(find.byType(RawTooltip), findsNWidgets(2));
      });
    });

    testWidgets('SPEC pending tiles show no error message', (tester) async {
      await tester.pumpWidget(
        host(MapWidget(points: const [cicciano], client: pendingTiles())),
      );
      await tester.pump(const Duration(seconds: 1));

      expect(find.text(unavailable), findsNothing);
    });
  });

  group('centre and zoom', () {
    testWidgets('SPEC default zoom is 11', (tester) async {
      await tester.pumpWidget(
        host(MapWidget(points: const [cicciano], client: pendingTiles())),
      );

      expect(optionsOf(tester).initialZoom, 11);
    });

    testWidgets('SPEC given zoom is used', (tester) async {
      await tester.pumpWidget(
        host(
          MapWidget(points: const [cicciano], zoom: 6, client: pendingTiles()),
        ),
      );

      expect(optionsOf(tester).initialZoom, 6);
    });

    testWidgets('SPEC given centre wins over the points', (tester) async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano, ottaviano],
            center: const LatLng(45.4642, 9.19),
            client: pendingTiles(),
          ),
        ),
      );

      expect(optionsOf(tester).initialCenter, const LatLng(45.4642, 9.19));
    });

    testWidgets('SPEC given centre is used without points', (tester) async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [],
            center: const LatLng(40.9, 14.5),
            client: pendingTiles(),
          ),
        ),
      );

      expect(optionsOf(tester).initialCenter, const LatLng(40.9, 14.5));
    });

    testWidgets('SPEC one point and no centre: centred on the point', (
      tester,
    ) async {
      await tester.pumpWidget(
        host(MapWidget(points: const [ottaviano], client: pendingTiles())),
      );

      final centre = optionsOf(tester).initialCenter;
      expect(centre.latitude, closeTo(40.8506, 1e-9));
      expect(centre.longitude, closeTo(14.4797, 1e-9));
    });

    testWidgets('SPEC three points and no centre: centred on their mean', (
      tester,
    ) async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano, ottaviano, nola],
            client: pendingTiles(),
          ),
        ),
      );

      final centre = optionsOf(tester).initialCenter;
      expect(centre.latitude, closeTo((40.9584 + 40.8506 + 40.9262) / 3, 1e-9));
      expect(
        centre.longitude,
        closeTo((14.5402 + 14.4797 + 14.5275) / 3, 1e-9),
      );
    });

    testWidgets('SPEC no points and no centre: centred in Italy', (
      tester,
    ) async {
      await tester.pumpWidget(
        host(MapWidget(points: const [], client: pendingTiles())),
      );

      // Bounding box of Italy, islands included.
      final centre = optionsOf(tester).initialCenter;
      expect(centre.latitude, inInclusiveRange(35.4, 47.1));
      expect(centre.longitude, inInclusiveRange(6.6, 18.6));
      expect(find.byType(RawTooltip), findsNothing);
    });
  });
}
