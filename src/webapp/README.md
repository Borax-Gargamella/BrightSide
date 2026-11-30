# Web app

Flutter Web project for municipalities, installers, regions and admins (`brightside_webapp`).
It depends on the shared package `brightside_core` in `src/shared/`.
Lint: `flutter analyze` and `dart format`. Tests: `flutter test --coverage`, mocks with `mockito`.

## Run locally

From `src/webapp/`:

```sh
flutter pub get
flutter run -d chrome          # development, backend on Render
flutter run -d chrome --dart-define=API_BASE_URL=http://localhost:5000   # backend on this computer
flutter build web              # production build in build/web
```

## Structure

| Path | What it is |
|---|---|
| `lib/main.dart` | Loads the saved `Session` and starts the app |
| `lib/app.dart` | `WebApp`: the `MaterialApp` and its routes; `apiBaseUrl` (`--dart-define=API_BASE_URL`) |
| `lib/routes.dart` | `AppRoute`, the routes and the menu items of each role (`Routes.forRole`); `/login` when nobody is logged in and `/goodbye` after the logout (`LoginView`, `GoodbyeView` of `brightside_core`) |
| `lib/shell/` | `AppShell` (top bar with logo, page name and "Esci"; rounded card with the side menu and the page) and `EmptyPage` ("In arrivo") |

Menu items per role (`Session.role`, values of the `Role` enum in `docs/conventions.md`):

| Role | Items |
|---|---|
| `MUNICIPALITY` | Dashboard, Nuova campagna |
| `REGION` | Gestione Comuni, Gestione Installatori |
| `INSTALLER` | Campagne |
| `ADMIN` | Regione |

The views of each subsystem go in `lib/<subsystem>/` (`municipality`, `region`, `installer`, `admin`, `user`), as in `docs/conventions.md` 5.3.
