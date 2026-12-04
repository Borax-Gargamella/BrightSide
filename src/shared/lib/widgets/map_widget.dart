import 'package:flutter/scheduler.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

/// A place shown on a [MapWidget], with the label of its tooltip.
@immutable
class MapPoint {
  /// Creates a point at [latitude] and [longitude], in decimal degrees.
  ///
  /// A [muted] point is drawn in grey instead of gold, for something that is
  /// no longer active, such as a closed lot (issue #45). A [color] replaces
  /// both, and a short [text] is drawn inside the marker (issue #46).
  const MapPoint(
    this.latitude,
    this.longitude,
    this.label, {
    this.muted = false,
    this.color,
    this.text,
  });

  /// Latitude in decimal degrees.
  final double latitude;

  /// Longitude in decimal degrees.
  final double longitude;

  /// Text shown in the marker's tooltip and read by screen readers.
  final String label;

  /// Whether the marker is grey: the label should say why, because the colour
  /// alone is not enough for every user.
  final bool muted;

  /// Fill colour of the marker, instead of gold or of the [muted] grey.
  ///
  /// The colour alone is not enough for every user: give the same information
  /// in [label] and, when it helps, in [text].
  final Color? color;

  /// One or two characters drawn inside the marker, such as a lot number
  /// ("1") or a lot centre ("C1"): a cue that does not depend on colour.
  final String? text;
}

/// OpenStreetMap map with one marker per point (`RNF_IN_1`, `docs/conventions.md` 5.1).
///
/// The attribution "© OpenStreetMap contributors" is always visible (5.4). When a tile
/// cannot be downloaded, the map shows [MapWidget.unavailableMessage] (`RNF_US_1`) until
/// a tile loads again, for example when the user moves the map after the network is back.
class MapWidget extends StatefulWidget {
  /// Creates a map with [points], centred on [center] at [zoom].
  ///
  /// When [center] is null the map is centred on the mean of [points], or on Italy when
  /// there are no points. [client] downloads the tiles; tests pass a fake one.
  ///
  /// [center] and [zoom] (and [points], for the default centre) only set the initial view:
  /// after that the user moves the map, and a later change does not move it. The markers
  /// always follow [points]. To show another place, give the widget a new [Key].
  const MapWidget({
    super.key,
    required this.points,
    this.center,
    this.zoom = 11,
    this.client,
    this.onPointTap,
  });

  /// Places to mark on the map.
  final List<MapPoint> points;

  /// Initial centre of the map; see the constructor for the default.
  final LatLng? center;

  /// Initial zoom level.
  final double zoom;

  /// HTTP client for the tiles; flutter_map creates its own when null.
  ///
  /// Read once, when the map is first built: a later change has no effect.
  final http.Client? client;

  /// Called with the index in [points] of the marker the user taps.
  ///
  /// When it is set, a tap selects the point and the tooltip with the label
  /// opens on long press (or on hover, with a mouse); when it is null, a tap
  /// opens the tooltip.
  final ValueChanged<int>? onPointTap;

  /// OpenStreetMap tile URL (tile usage policy: https://operations.osmfoundation.org/policies/tiles/).
  static const tileUrl = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';

  /// Application name sent in the tiles' User-Agent, as the tile usage policy asks.
  static const userAgentPackageName = 'it.unisa.brightside';

  /// Attribution required by the OpenStreetMap licence.
  static const attribution = '© OpenStreetMap contributors';

  /// Message shown when the tiles cannot be loaded (RAD, UC_GI_1 4.b1).
  static const unavailableMessage =
      'Impossibile connettersi al Servizio Mappe, riprovare più tardi';

  /// Centre used when there are no points and no [center]: the middle of Italy.
  static const italyCenter = LatLng(41.87, 12.57);

  /// Colour of a muted marker ([MapPoint.muted]): grey instead of gold.
  static const mutedColor = Color(0xFF8C8C8D);

  @override
  State<MapWidget> createState() => _MapWidgetState();
}

class _MapWidgetState extends State<MapWidget> {
  static const _amber = Color(0xFFF9B234);
  static const _black = Color(0xFF030304);
  static const _white = Color(0xFFFFFFFF);

  bool _tilesFailed = false;
  DateTime? _failedAt;

  // Created once and disposed by the TileLayer when it leaves the tree. The TileLayer
  // stays in the tree as long as this State (the Stack below never changes shape), so a
  // disposed provider is never reused: keep it so if you change build().
  late final TileProvider _tileProvider = NetworkTileProvider(
    httpClient: widget.client,
    // An HTTP error is a failure even when its body is an image (for example the "access
    // blocked" tile of OpenStreetMap), so that the user sees the message.
    attemptDecodeOfHttpErrorResponses: false,
  );

  LatLng get _center {
    final center = widget.center;
    if (center != null) return center;
    final points = widget.points;
    if (points.isEmpty) return MapWidget.italyCenter;
    final latitude =
        points.map((point) => point.latitude).reduce((a, b) => a + b) /
        points.length;
    final longitude =
        points.map((point) => point.longitude).reduce((a, b) => a + b) /
        points.length;
    return LatLng(latitude, longitude);
  }

  /// Runs [change] now, or after the current frame when one is being built.
  void _setStateSafely(VoidCallback change) {
    if (SchedulerBinding.instance.schedulerPhase ==
        SchedulerPhase.persistentCallbacks) {
      SchedulerBinding.instance.addPostFrameCallback((_) {
        if (mounted) setState(change);
      });
    } else if (mounted) {
      setState(change);
    }
  }

  void _onTileError(TileImage tile, Object error, StackTrace? stackTrace) {
    _failedAt = DateTime.now();
    if (_tilesFailed || !mounted) return;
    _setStateSafely(() => _tilesFailed = true);
  }

  /// Hides the message once a tile has loaded after the last failure.
  Widget _buildTile(BuildContext context, Widget tileWidget, TileImage tile) {
    final failedAt = _failedAt;
    final loadedAt = tile.loadFinishedAt;
    if (_tilesFailed &&
        failedAt != null &&
        !tile.loadError &&
        loadedAt != null &&
        loadedAt.isAfter(failedAt)) {
      _setStateSafely(() {
        // During a build the change waits for the end of the frame, and another tile
        // may fail meanwhile: only a load newer than the latest failure hides the message.
        final latestFailure = _failedAt;
        if (latestFailure == null || loadedAt.isAfter(latestFailure)) {
          _tilesFailed = false;
        }
      });
    }
    return tileWidget;
  }

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        FlutterMap(
          options: MapOptions(initialCenter: _center, initialZoom: widget.zoom),
          children: [
            TileLayer(
              urlTemplate: MapWidget.tileUrl,
              userAgentPackageName: MapWidget.userAgentPackageName,
              tileProvider: _tileProvider,
              errorTileCallback: _onTileError,
              tileBuilder: _buildTile,
            ),
            MarkerLayer(
              markers: [
                for (final (index, point) in widget.points.indexed)
                  Marker(
                    point: LatLng(point.latitude, point.longitude),
                    width: 28,
                    height: 28,
                    child: _MapMarker(
                      label: point.label,
                      color:
                          point.color ??
                          (point.muted
                              ? MapWidget.mutedColor
                              : _MapWidgetState._amber),
                      text: point.text,
                      onTap: widget.onPointTap == null
                          ? null
                          : () => widget.onPointTap!(index),
                    ),
                  ),
              ],
            ),
          ],
        ),
        const Positioned(right: 0, bottom: 0, child: _Attribution()),
        if (_tilesFailed)
          Positioned(
            left: 8,
            right: 8,
            top: 8,
            child: Semantics(
              liveRegion: true,
              child: DecoratedBox(
                decoration: BoxDecoration(
                  color: _black,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: const Padding(
                  padding: EdgeInsets.all(12),
                  child: Text(
                    MapWidget.unavailableMessage,
                    style: TextStyle(color: _white, fontSize: 14),
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

/// Round marker whose tooltip shows the point's label.
///
/// With [onTap] a tap calls it and the tooltip opens on long press or hover;
/// without it a tap opens the tooltip.
class _MapMarker extends StatelessWidget {
  const _MapMarker({
    required this.label,
    required this.color,
    this.text,
    this.onTap,
  });

  final String label;
  final Color color;
  final String? text;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final text = this.text;
    Widget marker = DecoratedBox(
      decoration: BoxDecoration(
        color: color,
        shape: BoxShape.circle,
        border: Border.all(color: _MapWidgetState._black, width: 3),
      ),
      child: text == null
          ? null
          : Center(
              // The label already says it to screen readers.
              child: ExcludeSemantics(
                child: Text(
                  text,
                  maxLines: 1,
                  style: TextStyle(
                    // Dark text on light colours, white text on dark ones.
                    color: color.computeLuminance() > 0.4
                        ? _MapWidgetState._black
                        : _MapWidgetState._white,
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                    height: 1,
                  ),
                ),
              ),
            ),
    );
    final onTap = this.onTap;
    if (onTap != null) {
      marker = GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: marker,
      );
    }
    return RawTooltip(
      semanticsTooltip: label,
      triggerMode: onTap == null
          ? TooltipTriggerMode.tap
          : TooltipTriggerMode.longPress,
      tooltipBuilder: (context, animation) => FadeTransition(
        opacity: animation,
        child: DecoratedBox(
          decoration: BoxDecoration(
            color: _MapWidgetState._black,
            borderRadius: BorderRadius.circular(4),
          ),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            child: Text(
              label,
              style: const TextStyle(
                color: _MapWidgetState._white,
                fontSize: 12,
              ),
            ),
          ),
        ),
      ),
      child: marker,
    );
  }
}

/// OpenStreetMap attribution, always visible in the bottom-right corner.
class _Attribution extends StatelessWidget {
  const _Attribution();

  @override
  Widget build(BuildContext context) {
    return const DecoratedBox(
      decoration: BoxDecoration(color: Color(0xCCFFFFFF)),
      child: Padding(
        padding: EdgeInsets.symmetric(horizontal: 6, vertical: 2),
        child: Text(
          MapWidget.attribution,
          style: TextStyle(color: _MapWidgetState._black, fontSize: 12),
        ),
      ),
    );
  }
}
