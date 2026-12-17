import 'package:material_ui/material_ui.dart';

import '../models/customer.dart';
import '../repositories/telco.dart';
import '../services/api.dart';

class Workspace extends ChangeNotifier {
  Workspace(this.repository);
  final Telco repository;
  ScoredLot? lot;
  Record? catalog;
  Record? model;
  bool _closed = false;

  Future<Record> contract() async => catalog ??= await repository.catalog();

  Future<void> demo() async {
    final demo = await repository.demo();
    final next = await repository.score(
      demo['source'].toString(),
      records(demo['customers']),
    );
    final info = await repository.api.json('${Telco.root}/model-info');
    if (_closed) return;
    model = info;
    lot = next;
    notifyListeners();
  }

  Future<void> setLot(String source, List<Record> rows) async {
    final next = await repository.score(source, rows);
    if (_closed) return;
    lot = next;
    notifyListeners();
  }

  @override
  void dispose() {
    _closed = true;
    super.dispose();
  }
}
