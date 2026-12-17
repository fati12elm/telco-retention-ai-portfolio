import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mobile/main.dart';
import 'package:mobile/models/customer.dart';
import 'package:mobile/providers/session.dart';
import 'package:mobile/repositories/telco.dart';
import 'package:mobile/services/api.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets(
    'Portail local, authentification isolée et données de référence',
    (tester) async {
      final api = Api();
      final repo = Telco(api);
      final health = await api.json('${Telco.root}/health');
      expect(health['model_version'], '2');
      await expectLater(
        repo.catalog(),
        throwsA(isA<ApiFailure>().having((e) => e.status, 'statut', 401)),
      );
      const credentials = String.fromEnvironment('RECETTE_PASSWORD');
      if (credentials.isEmpty) return;
      final session = Session(repo)..ready = true;
      await session.login('recette@example.test', credentials, false);
      expect(session.user?['role'], 'standard');

      final demo = await repo.demo();
      final ibm = await repo.score('IBM', records(demo['customers']));
      expect(ibm.rows.length, 1409);
      expect(
        ibm.rows.where((r) => (r['risk'] as num) >= ibm.threshold).length,
        470,
      );
      expect(ibm.threshold, closeTo(.37, 1e-9));

      Future<List<Record>> file(String name) async =>
          repo.import(await api.send('/__fixture/$name'));
      await expectLater(
        file('clients_test_invalide.csv'),
        throwsA(isA<ApiFailure>().having((e) => e.status, 'statut', 422)),
      );
      final valid = await file('clients_test_valides.csv');
      expect((await repo.score('CSV', valid)).scores.length, 20);
      final secure = await file('clients_test_securite.csv');
      final scored = await repo.score('Sécurité', secure);
      expect(scored.scores.length, 2);
      final csv = await repo.spreadsheet(['customerID', 'risk'], scored.scores);
      expect(utf8.decode(csv), contains("'=1+1"));

      final catalog = await repo.catalog();
      final customer = Map<String, dynamic>.from(valid.first)
        ..remove('customerID');
      final prediction = await repo.predict(customer);
      expect(prediction['risk'], inInclusiveRange(0, 1));
      expect(prediction['model_version'], '2');
      final campaign = await repo.campaign(
        valid,
        catalog['campaign_defaults'] as Record,
      );
      final summary = campaign['summary'] as Record;
      expect(summary['targeted'], 10);
      expect(summary['total_offer_cost_mad'], 500);
      expect(summary['expected_net_gain_mad'], closeTo(430.15, .01));

      await tester.pumpWidget(TelcoApp(session: session));
      await tester.pumpAndSettle();
      Finder title(String text) =>
          find.descendant(of: find.byType(AppBar), matching: find.text(text));
      expect(title('Tableau de bord'), findsOneWidget);
      await tester.tap(find.text('Prédiction'));
      await tester.pumpAndSettle();
      expect(title('Prédiction individuelle'), findsOneWidget);
      await tester.tap(find.text('Clients'));
      await tester.pumpAndSettle();
      expect(title('Analyse des clients'), findsOneWidget);
      await tester.tap(find.text('Plus'));
      await tester.pumpAndSettle();
      for (final page in [
        'Surveillance MLOps',
        'Performance et explicabilité',
        'À propos',
        'Mon profil',
      ]) {
        await tester.tap(find.text(page));
        await tester.pumpAndSettle();
        expect(title(page), findsOneWidget);
        await tester.tap(find.byTooltip('Retour'));
        await tester.pumpAndSettle();
      }
      await tester.tap(find.text('Campagnes'));
      await tester.pumpAndSettle();
      expect(title('Campagnes'), findsOneWidget);
      await session.logout();
      await tester.pumpAndSettle();
      expect(find.text('Se connecter'), findsOneWidget);
    },
  );
}
