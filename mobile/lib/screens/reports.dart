import 'dart:convert';
import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../core/labels.dart';
import '../models/customer.dart';
import '../repositories/telco.dart';
import '../services/api.dart';
import '../widgets/common.dart';
import '../widgets/insights.dart';

class ReportsScreen extends StatefulWidget {
  const ReportsScreen(this.repository, {required this.performance, super.key});
  final Telco repository;
  final bool performance;
  @override
  State<ReportsScreen> createState() => _ReportsState();
}

class _ReportsState extends State<ReportsScreen> {
  Record? payload, operations, health;
  String? error, driftError, chart, card;
  Uint8List? image;
  bool busy = false;
  Api get api => widget.repository.api;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) load();
    });
  }

  Future<void> execute(Future<void> Function() task) async {
    if (busy) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await task();
    } catch (failure) {
      if (mounted) error = readable(failure);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> load() => execute(() async {
    if (widget.performance) {
      payload = await api.json('${Telco.data}/performance');
    } else {
      health = await api.json('${Telco.root}/health');
      operations = await api.json('${Telco.data}/operations');
      try {
        payload = await api.json('${Telco.root}/monitoring');
        driftError = null;
      } on ApiFailure catch (failure) {
        if (failure.status != 404) rethrow;
        driftError = 'Aucun rapport de dérive disponible.';
      }
    }
  });

  Future<void> open(String kind, String title) => execute(() async {
    final file = await api.send('${Telco.data}/explanations/$kind');
    chart = title;
    image = kind == 'model-card' ? null : file;
    card = kind == 'model-card' ? utf8.decode(file) : null;
  });

  List<Widget> monitoring() {
    final latency = operations?['latency'] as Record?;
    final items = records(payload?['features']);
    return [
      if (operations?['historical_reports'] == true)
        const Text(
          'Rapports historiques. Prefect et Node-RED sont hors ligne.',
        ),
      MetricCard(
        'Modèle actif',
        'Version ${health?['model_version'] ?? '—'}',
        Icons.memory,
      ),
      Panel(
        'État opérationnel',
        Column(
          children: [
            for (final status in {
              'API': health?['status'] == 'ok',
              'Prefect': operations?['prefect_available'] == true,
              'Node-RED': operations?['node_red_available'] == true,
            }.entries)
              ListTile(
                leading: Icon(
                  status.value
                      ? Icons.check_circle_outline
                      : Icons.warning_amber,
                  color: status.value ? success : warning,
                ),
                title: Text(status.key),
                trailing: Text(status.value ? 'Disponible' : 'À vérifier'),
              ),
            Text(
              'Dernier workflow · ${operations?['last_workflow_state'] ?? 'Aucun état disponible'}',
            ),
          ],
        ),
      ),
      if (latency != null)
        Panel(
          'Latences HTTP archivées',
          Column(
            children: [
              Bars({
                'p50': latency['p50_ms'] as num,
                'p95': latency['p95_ms'] as num,
              }, formatValue: (value) => '${value.toStringAsFixed(2)} ms'),
              Text(
                'Réponses réussies · ${latency['success']} / ${latency['requests']}',
              ),
            ],
          ),
        ),
      if (driftError != null) Text(driftError!),
      if (payload != null)
        Panel(
          'Dérive du lot · ${payload!['rows']} clients',
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (payload!['stale'] == true)
                const Text('Rapport associé à une autre version de modèle.'),
              if (payload!['simulated'] == true)
                const Text('Dérive simulée · démonstration'),
              if (payload!['generated_at'] != null)
                Text('Généré · ${payload!['generated_at']}'),
              Text(payload!['action'].toString()),
              for (final item in items)
                ListTile(
                  dense: true,
                  title: Text(
                    '${labels[item['feature']] ?? item['feature']} · ${item['metric']}',
                  ),
                  subtitle: Text(
                    '${item['score']} · Seuil ${item['threshold']}',
                  ),
                  trailing: Text(
                    item['alert'] == true ? 'Alerte' : 'Normal',
                    style: TextStyle(
                      color: item['alert'] == true ? warning : success,
                    ),
                  ),
                ),
            ],
          ),
        ),
      Panel(
        'Historique des incidents',
        Column(
          children: [
            if (records(operations?['incidents']).isEmpty)
              const Text('Aucun incident disponible.'),
            for (final event in records(operations?['incidents']))
              ListTile(
                title: Text(event['event'].toString()),
                subtitle: Text(
                  '${event['time'] ?? '—'} · ${event['reason'] ?? '—'}',
                ),
              ),
          ],
        ),
      ),
    ];
  }

  List<Widget> performance() {
    final test = payload?['test'] as Record?;
    final metrics = test?['metrics'] as Record?;
    final matrix = test?['confusion_matrix'] as List?;
    final comparison = records(payload?['comparison']);
    return [
      if (test == null) const Text('Rapport de test indisponible.'),
      if (metrics != null)
        Panel(
          'Test indépendant · ${test?['test_rows']} clients',
          Column(
            children: [
              for (final key in [
                'average_precision',
                'f1',
                'roc_auc',
                'precision',
                'recall',
              ])
                if (metrics[key] != null)
                  ListTile(
                    dense: true,
                    title: Text(labels[key]!),
                    trailing: Text((metrics[key] as num).toStringAsFixed(4)),
                  ),
            ],
          ),
        ),
      if (matrix != null)
        Panel(
          'Matrice de confusion',
          Table(
            children: [
              const TableRow(
                children: [Text('Réel / prédit'), Text('Non'), Text('Oui')],
              ),
              for (var i = 0; i < matrix.length; i++)
                TableRow(
                  children: [
                    Text(i == 0 ? 'Non' : 'Oui'),
                    for (final cell in matrix[i] as List) Text(cell.toString()),
                  ],
                ),
            ],
          ),
        ),
      if (comparison.isNotEmpty)
        Panel(
          'Comparaison sur validation · MLflow',
          Column(
            children: [
              Bars(
                {
                  for (final row in comparison)
                    if (row['average_precision'] is num)
                      row['name'].toString(): row['average_precision'] as num,
                },
                scale: 1,
                formatValue: percent,
              ),
              const Text('Précision moyenne sur validation'),
              for (final row in comparison)
                ExpansionTile(
                  title: Text(row['name'].toString()),
                  children: [
                    for (final key in [
                      'average_precision',
                      'f1',
                      'roc_auc',
                      'precision',
                      'recall',
                      'single_p50_ms',
                    ])
                      if (row[key] is num)
                        ListTile(
                          dense: true,
                          title: Text(labels[key] ?? 'Inférence p50 (ms)'),
                          trailing: Text((row[key] as num).toStringAsFixed(4)),
                        ),
                  ],
                ),
            ],
          ),
        ),
      Panel(
        'Explicabilité et équité',
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final item in const {
              'permutation': 'Importance par permutation',
              'shap': 'SHAP global',
              'shap-importance': 'Importance SHAP',
              'shap-local': 'SHAP individuel',
              'lime': 'LIME',
              'lime-stability': 'Stabilité LIME',
              'pdp': 'PDP',
              'fairness': 'Équité',
              'model-card': 'Fiche du modèle',
            }.entries)
              OutlinedButton(
                onPressed: busy ? null : () => open(item.key, item.value),
                child: Text(item.value),
              ),
          ],
        ),
      ),
      if (chart != null)
        Panel(
          chart!,
          image != null
              ? SizedBox(
                  height: 380,
                  child: InteractiveViewer(
                    child: Image.memory(image!, semanticLabel: chart),
                  ),
                )
              : SelectableText(card ?? 'Rapport indisponible.'),
        ),
    ];
  }

  @override
  Widget build(BuildContext context) => Pane([
    OutlinedButton(
      onPressed: busy ? null : load,
      child: const Text('Actualiser'),
    ),
    if (busy) const LinearProgressIndicator(),
    if (error != null) Text(error!),
    ...widget.performance ? performance() : monitoring(),
  ]);
}
