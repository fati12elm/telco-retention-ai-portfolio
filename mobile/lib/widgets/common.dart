import 'package:material_ui/material_ui.dart';
import 'package:intl/intl.dart';
import 'package:file_picker/file_picker.dart';

import 'dart:typed_data';

import '../services/api.dart';
import '../theme/telco_theme.dart';

String percent(num value) => NumberFormat.decimalPercentPattern(
  locale: 'fr_FR',
  decimalDigits: 1,
).format(value);
String mad(num value) =>
    NumberFormat.currency(locale: 'fr_FR', symbol: 'MAD').format(value);
String readable(Object error) =>
    error is ApiFailure ? error.message : 'Action indisponible. Réessayez.';

Future<void> saveFile(String name, Uint8List content) async {
  await FilePicker.platform.saveFile(
    dialogTitle: 'Enregistrer le fichier',
    fileName: name,
    bytes: content,
  );
}

class Pane extends StatelessWidget {
  const Pane(this.children, {super.key});
  final List<Widget> children;
  @override
  Widget build(BuildContext context) => SafeArea(
    child: Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 940),
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: children
              .map(
                (child) => Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: child,
                ),
              )
              .toList(),
        ),
      ),
    ),
  );
}

class Panel extends StatelessWidget {
  const Panel(this.title, this.child, {super.key});
  final String title;
  final Widget child;
  @override
  Widget build(BuildContext context) => Card(
    elevation: 1,
    margin: EdgeInsets.zero,
    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
    child: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(title, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 10),
          child,
        ],
      ),
    ),
  );
}

class Bars extends StatelessWidget {
  const Bars(this.values, {super.key, this.scale, this.formatValue});
  final Map<String, num> values;
  final num? scale;
  final String Function(num)? formatValue;
  @override
  Widget build(BuildContext context) {
    final max =
        scale ??
        values.values.fold<num>(1, (a, b) => a > b.abs() ? a : b.abs());
    return Column(
      children: [
        for (final entry in values.entries)
          Tooltip(
            message:
                '${entry.key} · ${formatValue?.call(entry.value) ?? entry.value}',
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 5),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '${entry.key} · ${formatValue?.call(entry.value) ?? entry.value}',
                  ),
                  LinearProgressIndicator(
                    value: (entry.value.abs() / max).clamp(0, 1).toDouble(),
                    color: entry.value < 0 ? darkRed : blue,
                    backgroundColor: background,
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
