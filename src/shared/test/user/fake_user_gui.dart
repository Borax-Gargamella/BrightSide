import 'dart:async';

import 'package:brightside_core/brightside_core.dart';

/// [UserGUI] that answers without a backend: each test sets what [login]
/// returns or throws, and reads how many times the methods were called.
class FakeUserGui extends UserGUI {
  FakeUserGui() : super(ApiClient(baseUrl: 'http://localhost'), Session());

  /// Role returned by [login].
  String role = 'CITIZEN';

  /// Error thrown by [login] instead of returning [role].
  ApiException? error;

  /// Error that is not an [ApiException], such as one of the device storage,
  /// thrown by [login] when set.
  Object? otherError;

  /// When set, [login] waits for it, so that a test can see the loading state.
  Completer<void>? pending;

  /// Arguments of the calls to [login].
  final List<(String, String)> logins = <(String, String)>[];

  /// Number of calls to [logout].
  int logouts = 0;

  @override
  Future<String> login(String username, String password) async {
    logins.add((username, password));
    await pending?.future;
    final ApiException? failure = error;
    if (failure != null) {
      throw failure;
    }
    final Object? other = otherError;
    if (other != null) {
      throw other;
    }
    return role;
  }

  @override
  Future<void> logout() async {
    logouts++;
  }
}
