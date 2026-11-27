import 'package:brightside_core/brightside_core.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';

/// Loads the saved session and starts the web app.
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final session = Session();
  await session.load();
  runApp(WebApp(session: session));
}
