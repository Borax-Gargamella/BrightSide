/// Client of the BrightSide REST API, used by the app and the web app.
library;

import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'api_exception.dart';

/// Calls the BrightSide REST API and decodes its JSON responses.
///
/// Every error becomes an [ApiException]: the error body of the backend
/// (`docs/conventions.md` section 4.1), or `NETWORK_ERROR` when the server
/// cannot be reached.
class ApiClient {
  /// Creates a client for the API at [baseUrl], for example
  /// `https://api.example.org`. Tests pass a mocked [client].
  ApiClient({required String baseUrl, http.Client? client})
    : _baseUrl = baseUrl.endsWith('/')
          ? baseUrl.substring(0, baseUrl.length - 1)
          : baseUrl,
      _client = client ?? http.Client();

  /// Code of the error raised when the server cannot be reached.
  static const networkErrorCode = 'NETWORK_ERROR';

  /// Message of the error raised when the server cannot be reached.
  static const networkErrorMessage =
      'Impossibile contattare il server, riprovare più tardi';

  /// Code of the 401 error: no token, or a token that is expired or logged
  /// out (`docs/conventions.md` section 4.1).
  static const unauthorizedCode = 'UNAUTHORIZED';

  /// Code of the 403 error: an operation the user may not perform, such as
  /// a route of another role (`docs/conventions.md` sections 3.5 and 4.1).
  static const forbiddenCode = 'FORBIDDEN';

  /// Code used when an error response has no valid error body.
  static const internalErrorCode = 'INTERNAL_ERROR';

  /// Message used when an error response has no valid error body.
  static const systemErrorMessage = 'Errore di sistema, riprovare più tardi';

  /// Longest wait for a response (`RNF_PE_1`).
  static const timeout = Duration(seconds: 30);

  final String _baseUrl;
  final http.Client _client;

  /// Access token sent as `Authorization: Bearer <token>`; null when nobody
  /// is logged in.
  String? token;

  /// Called with every [ApiException] just before it is thrown, so that a
  /// client can handle an error once for every page (RNF_AF_2); null by
  /// default.
  void Function(ApiException error)? onError;

  /// Sends a GET request to [path] and returns the decoded JSON body.
  Future<dynamic> get(String path) =>
      _send(() => _client.get(_uri(path), headers: _headers()));

  /// Sends [body] as JSON in a POST request to [path] and returns the decoded
  /// JSON body.
  Future<dynamic> post(String path, Object body) => _send(
    () => _client.post(
      _uri(path),
      headers: _headers(withBody: true),
      body: jsonEncode(body),
    ),
  );

  /// Sends [body] as JSON in a PUT request to [path] and returns the decoded
  /// JSON body.
  Future<dynamic> put(String path, Object body) => _send(
    () => _client.put(
      _uri(path),
      headers: _headers(withBody: true),
      body: jsonEncode(body),
    ),
  );

  /// Sends a DELETE request to [path] and returns the decoded JSON body.
  Future<dynamic> delete(String path) =>
      _send(() => _client.delete(_uri(path), headers: _headers()));

  Uri _uri(String path) =>
      Uri.parse('$_baseUrl${path.startsWith('/') ? path : '/$path'}');

  Map<String, String> _headers({bool withBody = false}) => {
    'Accept': 'application/json',
    if (withBody) 'Content-Type': 'application/json; charset=utf-8',
    if (token != null) 'Authorization': 'Bearer $token',
  };

  Future<dynamic> _send(Future<http.Response> Function() request) async {
    try {
      final http.Response response;
      try {
        response = await request().timeout(timeout);
      } on http.ClientException {
        throw const ApiException(networkErrorCode, networkErrorMessage);
      } on TimeoutException {
        throw const ApiException(networkErrorCode, networkErrorMessage);
      }

      final dynamic body = _decode(response);
      if (response.statusCode >= 200 && response.statusCode < 300) {
        return body;
      }
      throw _toException(body);
    } on ApiException catch (error) {
      // Every error of the request reaches the listener, then the caller.
      onError?.call(error);
      rethrow;
    }
  }

  dynamic _decode(http.Response response) {
    if (response.bodyBytes.isEmpty) {
      return null;
    }
    try {
      return jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      throw const ApiException(internalErrorCode, systemErrorMessage);
    }
  }

  ApiException _toException(dynamic body) {
    final error = body is Map ? body['error'] : null;
    if (error is! Map ||
        error['code'] is! String ||
        error['message'] is! String) {
      return const ApiException(internalErrorCode, systemErrorMessage);
    }
    // docs/conventions.md section 4.1: `fields` is required, a list of strings.
    final fields = error['fields'];
    if (fields is! List || fields.any((field) => field is! String)) {
      return const ApiException(internalErrorCode, systemErrorMessage);
    }
    return ApiException(
      error['code'] as String,
      error['message'] as String,
      List<String>.unmodifiable(fields),
    );
  }
}
