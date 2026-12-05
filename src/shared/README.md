# brightside_core

Code shared by the citizens' app (`src/app/`) and the web app (`src/webapp/`):

| File | What it is |
|---|---|
| `lib/api/api_client.dart` | `ApiClient`: calls the REST API and turns every error into an `ApiException` |
| `lib/api/api_exception.dart` | `ApiException(code, message, fields)`, the error body of `docs/conventions.md` section 4.1 |
| `lib/auth/session.dart` | `Session`: token, role and profile id of the logged-in user, kept with `shared_preferences` |
| `lib/user/user_gui.dart` | `UserGUI`: login and logout through the REST API, keeping the `Session` and the token of the `ApiClient` in step |
| `lib/user/login_view.dart` | `LoginView`: login page of the app (below 900 px of width) and of the web app |
| `lib/user/goodbye_view.dart` | `GoodbyeView`: "Arrivederci!" page after the logout, with an "Accedi" button |
| `lib/user/logout_button.dart` | `LogoutButton`: the "Esci" button |
| `lib/theme/brightside_theme.dart` | Colours, shapes and `BrightSideColors` of the UI specs (palette of the PMs' mockups), used by the app and the web app |
| `assets/images/` | BrightSide logo, light and dark (`packages/brightside_core/assets/images/...`) |
| `lib/widgets/map_widget.dart` | `MapWidget` and `MapPoint`: OpenStreetMap map with markers, attribution and an error message when the tiles do not load (`flutter_map`) |
| `lib/widgets/loading_indicator.dart` | `LoadingIndicator`: loading indicator |
| `lib/widgets/error_message.dart` | `ErrorMessage`: error message with an optional "Riprova" button |
| `lib/widgets/show_outcome.dart` | `showOutcome`: outcome of an action in a SnackBar |
| `lib/widgets/field_errors.dart` | `fieldErrors`: field errors of an `ApiException`, to show under each `TextFormField` |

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
