/// Error returned by the BrightSide REST API, or raised by `ApiClient` when the
/// server cannot be reached.
///
/// The fields match the error body of the backend
/// (`docs/conventions.md` section 4.1).
library;

/// An error to show to the user.
class ApiException implements Exception {
  /// Creates an error with its [code], the Italian [message] and the invalid
  /// [fields] of the request.
  const ApiException(this.code, this.message, [this.fields = const []]);

  /// Stable English code that the views can test, such as `INVALID_DATA`.
  final String code;

  /// Italian text shown to the user.
  final String message;

  /// Names of the invalid request fields, to highlight in the form.
  final List<String> fields;

  @override
  String toString() => 'ApiException($code, $message, $fields)';
}
