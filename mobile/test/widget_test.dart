import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/widgets.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';
import 'package:http/http.dart' as http;
import 'package:mobile/main.dart';
import 'package:mobile/models/customer.dart';
import 'package:mobile/providers/session.dart';
import 'package:mobile/repositories/telco.dart';
import 'package:mobile/services/api.dart';

Api buildApi(http.Client client) => Api(
  client: client,
  base: Uri.parse('https://test.invalid'),
  origin: 'https://test.invalid',
);

void main() {
  test(
    'Le démarrage Render renvoie une erreur lisible pour une page HTML',
    () async {
      final api = Api(
        client: MockClient(
          (_) async => http.Response('<html>Démarrage</html>', 200),
        ),
        base: Uri.parse('https://recette.onrender.com'),
        origin: 'https://recette.onrender.com',
      );
      await expectLater(
        api.json('/v1/mobile/health'),
        throwsA(
          isA<ApiFailure>()
              .having((e) => e.status, 'statut', 503)
              .having((e) => e.message, 'message', contains('démarrage')),
        ),
      );
    },
  );

  test('Une réponse tardive ne ferme pas une nouvelle session', () async {
    final response = Completer<http.Response>();
    final requestStarted = Completer<void>();
    final api = buildApi(
      MockClient((_) {
        requestStarted.complete();
        return response.future;
      }),
    )..token = 'ancienne-session-fictive';
    final pending = api.json('/test');
    final checked = expectLater(
      pending,
      throwsA(isA<ApiFailure>().having((error) => error.status, 'status', 401)),
    );
    await requestStarted.future;
    api.token = 'nouvelle-session-fictive';
    response.complete(http.Response('{}', 401));
    await checked;
    expect(api.token, 'nouvelle-session-fictive');
  });

  testWidgets('Accueil et validation du formulaire en petit écran', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final api = buildApi(MockClient((_) async => http.Response('{}', 200)));
    final session = Session(Telco(api))..ready = true;
    await tester.pumpWidget(TelcoApp(session: session));
    await tester.pumpAndSettle();
    expect(find.text('TELCO RETENTION AI'), findsOneWidget);
    expect(find.text('Continuer avec Google'), findsNothing);
    await tester.tap(find.text('Se connecter'));
    await tester.pumpAndSettle();
    expect(find.text('Adresse e-mail'), findsOneWidget);
    final submit = find.text('Se connecter');
    await tester.ensureVisible(submit);
    await tester.tap(submit);
    await tester.pumpAndSettle();
    expect(find.text('Champ requis.'), findsNWidgets(2));
    expect(tester.takeException(), isNull);
  });

  test(
    'Le client utilise le cookie et les protections de la passerelle',
    () async {
      final api = buildApi(
        MockClient((request) async {
          expect(request.headers['cookie'], 'telco_session=fiction');
          expect(request.headers['x-telco-request'], '1');
          expect(request.headers['origin'], 'https://test.invalid');
          expect(request.headers.containsKey('x-api-key'), isFalse);
          return http.Response('{"status":"ok"}', 200);
        }),
      )..token = 'fiction';
      expect((await api.json('/v1/mobile/health'))['status'], 'ok');
    },
  );

  testWidgets('Vérification OTP avec validation locale et réponse serveur', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(430, 1200);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    var requests = 0;
    final api = buildApi(
      MockClient((request) async {
        expect(request.url.path, '/auth/verify-email');
        expect(request.method, 'POST');
        final payload = jsonDecode(request.body) as Map;
        expect(payload['email'], 'fixture@example.test');
        requests++;
        return payload['code'] == '123456'
            ? http.Response('{}', 200)
            : http.Response(
                '{"detail":"Code incorrect ou expiré."}',
                400,
                headers: {'content-type': 'application/json; charset=utf-8'},
              );
      }),
    );
    final session = Session(Telco(api))..ready = true;
    await tester.pumpWidget(TelcoApp(session: session));
    Future<void> tap(String label) async {
      final target = find.text(label);
      await tester.ensureVisible(target);
      await tester.tap(target);
      await tester.pumpAndSettle();
    }

    await tap('Se connecter');
    await tap('Vérifier mon adresse');
    await tester.enterText(
      find.byKey(const ValueKey('email')),
      'fixture@example.test',
    );
    final code = find.byKey(const ValueKey('otp'));
    await tester.enterText(code, '12345');
    await tap('Valider');
    expect(find.text('Six chiffres sont requis.'), findsOneWidget);
    expect(requests, 0);
    await tester.enterText(code, '123450');
    await tap('Valider');
    expect(find.text('Code incorrect ou expiré.'), findsOneWidget);
    await tester.enterText(code, '123456');
    await tap('Valider');
    expect(find.text('Se connecter'), findsOneWidget);
    expect(requests, 2);
  });

  test(
    'Les erreurs réseau et les quotas ont un message compréhensible',
    () async {
      final api = buildApi(
        MockClient((_) async => http.Response('Bad Gateway', 429)),
      );
      await expectLater(
        api.json('/test'),
        throwsA(isA<ApiFailure>().having((v) => v.status, 'status', 429)),
      );
      final offline = buildApi(
        MockClient((_) async => throw http.ClientException('offline')),
      );
      await expectLater(
        offline.json('/test'),
        throwsA(isA<ApiFailure>().having((v) => v.status, 'status', 0)),
      );
    },
  );

  test(
    'Les segments utilisent le seuil dynamique et conservent le lot source',
    () {
      final lot = ScoredLot(
        'mon-lot.csv',
        [
          {'customerID': '=1+1', 'Contract': 'Two year'},
        ],
        {
          'threshold': .37,
          'model_version': '2',
          'customers': [
            {'customerID': '=1+1', 'risk': .37},
          ],
        },
      );
      expect(lot.segment(.37), 'Élevé');
      expect(lot.segment(.185), 'Intermédiaire');
      expect(lot.segment(.184), 'Faible');
      expect(lot.rows.single['customerID'], '=1+1');
      expect(lot.rows.single['Contract'], 'Two year');
    },
  );

  test('Un CSV trop grand est refusé avant le réseau', () async {
    final repo = Telco(
      buildApi(MockClient((_) async => throw StateError('Réseau inattendu'))),
    );
    await expectLater(
      repo.import(Uint8List(8 * 1024 * 1024 + 1)),
      throwsA(isA<ApiFailure>().having((v) => v.status, 'status', 413)),
    );
  });

  testWidgets('Navigation de l’espace vérifié et profil sur tablette', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1024, 768);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final api = buildApi(
      MockClient((req) async {
        final data = switch (req.url.path) {
          '/v1/mobile/data/demo' => {
            'source': 'Lot test',
            'customers': [
              {'customerID': 'A'},
            ],
          },
          '/v1/mobile/score-batch' => {
            'model_version': '2',
            'threshold': .37,
            'customers': [
              {'customerID': 'A', 'risk': .5},
            ],
          },
          _ => {'model_version': '2'},
        };
        return http.Response(jsonEncode(data), 200);
      }),
    );
    final session = Session(Telco(api))
      ..ready = true
      ..user = {
        'id': 'fixture',
        'role': 'standard',
        'email': 'fixture@example.test',
        'has_password': true,
      };
    await tester.pumpWidget(TelcoApp(session: session));
    await tester.pumpAndSettle();
    expect(find.text('Tableau de bord'), findsOneWidget);
    await tester.tap(find.text('Plus'));
    await tester.pumpAndSettle();
    expect(find.text('Surveillance MLOps'), findsOneWidget);
    await tester.tap(find.text('Mon profil'));
    await tester.pumpAndSettle();
    expect(find.textContaining('fixture@example.test'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  test(
    'La session non persistée disparaît à la déconnexion même hors ligne',
    () async {
      FlutterSecureStorage.setMockInitialValues({});
      final api = buildApi(
        MockClient((req) async {
          if (req.url.path == '/auth/login') {
            return http.Response(
              '{}',
              200,
              headers: {'set-cookie': 'telco_session=fiction; HttpOnly'},
            );
          }
          if (req.url.path == '/auth/me') {
            expect(req.headers['cookie'], 'telco_session=fiction');
            return http.Response('{"role":"standard"}', 200);
          }
          throw http.ClientException('offline');
        }),
      );
      final session = Session(Telco(api));
      await session.login('fixture@example.test', 'fiction-sans-secret', false);
      expect(await api.storage.read(key: 'telco_session'), isNull);
      await expectLater(session.logout(), throwsA(isA<ApiFailure>()));
      expect(api.token, isNull);
      expect(session.user, isNull);
    },
  );
}
