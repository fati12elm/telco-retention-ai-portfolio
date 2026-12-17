import 'dart:convert';
import 'dart:typed_data';

import '../models/customer.dart';
import '../services/api.dart';

class Telco {
  Telco(this.api);
  final Api api;
  static const root = '/v1/mobile';
  static const data = '$root/data';

  Future<Record> catalog() => api.json('$data/catalog');
  Future<Record> demo() => api.json('$data/demo');

  Future<List<Record>> import(Uint8List content) async {
    if (content.length > 8 * 1024 * 1024) {
      throw const ApiFailure(413, 'Fichier trop volumineux (8 Mio maximum).');
    }
    return records(
      (await api.json(
        '$data/csv',
        method: 'POST',
        bytes: content,
      ))['customers'],
    );
  }

  Future<ScoredLot> score(String source, List<Record> customers) async =>
      ScoredLot(
        source,
        customers,
        await api.json(
          '$root/score-batch',
          method: 'POST',
          data: {'customers': customers},
        ),
      );

  Future<Record> predict(Record customer) =>
      api.json('$root/predict', method: 'POST', data: customer);

  Future<Record> campaign(List<Record> customers, Record settings) => api.json(
    '$root/campaigns',
    method: 'POST',
    data: {'customers': customers, 'settings': settings},
  );

  Future<Uint8List> spreadsheet(List<String> columns, List<Record> rows) {
    String cell(Object? value) =>
        '"${(value ?? '').toString().replaceAll('"', '""')}"';
    final csv = [
      columns.map(cell).join(','),
      ...rows.map(
        (row) => columns.map((column) => cell(row[column])).join(','),
      ),
    ].join('\r\n');
    return api.send(
      '$data/spreadsheet',
      method: 'POST',
      bytes: Uint8List.fromList(utf8.encode(csv)),
    );
  }
}
