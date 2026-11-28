# App

Flutter project for the citizens' Android app, created with `flutter create --platforms=android`.
Minimum Android version: 12 (API 31). It depends on the shared package `brightside_core` (`../shared`).
Lint: `flutter analyze` and `dart format`. Tests: `flutter test --coverage`, mocks with `mockito`.

Run from this folder:

```sh
flutter pub get
flutter run                 # on an Android 12+ emulator or device
flutter build apk --debug   # what CI builds
```

Folder layout inside `lib/`: `docs/conventions.md` 5.2.
