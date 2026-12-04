import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:brightside_core/brightside_core.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart' as http_testing;

/// Hosts the map the way an app does: directionality, media query and an overlay for
/// the tooltips.
Widget host(Widget child) => WidgetsApp(
  color: const Color(0xFF000000),
  builder: (context, _) =>
      Overlay(initialEntries: [OverlayEntry(builder: (context) => child)]),
);

/// Tile server that never answers: no tile loads and no tile fails.
http.Client silentTiles() =>
    http_testing.MockClient((request) => Completer<http.Response>().future);

/// Tile server that answers every request with HTTP 500.
http.Client failingTiles(List<Uri> requested) =>
    http_testing.MockClient((request) async {
      requested.add(request.url);
      return http.Response('error', 500);
    });

/// A valid 1x1 PNG.
final tilePng = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==',
);

/// Tile server that answers with [status] and a PNG body, an error while [failing] says so.
http.Client switchableTiles(bool Function() failing, {int status = 503}) =>
    http_testing.MockClient((request) async {
      return http.Response.bytes(
        tilePng,
        failing() ? status : 200,
        headers: {'content-type': 'image/png'},
      );
    });

/// Lets the tile downloads, which run outside the fake clock, go on until [done].
Future<void> settle(WidgetTester tester, bool Function() done) async {
  for (var i = 0; i < 50 && !done(); i++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 100)),
    );
    await tester.pump(const Duration(milliseconds: 100));
  }
}

/// Runs [body] with debugPrint silenced: flutter_map prints one line per failed tile.
Future<void> quietly(Future<void> Function() body) async {
  final originalDebugPrint = debugPrint;
  debugPrint = (message, {wrapWidth}) {};
  try {
    await body();
  } finally {
    debugPrint = originalDebugPrint;
  }
}

const cicciano = MapPoint(40.9584, 14.5402, 'Via Roma 10, Cicciano');
const ottaviano = MapPoint(40.8506, 14.4797, 'Piazza Municipio, Ottaviano');

void main() {
  late Directory cache;

  // flutter_map keeps the downloaded tiles in a cache, created once per process in
  // the app's cache folder. Tests have no platform folder, so the cache is created
  // here, outside the fake clock of testWidgets, in a temporary folder.
  setUpAll(() async {
    cache = Directory.systemTemp.createTempSync('brightside_map_test');
    BuiltInMapCachingProvider.getOrCreateInstance(cacheDirectory: cache.path);
  });

  // Tiles are images keyed by URL: a tile still pending from an earlier test would be
  // reused instead of being requested again.
  setUp(() {
    imageCache.clear();
    imageCache.clearLiveImages();
  });

  tearDownAll(() async {
    await BuiltInMapCachingProvider.getOrCreateInstance().destroy(
      deleteCache: true,
    );
    try {
      cache.deleteSync(recursive: true);
    } on FileSystemException {
      // Already deleted, or still held by Windows: it is a temporary folder.
    }
  });

  testWidgets('two points become two markers with their labels', (
    tester,
  ) async {
    await tester.pumpWidget(
      host(
        MapWidget(points: const [cicciano, ottaviano], client: silentTiles()),
      ),
    );

    final markers = tester.widgetList<RawTooltip>(find.byType(RawTooltip));
    expect(markers, hasLength(2));
    expect(markers.map((marker) => marker.semanticsTooltip), [
      cicciano.label,
      ottaviano.label,
    ]);
  });

  testWidgets('a muted point is grey, the others gold (issue #45)', (
    tester,
  ) async {
    const closed = MapPoint(
      40.8440,
      14.4690,
      '#3 Lotto 3 · Chiuso',
      muted: true,
    );
    await tester.pumpWidget(
      host(MapWidget(points: const [cicciano, closed], client: silentTiles())),
    );

    Color colourOf(String label) {
      final marker = find.byWidgetPredicate(
        (widget) => widget is RawTooltip && widget.semanticsTooltip == label,
      );
      final DecoratedBox box = tester.widget(
        find.descendant(of: marker, matching: find.byType(DecoratedBox)).last,
      );
      return (box.decoration as BoxDecoration).color!;
    }

    expect(colourOf(closed.label), MapWidget.mutedColor);
    expect(colourOf(cicciano.label), const Color(0xFFF9B234));
    expect(cicciano.muted, isFalse);
  });

  testWidgets('the OpenStreetMap attribution is visible', (tester) async {
    await tester.pumpWidget(
      host(MapWidget(points: const [cicciano], client: silentTiles())),
    );

    expect(find.text('© OpenStreetMap contributors'), findsOneWidget);
    expect(MapWidget.attribution, '© OpenStreetMap contributors');
  });

  testWidgets('no points means no markers, and the map still shows', (
    tester,
  ) async {
    await tester.pumpWidget(
      host(MapWidget(points: const [], client: silentTiles())),
    );

    expect(find.byType(FlutterMap), findsOneWidget);
    expect(find.byType(RawTooltip), findsNothing);
    expect(find.text(MapWidget.attribution), findsOneWidget);
  });

  testWidgets('tapping a marker shows its label', (tester) async {
    await tester.pumpWidget(
      host(MapWidget(points: const [cicciano], client: silentTiles())),
    );

    expect(find.text(cicciano.label), findsNothing);
    await tester.tap(find.byType(RawTooltip));
    await tester.pump(const Duration(milliseconds: 200));

    expect(find.text(cicciano.label), findsOneWidget);
    await tester.pump(const Duration(seconds: 2));
  });

  testWidgets('tiles that fail to load show the map service error', (
    tester,
  ) async {
    // flutter_map prints one line per failed tile: keep the test output readable.
    final printed = <String?>[];
    final originalDebugPrint = debugPrint;
    debugPrint = (message, {wrapWidth}) => printed.add(message);
    try {
      final requested = <Uri>[];
      await tester.pumpWidget(
        host(
          MapWidget(points: const [cicciano], client: failingTiles(requested)),
        ),
      );
      expect(find.text(MapWidget.unavailableMessage), findsNothing);

      // The tiles are downloaded outside the fake clock of the test.
      final message = find.text(MapWidget.unavailableMessage);
      for (var i = 0; i < 50 && message.evaluate().isEmpty; i++) {
        await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 100)),
        );
        await tester.pump(const Duration(milliseconds: 100));
      }

      expect(requested, isNotEmpty);
      expect(requested.first.host, 'tile.openstreetmap.org');
      expect(message, findsOneWidget);
      expect(
        MapWidget.unavailableMessage,
        'Impossibile connettersi al Servizio Mappe, riprovare più tardi',
      );
      // The attribution stays visible with the error.
      expect(find.text(MapWidget.attribution), findsOneWidget);
    } finally {
      debugPrint = originalDebugPrint;
    }
  });

  testWidgets('the map is centred on the given centre and zoom', (
    tester,
  ) async {
    await tester.pumpWidget(
      host(
        MapWidget(
          points: const [cicciano],
          center: const LatLng(41, 14),
          zoom: 14,
          client: silentTiles(),
        ),
      ),
    );

    final options = tester.widget<FlutterMap>(find.byType(FlutterMap)).options;
    expect(options.initialCenter, const LatLng(41, 14));
    expect(options.initialZoom, 14);
  });

  testWidgets('without a centre the map is centred on the mean of the points', (
    tester,
  ) async {
    await tester.pumpWidget(
      host(
        MapWidget(points: const [cicciano, ottaviano], client: silentTiles()),
      ),
    );

    final options = tester.widget<FlutterMap>(find.byType(FlutterMap)).options;
    expect(options.initialCenter.latitude, closeTo(40.9045, 1e-9));
    expect(options.initialCenter.longitude, closeTo(14.50995, 1e-9));
    expect(options.initialZoom, 11);
  });

  testWidgets('without points or centre the map is centred on Italy', (
    tester,
  ) async {
    await tester.pumpWidget(
      host(MapWidget(points: const [], client: silentTiles())),
    );

    final options = tester.widget<FlutterMap>(find.byType(FlutterMap)).options;
    expect(options.initialCenter, MapWidget.italyCenter);
  });

  testWidgets('an HTTP error with an image body still shows the message', (
    tester,
  ) async {
    await quietly(() async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano],
            zoom: 6,
            client: switchableTiles(() => true, status: 403),
          ),
        ),
      );
      final message = find.text(MapWidget.unavailableMessage);
      await settle(tester, () => message.evaluate().isNotEmpty);

      expect(message, findsOneWidget);
    });
  });

  testWidgets('the message goes away when tiles load again', (tester) async {
    await quietly(() async {
      var failing = true;
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano],
            zoom: 8,
            client: switchableTiles(() => failing),
          ),
        ),
      );
      final message = find.text(MapWidget.unavailableMessage);
      await settle(tester, () => message.evaluate().isNotEmpty);
      expect(message, findsOneWidget);

      // The network is back and the user moves the map: new tiles are downloaded.
      failing = false;
      await tester.drag(find.byType(FlutterMap), const Offset(-700, -500));
      await tester.pump();
      await settle(tester, () => message.evaluate().isEmpty);

      expect(message, findsNothing);
      expect(find.text(MapWidget.attribution), findsOneWidget);
    });
  });

  testWidgets(
    'a tile that fails after a loaded one in the same frame keeps the message',
    (tester) async {
      // A loaded tile schedules the reset of the message for the end of the frame; another
      // tile fails before that callback runs. The newer failure must win.
      var replay = false;
      late TileLayer layer;
      late void Function(void Function()) rebuild;
      final loaded = TileImage(
        vsync: tester,
        coordinates: const TileCoordinates(0, 0, 0),
        imageProvider: MemoryImage(tilePng),
        onLoadComplete: (_) {},
        onLoadError: (_, _, _) {},
        tileDisplay: const TileDisplay.instantaneous(),
        errorImage: null,
        cancelLoading: Completer<void>(),
      );
      addTearDown(loaded.dispose);

      await tester.pumpWidget(
        host(
          Stack(
            children: [
              MapWidget(points: const [cicciano], client: silentTiles()),
              StatefulBuilder(
                builder: (context, setState) {
                  rebuild = setState;
                  if (replay) {
                    replay = false;
                    // Same frame: first the loaded tile is built, then a tile fails.
                    layer.tileBuilder!(context, const SizedBox(), loaded);
                    layer.errorTileCallback!(loaded, 'tile failed', null);
                  }
                  return const SizedBox();
                },
              ),
            ],
          ),
        ),
      );
      layer = tester.widget<TileLayer>(find.byType(TileLayer));
      final message = find.text(MapWidget.unavailableMessage);

      layer.errorTileCallback!(loaded, 'first failure', null);
      await tester.pump();
      expect(message, findsOneWidget);

      // The tile loads after the first failure, and the second failure comes after it.
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 5)),
      );
      loaded
        ..loadError = false
        ..loadFinishedAt = DateTime.now();
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 5)),
      );
      rebuild(() => replay = true);
      await tester.pump();
      await tester.pump();

      expect(message, findsOneWidget);
    },
  );

  group('point colours, text and taps (issue #46)', () {
    Color colourOf(WidgetTester tester, String label) {
      final marker = find.byWidgetPredicate(
        (widget) => widget is RawTooltip && widget.semanticsTooltip == label,
      );
      final DecoratedBox box = tester.widget(
        find.descendant(of: marker, matching: find.byType(DecoratedBox)).last,
      );
      return (box.decoration as BoxDecoration).color!;
    }

    testWidgets(
      'RF_GCO_6 a point colour replaces the gold and the muted grey',
      (tester) async {
        const blue = MapPoint(
          40.9584,
          14.5402,
          'Lotto 1 · Via Roma 10',
          color: Color(0xFF0072B2),
        );
        const mutedGreen = MapPoint(
          40.8506,
          14.4797,
          'Lotto 2 · Piazza Municipio',
          muted: true,
          color: Color(0xFF009E73),
        );
        await tester.pumpWidget(
          host(
            MapWidget(
              points: const [blue, mutedGreen, ottaviano],
              client: silentTiles(),
            ),
          ),
        );

        expect(colourOf(tester, blue.label), const Color(0xFF0072B2));
        expect(colourOf(tester, mutedGreen.label), const Color(0xFF009E73));
        expect(colourOf(tester, ottaviano.label), const Color(0xFFF9B234));
        expect(ottaviano.color, isNull);
        expect(ottaviano.text, isNull);
      },
    );

    testWidgets('RF_GCO_6 a point text is drawn inside its marker', (
      tester,
    ) async {
      const member = MapPoint(40.9584, 14.5402, 'Lotto 1', text: '1');
      const centre = MapPoint(40.8506, 14.4797, 'Centro Lotto 1', text: 'C1');
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [member, centre, cicciano],
            client: silentTiles(),
          ),
        ),
      );

      for (final point in [member, centre]) {
        final marker = find.byWidgetPredicate(
          (widget) =>
              widget is RawTooltip && widget.semanticsTooltip == point.label,
        );
        expect(
          find.descendant(of: marker, matching: find.text(point.text!)),
          findsOneWidget,
        );
      }
      final plain = find.byWidgetPredicate(
        (widget) =>
            widget is RawTooltip && widget.semanticsTooltip == cicciano.label,
      );
      expect(
        find.descendant(of: plain, matching: find.byType(Text)),
        findsNothing,
      );
    });

    testWidgets('RF_GCO_6 with onPointTap a tap gives the index of the point', (
      tester,
    ) async {
      final tapped = <int>[];
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [cicciano, ottaviano],
            client: silentTiles(),
            onPointTap: tapped.add,
          ),
        ),
      );

      final markers = find.byType(RawTooltip);
      await tester.tap(markers.at(1), warnIfMissed: false);
      await tester.pump(const Duration(milliseconds: 200));
      await tester.tap(markers.at(0), warnIfMissed: false);
      await tester.pump(const Duration(milliseconds: 200));

      expect(tapped, [1, 0]);
      // A tap selects the point: the tooltip waits for a long press.
      expect(find.text(cicciano.label), findsNothing);
      expect(
        tester.widget<RawTooltip>(markers.at(0)).triggerMode,
        TooltipTriggerMode.longPress,
      );

      await tester.longPress(markers.at(0), warnIfMissed: false);
      await tester.pump(const Duration(milliseconds: 200));
      expect(find.text(cicciano.label), findsOneWidget);
      expect(tapped, [1, 0]);
      await tester.pump(const Duration(seconds: 2));
    });

    testWidgets('RF_GCO_6 without onPointTap a tap still shows the tooltip', (
      tester,
    ) async {
      await tester.pumpWidget(
        host(
          MapWidget(
            points: const [MapPoint(40.9584, 14.5402, 'Lotto 1', text: '1')],
            client: silentTiles(),
          ),
        ),
      );

      final marker = find.byType(RawTooltip);
      expect(
        tester.widget<RawTooltip>(marker).triggerMode,
        TooltipTriggerMode.tap,
      );
      expect(
        find.descendant(of: marker, matching: find.byType(GestureDetector)),
        findsNothing,
      );
      await tester.tap(marker);
      await tester.pump(const Duration(milliseconds: 200));

      expect(find.text('Lotto 1'), findsOneWidget);
      await tester.pump(const Duration(seconds: 2));
    });
  });
}
