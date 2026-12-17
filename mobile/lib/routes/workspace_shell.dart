import 'package:material_ui/material_ui.dart';

import '../providers/session.dart';
import '../providers/workspace.dart';
import '../screens/business.dart';
import '../screens/profile.dart';
import '../screens/reports.dart';
import '../widgets/common.dart';

class WorkspaceShell extends StatefulWidget {
  const WorkspaceShell(this.session, {super.key});
  final Session session;
  @override
  State<WorkspaceShell> createState() => _WorkspaceShellState();
}

class _WorkspaceShellState extends State<WorkspaceShell> {
  late final Workspace workspace = Workspace(widget.session.repository);
  int page = 0;
  final visited = {0};
  static const titles = [
    'Tableau de bord',
    'Prédiction individuelle',
    'Analyse des clients',
    'Campagnes',
    'Plus',
    'Surveillance MLOps',
    'Performance et explicabilité',
    'À propos',
    'Mon profil',
  ];

  void select(int index) => setState(() {
    page = index;
    visited.add(index);
  });
  @override
  void dispose() {
    workspace.dispose();
    super.dispose();
  }

  Widget menu() => Pane([
    for (final index in [5, 6, 7, 8])
      Card(
        child: ListTile(
          title: Text(titles[index]),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => select(index),
        ),
      ),
    OutlinedButton(
      onPressed: () async {
        try {
          await widget.session.logout();
        } catch (error) {
          if (mounted) {
            ScaffoldMessenger.of(context)
                .showSnackBar(SnackBar(content: Text(readable(error))));
          }
        }
      },
      child: const Text('Déconnexion'),
    ),
  ]);

  Widget screen(int index) => switch (index) {
    0 || 1 || 2 || 3 => BusinessScreen(workspace, index),
    4 => menu(),
    5 => ReportsScreen(widget.session.repository, performance: false),
    6 => ReportsScreen(widget.session.repository, performance: true),
    7 => const Pane([
      Panel(
        'TELCO RETENTION AI',
        Text('Anticiper. Comprendre. Fidéliser.\nApplication Android · 1.0.0'),
      ),
      Panel(
        'Fonctionnement',
        Text(
          'Flutter communique avec le portail FastAPI. Le moteur de scoring et les comptes PostgreSQL sont partagés avec Streamlit. La surveillance et la comparaison des modèles utilisent des rapports produits par le pipeline MLOps.',
        ),
      ),
      Panel(
        'Limites',
        Text(
          'Une probabilité de résiliation est un score. Le gain des offres est estimé selon des hypothèses. Une revue humaine est nécessaire avant de contacter les clients.',
        ),
      ),
      Panel(
        'Confidentialité et conditions',
        Text(
          'Utilisez des données autorisées et des identifiants pseudonymisés. Les lots importés sont isolés dans votre session mobile. Les fichiers exportés sont enregistrés à l’emplacement que vous choisissez.',
        ),
      ),
    ]),
    _ => ProfileScreen(widget.session),
  };

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(titles[page]),
      leading: page > 4
          ? IconButton(
              tooltip: 'Retour',
              onPressed: () => select(4),
              icon: const Icon(Icons.arrow_back),
            )
          : null,
    ),
    body: IndexedStack(
      index: page,
      children: [
        for (var index = 0; index < titles.length; index++)
          visited.contains(index) ? screen(index) : const SizedBox.shrink(),
      ],
    ),
    bottomNavigationBar: NavigationBar(
      selectedIndex: page > 4 ? 4 : page,
      onDestinationSelected: select,
      destinations: const [
        NavigationDestination(
          icon: Icon(Icons.dashboard_outlined),
          label: 'Accueil',
        ),
        NavigationDestination(
          icon: Icon(Icons.person_search_outlined),
          label: 'Prédiction',
        ),
        NavigationDestination(
          icon: Icon(Icons.groups_outlined),
          label: 'Clients',
        ),
        NavigationDestination(
          icon: Icon(Icons.campaign_outlined),
          label: 'Campagnes',
        ),
        NavigationDestination(icon: Icon(Icons.more_horiz), label: 'Plus'),
      ],
    ),
  );
}
