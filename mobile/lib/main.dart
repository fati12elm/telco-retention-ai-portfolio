import 'package:material_ui/material_ui.dart';

import 'providers/session.dart';
import 'repositories/telco.dart';
import 'routes/workspace_shell.dart';
import 'screens/access.dart';
import 'services/api.dart';
import 'theme/telco_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    final session = Session(Telco(Api()));
    runApp(TelcoApp(session: session));
    session.initialize();
  } on FormatException catch (error) {
    runApp(
      MaterialApp(
        theme: telcoTheme,
        home: Scaffold(
          body: Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Text(error.message),
            ),
          ),
        ),
      ),
    );
  }
}

class TelcoApp extends StatelessWidget {
  const TelcoApp({required this.session, super.key});
  final Session session;
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'TELCO RETENTION AI',
    theme: telcoTheme,
    debugShowCheckedModeBanner: false,
    locale: const Locale('fr'),
    supportedLocales: const [Locale('fr')],
    localizationsDelegates: GlobalMaterialLocalizations.delegates,
    home: ListenableBuilder(
      listenable: session,
      builder: (context, _) {
        if (!session.ready) {
          return Scaffold(
            body: Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Brand(),
                  const SizedBox(height: 24),
                  const CircularProgressIndicator(),
                  if (session.api.isRender)
                    const Padding(
                      padding: EdgeInsets.all(16),
                      child: Text(
                        'Connexion au serveur. Le premier démarrage peut prendre un moment.',
                      ),
                    ),
                ],
              ),
            ),
          );
        }
        return session.user == null
            ? AccessScreen(session)
            : WorkspaceShell(session, key: ValueKey(session.user!['id']));
      },
    ),
  );
}
