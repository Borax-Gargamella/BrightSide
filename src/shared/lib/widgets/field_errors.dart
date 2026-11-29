/// Field errors of an [ApiException], to show under the fields of a form
/// (`RNF_US_1`, `RNF_AF_3`).
library;

import '../api/api_exception.dart';

/// Returns, for each invalid field of [exception], the message to show under
/// it.
///
/// The keys are the JSON keys in `ApiException.fields`
/// (`docs/conventions.md` section 4.1) and every value is
/// `ApiException.message`. The map is empty when the error is not about fields.
/// A form uses it as the `errorText` of each `TextFormField`:
///
/// ```dart
/// TextFormField(decoration: InputDecoration(errorText: errors['name']))
/// ```
Map<String, String> fieldErrors(ApiException exception) {
  return {for (final field in exception.fields) field: exception.message};
}
