/// Route names of the citizen app.
///
/// The next issues add their screens here, so that every navigation call
/// uses a constant instead of a string.
abstract final class Routes {
  /// Home: the shell with the bottom navigation, on its "Home" tab.
  static const String home = '/';

  /// "Immobili" tab, the "I miei immobili" section (UC_GCI_15).
  static const String myProperties = '/my-properties';

  /// "Campagne" tab.
  static const String campaigns = '/campaigns';

  /// "Profilo" tab.
  static const String profile = '/profile';

  /// Login page, the first page when nobody is logged in (RF_GU_1).
  static const String login = '/login';

  /// "Crea il tuo account" page, opened from the login (RF_GCI_12).
  static const String registration = '/registration';

  /// "Arrivederci!" page, shown after the logout (RF_GU_4).
  static const String goodbye = '/goodbye';
}
