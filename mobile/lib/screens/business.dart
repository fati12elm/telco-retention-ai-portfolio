import 'dart:convert';
import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../core/labels.dart';
import '../models/customer.dart';
import '../providers/workspace.dart';
import '../repositories/telco.dart';
import '../services/api.dart';
import '../services/files.dart';
import '../widgets/common.dart';
import '../widgets/insights.dart';

const numeric = ['tenure', 'MonthlyCharges', 'TotalCharges'];
const csvColumns = [
  'customerID',
  'risk',
  'segment',
  'tenure',
  'MonthlyCharges',
  'TotalCharges',
  'Contract',
  'InternetService',
  'PaymentMethod',
  'TechSupport',
  'OnlineSecurity',
  'PaperlessBilling',
  'SeniorCitizen',
];

class BusinessScreen extends StatefulWidget {
  const BusinessScreen(this.workspace, this.page, {super.key});
  final Workspace workspace;
  final int page;
  @override
  State<BusinessScreen> createState() => _BusinessState();
}

class _BusinessState extends State<BusinessScreen> {
  final predictionForm = GlobalKey<FormState>();
  final inputs = <String, TextEditingController>{};
  final values = <String, dynamic>{};
  Record? schema, prediction, result;
  List<Record>? campaignRows;
  String? campaignSource, feedback, chosenSegment, chosenContract;
  String query = '', campaignQuery = '';
  DateTime month = DateTime.now();
  bool busy = false;
  Workspace get workspace => widget.workspace;
  Telco get repo => workspace.repository;

  @override
  void initState() {
    super.initState();
    if (widget.page == 0 && workspace.lot == null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) perform(workspace.demo);
      });
    }
    if (widget.page == 1 || widget.page == 3) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) perform(loadContract);
      });
    }
  }

  Future<void> loadContract() async {
    final data = await workspace.contract();
    schema = data['schema'] as Record;
    for (final entry in (data['campaign_defaults'] as Record).entries) {
      final n = entry.value as num;
      inputs.putIfAbsent(
        entry.key,
        () => TextEditingController(
          text: (entry.key == 'assumed_retention_effect' ? n * 100 : n)
              .toString(),
        ),
      );
    }
  }

  @override
  void dispose() {
    for (final field in inputs.values) {
      field.dispose();
    }
    super.dispose();
  }

  Future<void> perform(Future<void> Function() action) async {
    if (busy) return;
    setState(() {
      busy = true;
      feedback = null;
    });
    try {
      await action();
    } catch (error) {
      if (mounted) feedback = readable(error);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> pick({required bool campaign}) async {
    final selected = await pickCsv();
    if (selected == null) return;
    final (name, content) = selected;
    final customers = await repo.import(content);
    if (campaign) {
      campaignRows = customers;
      campaignSource = name;
      result = null;
    } else {
      await workspace.setLot(name, customers);
      query = '';
      chosenSegment = null;
      chosenContract = null;
      feedback = '${customers.length} clients analysés.';
    }
  }

  Widget action(
    String label,
    Future<void> Function() task, {
    bool primary = false,
  }) => primary
      ? FilledButton(
          onPressed: busy ? null : () => perform(task),
          child: Text(label),
        )
      : OutlinedButton(
          onPressed: busy ? null : () => perform(task),
          child: Text(label),
        );

  Widget segmentation(ScoredLot lot, List<Record> rows) {
    final count = {'Faible': 0, 'Intermédiaire': 0, 'Élevé': 0};
    for (final record in rows) {
      final tier = lot.segment(record['risk'] as num);
      count[tier] = count[tier]! + 1;
    }
    return Panel('Segments de risque', RiskDonut(count));
  }

  Widget distribution(List<Record> rows) {
    final bins = List<int>.filled(5, 0);
    for (final row in rows) {
      bins[((row['risk'] as num) * 5).floor().clamp(0, 4)]++;
    }
    return Panel('Distribution des scores', Histogram(bins));
  }

  List<Widget> overview() {
    final lot = workspace.lot;
    return [
      action('Actualiser le lot IBM', workspace.demo),
      if (lot == null) const Text('Aucun lot analysé disponible.'),
      if (lot != null) ...[
        Panel(
          'Source · ${lot.source}',
          Text('Modèle v${lot.version} · Seuil ${percent(lot.threshold)}'),
        ),
        LayoutBuilder(
          builder: (context, constraints) {
            final rows = lot.rows;
            final width = constraints.maxWidth >= 660
                ? (constraints.maxWidth - 24) / 3
                : constraints.maxWidth;
            return Wrap(
              spacing: 12,
              runSpacing: 8,
              children: [
                for (final metric in <String, String>{
                  'Clients analysés': '${rows.length} clients',
                  'Risque moyen': rows.isEmpty
                      ? '—'
                      : percent(mean(rows, 'risk')),
                  'Risque élevé':
                      '${rows.where((row) => (row['risk'] as num) >= lot.threshold).length} clients',
                }.entries)
                  SizedBox(
                    width: width,
                    child: MetricCard(
                      metric.key,
                      metric.value,
                      switch (metric.key) {
                        'Clients analysés' => Icons.groups_outlined,
                        'Risque élevé' => Icons.warning_amber,
                        _ => Icons.insights_outlined,
                      },
                      color: riskColor(
                        metric.key == 'Risque élevé' ? 'Élevé' : 'Faible',
                      ),
                    ),
                  ),
              ],
            );
          },
        ),
        segmentation(lot, lot.rows),
        distribution(lot.rows),
      ],
    ];
  }

  List<Widget> predict() => [
    if (schema == null) action('Charger le formulaire', loadContract),
    if (schema != null)
      Form(
        key: predictionForm,
        child: Panel(
          'Variables du modèle',
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (final section in const {
                'Ancienneté et offre': [
                  'tenure',
                  'Contract',
                  'InternetService',
                ],
                'Charges et facturation': [
                  'MonthlyCharges',
                  'TotalCharges',
                  'PaymentMethod',
                  'PaperlessBilling',
                ],
                'Services et profil': [
                  'TechSupport',
                  'OnlineSecurity',
                  'SeniorCitizen',
                ],
              }.entries) ...[
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 10),
                  child: Text(
                    section.key,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                for (final key in section.value)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: field(key, schema![key] as Record),
                  ),
              ],
              action('Calculer le risque', () async {
                if (predictionForm.currentState!.validate()) {
                  predictionForm.currentState!.save();
                  prediction = await repo.predict(values);
                }
              }, primary: true),
              TextButton(
                onPressed: busy
                    ? null
                    : () => setState(() {
                        predictionForm.currentState?.reset();
                        for (final key in numeric) {
                          inputs[key]?.clear();
                        }
                        values.clear();
                        prediction = null;
                      }),
                child: const Text('Réinitialiser'),
              ),
            ],
          ),
        ),
      ),
    if (prediction case final result?) ...[
      Panel(
        'Probabilité de résiliation · Modèle v${result['model_version']}',
        RiskGauge(
          result['risk'] as num,
          result['threshold'] as num,
          result['high_risk'] == true
              ? 'Élevé'
              : (result['risk'] as num) >= (result['threshold'] as num) / 2
              ? 'Intermédiaire'
              : 'Faible',
        ),
      ),
      Panel(
        'Facteurs explicatifs',
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SignedBars({
              for (final factor in records(result['explanations']))
                labels[factor['feature']] ?? factor['feature'].toString():
                    factor['delta_probability'] as num,
            }, percent),
            for (final factor in records(result['explanations'])) ...[
              Text(
                '${labels[factor['feature']] ?? factor['feature']} · ${percent(factor['delta_probability'])}',
              ),
              Text('Référence · ${factor['reference']}'),
              if ((factor['delta_probability'] as num) > 0 &&
                  suggestions[factor['feature']] != null)
                Text(suggestions[factor['feature']]!),
            ],
            const Text(
              'Comparaison avec des valeurs de référence. Les effets sur la rétention restent à mesurer.',
            ),
          ],
        ),
      ),
    ],
  ];

  Widget field(String key, Record metadata) {
    final choices = metadata['enum'] as List?;
    if (choices != null) {
      return DropdownButtonFormField<dynamic>(
        decoration: InputDecoration(labelText: labels[key]),
        isExpanded: true,
        items: [
          for (final value in choices)
            DropdownMenuItem(
              value: value,
              child: Text(
                key == 'SeniorCitizen'
                    ? (value == 1 ? 'Senior' : 'Non senior')
                    : options[value] ?? value.toString(),
              ),
            ),
        ],
        onChanged: busy ? null : (_) {},
        onSaved: (value) => values[key] = value,
        validator: (value) => value == null ? 'Choisissez une valeur.' : null,
      );
    }
    return TextFormField(
      controller: inputs.putIfAbsent(key, TextEditingController.new),
      keyboardType: const TextInputType.numberWithOptions(decimal: true),
      decoration: InputDecoration(
        labelText: labels[key],
        helperText: '${metadata['minimum']} à ${metadata['maximum']}',
      ),
      validator: (raw) {
        final n = num.tryParse(raw?.replaceAll(',', '.') ?? '');
        return n == null ||
                !n.isFinite ||
                n < metadata['minimum'] ||
                n > metadata['maximum'] ||
                (metadata['type'] == 'integer' && n % 1 != 0)
            ? 'Valeur hors format ou limites.'
            : null;
      },
      onSaved: (raw) {
        final parsed = num.parse(raw!.replaceAll(',', '.'));
        values[key] = metadata['type'] == 'integer' ? parsed.toInt() : parsed;
      },
    );
  }

  void customer(Record row) => showModalBottomSheet<void>(
    context: context,
    showDragHandle: true,
    builder: (context) => Pane([
      Text(
        row['customerID'].toString(),
        style: Theme.of(context).textTheme.titleLarge,
      ),
      if (row['risk'] is num) Text('Risque · ${percent(row['risk'])}'),
      for (final key in labels.keys.where(row.containsKey))
        ListTile(
          dense: true,
          title: Text(labels[key]!),
          subtitle: Text(options[row[key]] ?? row[key].toString()),
        ),
    ]),
  );

  List<Widget> analysis() {
    final lot = workspace.lot;
    final rows = [
      if (lot != null)
        for (final row in lot.rows)
          if ((chosenSegment == null ||
                  lot.segment(row['risk'] as num) == chosenSegment) &&
              (chosenContract == null || row['Contract'] == chosenContract) &&
              row['customerID'].toString().toLowerCase().contains(
                query.toLowerCase(),
              ))
            row,
    ];
    return [
      const Text('CSV UTF-8 · 8 Mio et 10 000 clients maximum.'),
      action(
        'Importer et analyser un CSV',
        () => pick(campaign: false),
        primary: true,
      ),
      action(
        'Télécharger le modèle CSV',
        () async => saveFile(
          'modele_clients.csv',
          await repo.api.send('${Telco.data}/template'),
        ),
      ),
      action('Revenir au lot IBM', () async {
        await workspace.demo();
        chosenSegment = null;
        chosenContract = null;
        query = '';
      }),
      if (lot != null) ...[
        Text(
          '${lot.source} · Modèle v${lot.version} · Seuil ${percent(lot.threshold)}',
        ),
        TextFormField(
          key: ObjectKey(lot),
          decoration: const InputDecoration(
            labelText: 'Rechercher un identifiant',
          ),
          onChanged: (value) => setState(() => query = value),
        ),
        DropdownButtonFormField<String>(
          key: ValueKey((lot, 'segment')),
          initialValue: chosenSegment,
          decoration: const InputDecoration(labelText: 'Segment de risque'),
          items: [
            for (final tier in ['Tous', 'Faible', 'Intermédiaire', 'Élevé'])
              DropdownMenuItem(value: tier, child: Text(tier)),
          ],
          onChanged: (value) =>
              setState(() => chosenSegment = value == 'Tous' ? null : value),
        ),
        DropdownButtonFormField<String>(
          key: ValueKey((lot, 'contract')),
          initialValue: chosenContract,
          decoration: const InputDecoration(labelText: 'Contrat'),
          items: [
            for (final contract in [
              'Tous',
              'Month-to-month',
              'One year',
              'Two year',
            ])
              DropdownMenuItem(
                value: contract,
                child: Text(options[contract] ?? contract),
              ),
          ],
          onChanged: (value) =>
              setState(() => chosenContract = value == 'Tous' ? null : value),
        ),
        Text('${rows.length} / ${lot.scores.length} clients'),
        segmentation(lot, rows),
        distribution(rows),
        if (rows.isNotEmpty) ...[
          for (final field in ['Contract', 'InternetService', 'TechSupport'])
            Panel(labels[field]!, Bars(group(rows, field))),
          Panel(
            'Ancienneté et charges',
            Text(
              'Ancienneté moyenne : ${mean(rows, 'tenure').toStringAsFixed(1)} mois\nCharges mensuelles moyennes : ${mean(rows, 'MonthlyCharges').toStringAsFixed(2)}',
            ),
          ),
        ],
        action(
          'Exporter les scores filtrés',
          () async => saveFile(
            'scores_filtres.csv',
            await repo.spreadsheet(
              csvColumns,
              rows
                  .map(
                    (row) => {
                      ...row,
                      'segment': lot.segment(row['risk'] as num),
                    },
                  )
                  .toList(),
            ),
          ),
        ),
        customerList(rows),
      ],
    ];
  }

  Map<String, int> group(List<Record> rows, String field) {
    final result = <String, int>{};
    for (final row in rows) {
      final label = options[row[field]] ?? row[field].toString();
      result.update(label, (n) => n + 1, ifAbsent: () => 1);
    }
    return result;
  }

  num mean(List<Record> rows, String field) =>
      rows.fold<num>(0, (n, row) => n + (row[field] as num)) / rows.length;

  Widget customerList(List<Record> rows) => Panel(
    'Clients',
    rows.isEmpty
        ? const Text('Aucun client ne correspond.')
        : SizedBox(
            height: 300,
            child: ListView.builder(
              itemCount: rows.length,
              itemBuilder: (_, index) {
                final row = rows[index];
                return ListTile(
                  title: Text(row['customerID'].toString()),
                  subtitle: Text('Risque · ${percent(row['risk'])}'),
                  trailing: workspace.lot == null
                      ? null
                      : Chip(
                          label: Text(
                            workspace.lot!.segment(row['risk'] as num),
                          ),
                          labelStyle: TextStyle(
                            color: riskColor(
                              workspace.lot!.segment(row['risk'] as num),
                            ),
                          ),
                        ),
                  onTap: () => customer(row),
                );
              },
            ),
          ),
  );

  num budgetRatio(Record summary) {
    final budget = summary['assumptions']['budget_mad'] as num;
    return budget == 0 ? 0 : (summary['total_offer_cost_mad'] as num) / budget;
  }

  List<Widget> campaigns() {
    final summary = result?['summary'] as Record?;
    final targets = records(result?['targeting']);
    final sensitivity = records(summary?['sensitivity']);
    const scenarios = ['Pessimiste', 'Central', 'Optimiste'];
    final monthLabel =
        '${month.year}-${month.month.toString().padLeft(2, '0')}';
    final settings = workspace.catalog?['campaign_defaults'] as Record?;
    return [
      const Text(
        'Les gains sont des estimations fondées sur les hypothèses de la campagne.',
      ),
      action('Importer un lot CSV', () => pick(campaign: true)),
      action('Utiliser le lot IBM', () async {
        final demo = await repo.demo();
        campaignRows = records(demo['customers']);
        campaignSource = demo['source'];
        result = null;
      }),
      if (workspace.lot case final lot?)
        action('Utiliser le dernier lot analysé', () async {
          campaignRows = lot.customers;
          campaignSource = lot.source;
          result = null;
        }),
      if (campaignSource != null)
        Text('Source · $campaignSource · ${campaignRows?.length ?? 0} clients'),
      OutlinedButton(
        onPressed: busy
            ? null
            : () async {
                final date = await showDatePicker(
                  context: context,
                  initialDate: month,
                  firstDate: DateTime(2020),
                  lastDate: DateTime(2100),
                  helpText: 'Sélectionner le mois',
                );
                if (date != null && mounted) setState(() => month = date);
              },
        child: Text('Mois · $monthLabel'),
      ),
      if (settings == null) action('Charger les hypothèses', loadContract),
      if (settings != null)
        for (final key in settings.keys)
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: TextField(
              controller: inputs[key],
              decoration: InputDecoration(labelText: labels[key]),
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
            ),
          ),
      FilledButton(
        onPressed: busy || campaignRows == null || settings == null
            ? null
            : () => perform(() async {
                final configured = <String, dynamic>{};
                for (final key in settings.keys) {
                  final n = num.tryParse(
                    inputs[key]!.text.replaceAll(',', '.'),
                  );
                  if (n == null ||
                      !n.isFinite ||
                      n < 0 ||
                      (key == 'months' && n % 1 != 0)) {
                    throw ApiFailure(422, 'Vérifiez ${labels[key]}.');
                  }
                  configured[key] = key == 'months'
                      ? n.toInt()
                      : key == 'assumed_retention_effect'
                      ? n / 100
                      : n;
                }
                final response = await repo.campaign(campaignRows!, configured);
                result = {
                  ...response,
                  'campaign_month': monthLabel,
                  'source': campaignSource,
                };
              }),
        child: const Text('Générer le ciblage'),
      ),
      if (summary != null) ...[
        MetricCard(
          'Ciblage · ${result!['campaign_month']}',
          '${summary['targeted']} / ${summary['total_customers']} clients',
          Icons.groups_outlined,
        ),
        MetricCard(
          'Coût des offres',
          mad(summary['total_offer_cost_mad']),
          Icons.payments_outlined,
        ),
        MetricCard(
          'Gain net estimé',
          mad(summary['expected_net_gain_mad']),
          Icons.insights_outlined,
          color: (summary['expected_net_gain_mad'] as num) < 0
              ? riskColor('Élevé')
              : riskColor('Faible'),
        ),
        Panel(
          'Budget consommé',
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(percent(budgetRatio(summary))),
              LinearProgressIndicator(
                value: budgetRatio(summary).clamp(0, 1).toDouble(),
              ),
              const SizedBox(height: 8),
              Text(
                'Budget restant · ${mad(summary['assumptions']['budget_mad'] - summary['total_offer_cost_mad'])}',
              ),
            ],
          ),
        ),
        Panel(
          'Analyse de sensibilité',
          SignedBars({
            for (final (index, row) in sensitivity.indexed)
              '${index < scenarios.length ? scenarios[index] : 'Scénario ${index + 1}'} · ${percent(row['assumed_retention_effect'])}':
                  row['expected_net_gain_same_targets_mad'] as num,
          }, mad),
        ),
        const Text(
          'Les scénarios portent sur le même groupe de clients ciblés.',
        ),
        TextField(
          decoration: const InputDecoration(
            labelText: 'Rechercher dans le ciblage',
          ),
          onChanged: (text) => setState(() => campaignQuery = text),
        ),
        customerList(
          targets
              .where(
                (row) => row['customerID'].toString().toLowerCase().contains(
                  campaignQuery.toLowerCase(),
                ),
              )
              .toList(),
        ),
        action(
          'Télécharger le ciblage CSV',
          () async => saveFile(
            'ciblage_${result!['campaign_month']}.csv',
            await repo.spreadsheet([
              'customerID',
              'risk',
              'expected_net_gain_mad',
              'offer_cost_mad',
              'model_version',
            ], targets),
          ),
        ),
        action(
          'Télécharger le rapport JSON',
          () async => saveFile(
            'campagne_${result!['campaign_month']}.json',
            Uint8List.fromList(
              utf8.encode(
                const JsonEncoder.withIndent('  ').convert({
                  ...summary,
                  'campaign_month': result!['campaign_month'],
                  'demo': result!['source'] == 'Démonstration IBM',
                }),
              ),
            ),
          ),
        ),
      ],
    ];
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: workspace,
    builder: (context, _) => Pane([
      if (busy) const LinearProgressIndicator(),
      if (feedback != null)
        Text(feedback!, key: const Key('business-feedback')),
      ...switch (widget.page) {
        0 => overview(),
        1 => predict(),
        2 => analysis(),
        _ => campaigns(),
      },
    ]),
  );
}
