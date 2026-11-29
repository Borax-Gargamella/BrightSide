# brightside_core

Code shared by the citizens' app (`src/app/`) and the web app (`src/webapp/`):

| File | What it is |
|---|---|
| `lib/api/api_client.dart` | `ApiClient`: calls the REST API and turns every error into an `ApiException` |
| `lib/api/api_exception.dart` | `ApiException(code, message, fields)`, the error body of `docs/conventions.md` section 4.1 |
| `lib/auth/session.dart` | `Session`: token and role of the logged-in user, kept with `shared_preferences` |
| `lib/widgets/map_widget.dart` | `MapWidget` and `MapPoint`: OpenStreetMap map with markers, attribution and an error message when the tiles do not load (`flutter_map`) |
| `lib/widgets/stato_caricamento.dart` | `StatoCaricamento`: loading indicator |
| `lib/widgets/messaggio_errore.dart` | `MessaggioErrore`: error message with an optional "Riprova" button |
| `lib/widgets/mostra_esito.dart` | `mostraEsito`: outcome of an action in a SnackBar |
| `lib/widgets/errori_campi.dart` | `erroriCampi`: field errors of an `ApiException`, to show under each `TextFormField` |

Import everything with `import 'package:brightside_core/brightside_core.dart';`.
The app and the web app depend on it with a path dependency:

```yaml
dependencies:
  brightside_core:
    path: ../shared
```

## Lint and tests

From `src/shared`:

```sh
flutter pub get
dart run build_runner build --delete-conflicting-outputs   # mocks for the tests
flutter analyze
dart format --output=none --set-exit-if-changed lib test
flutter test --coverage
```
