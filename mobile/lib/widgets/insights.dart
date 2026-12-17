import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../theme/telco_theme.dart';
import 'common.dart';

const warning = Color(0xff994500);
const success = Color(0xff166534);

Color riskColor(String tier) => switch (tier) {
  'Élevé' => darkRed,
  'Intermédiaire' => warning,
  _ => blue,
};

class MetricCard extends StatelessWidget {
  const MetricCard(
    this.label,
    this.value,
    this.icon, {
    this.color = blue,
    super.key,
  });

  final String label, value;
  final IconData icon;
  final Color color;

  @override
  Widget build(BuildContext context) => Panel(
    label,
    Row(
      children: [
        Container(
          padding: const EdgeInsets.all(9),
          decoration: BoxDecoration(
            color: color.withAlpha(20),
            borderRadius: BorderRadius.circular(10),
          ),
          child: Icon(icon, color: color),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Text(
            value,
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.w700,
              color: color,
            ),
          ),
        ),
      ],
    ),
  );
}

class RiskDonut extends StatelessWidget {
  const RiskDonut(this.counts, {super.key});
  final Map<String, int> counts;

  @override
  Widget build(BuildContext context) {
    final total = counts.values.fold(0, (a, b) => a + b);
    if (total == 0) return const Text('Aucun client dans cette sélection.');
    return Column(
      children: [
        SizedBox.square(
          dimension: 152,
          child: CustomPaint(
            painter: _Donut(counts, total),
            child: Center(
              child: Text(
                '$total',
                style: Theme.of(context).textTheme.headlineSmall,
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Wrap(
          spacing: 14,
          runSpacing: 8,
          children: [
            for (final entry in counts.entries)
              Text(
                '${entry.key} · ${entry.value} · ${percent(entry.value / total)}',
                style: TextStyle(
                  color: riskColor(entry.key),
                  fontWeight: FontWeight.w600,
                ),
              ),
          ],
        ),
      ],
    );
  }
}

class _Donut extends CustomPainter {
  _Donut(this.counts, this.total);
  final Map<String, int> counts;
  final int total;

  @override
  void paint(Canvas canvas, Size size) {
    final area = (Offset.zero & size).deflate(12);
    var start = -math.pi / 2;
    for (final entry in counts.entries) {
      final sweep = 2 * math.pi * entry.value / total;
      canvas.drawArc(
        area,
        start,
        sweep,
        false,
        Paint()
          ..color = riskColor(entry.key)
          ..strokeWidth = 18
          ..style = PaintingStyle.stroke,
      );
      start += sweep;
    }
  }

  @override
  bool shouldRepaint(_Donut oldDelegate) => oldDelegate.counts != counts;
}

class Histogram extends StatelessWidget {
  const Histogram(this.bins, {super.key});
  final List<int> bins;

  @override
  Widget build(BuildContext context) {
    final maximum = bins.fold(1, math.max);
    return Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        for (final (index, count) in bins.indexed)
          Expanded(
            child: Semantics(
              label:
                  '${index * 20} à ${(index + 1) * 20} pour cent, $count clients',
              child: Column(
                children: [
                  Text('$count', style: Theme.of(context).textTheme.labelSmall),
                  const SizedBox(height: 4),
                  Container(
                    height: 6 + 85 * count / maximum,
                    margin: const EdgeInsets.symmetric(horizontal: 4),
                    decoration: BoxDecoration(
                      color: count == 0 ? silver : secondaryBlue,
                      borderRadius: const BorderRadius.vertical(
                        top: Radius.circular(6),
                      ),
                    ),
                  ),
                  Text(
                    '${index * 20}–${(index + 1) * 20}',
                    style: Theme.of(context).textTheme.labelSmall,
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}

class SignedBars extends StatelessWidget {
  const SignedBars(this.values, this.format, {super.key});
  final Map<String, num> values;
  final String Function(num) format;

  @override
  Widget build(BuildContext context) {
    final maximum = values.values.fold<num>(
      1e-9,
      (a, b) => math.max(a, b.abs()),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Center(child: Text('0')),
        for (final value in values.entries) ...[
          Text('${value.key} · ${format(value.value)}'),
          Row(
            children: [
              for (final negative in [true, false])
                Expanded(
                  child: Container(
                    alignment: negative
                        ? Alignment.centerRight
                        : Alignment.centerLeft,
                    decoration: BoxDecoration(
                      border: negative
                          ? const Border(right: BorderSide(color: silver))
                          : null,
                    ),
                    child: FractionallySizedBox(
                      widthFactor: (value.value < 0) == negative
                          ? value.value.abs() / maximum
                          : 0,
                      child: ColoredBox(
                        color: negative ? darkRed : blue,
                        child: const SizedBox(
                          height: 10,
                          width: double.infinity,
                        ),
                      ),
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 8),
        ],
      ],
    );
  }
}

class RiskGauge extends StatelessWidget {
  const RiskGauge(this.value, this.threshold, this.tier, {super.key});
  final num value, threshold;
  final String tier;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Text(
        percent(value),
        style: TextStyle(
          fontSize: 31,
          fontWeight: FontWeight.bold,
          color: riskColor(tier),
        ),
      ),
      LayoutBuilder(
        builder: (context, limits) => SizedBox(
          height: 20,
          child: Stack(
            alignment: Alignment.centerLeft,
            children: [
              LinearProgressIndicator(
                value: value.toDouble(),
                minHeight: 9,
                color: riskColor(tier),
              ),
              Positioned(
                left: (limits.maxWidth - 2) * threshold.toDouble(),
                child: const ColoredBox(
                  color: ink,
                  child: SizedBox(width: 2, height: 20),
                ),
              ),
            ],
          ),
        ),
      ),
      Text('$tier · Seuil ${percent(threshold)}'),
    ],
  );
}
