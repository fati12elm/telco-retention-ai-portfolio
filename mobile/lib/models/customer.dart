import '../services/api.dart';

List<Record> records(Object? value) => (value as List? ?? [])
    .whereType<Map>()
    .map((row) => row.cast<String, dynamic>())
    .toList();

class ScoredLot {
  ScoredLot(this.source, this.customers, Record response)
    : threshold = (response['threshold'] as num).toDouble(),
      version = response['model_version'].toString(),
      scores = records(response['customers']);

  final String source;
  final List<Record> customers;
  final double threshold;
  final String version;
  final List<Record> scores;

  List<Record> get rows {
    final inputs = {for (final row in customers) row['customerID']: row};
    return [
      for (final score in scores) {...?inputs[score['customerID']], ...score},
    ];
  }

  String segment(num risk) => risk >= threshold
      ? 'Élevé'
      : risk >= threshold / 2
      ? 'Intermédiaire'
      : 'Faible';
}
