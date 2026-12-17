import 'package:flutter/foundation.dart';
import 'package:google_sign_in/google_sign_in.dart';

import '../config/environment.dart';
import 'api.dart';

Future<void>? _initialized;

Future<(String, String)> googleProof() async {
  final sdk = GoogleSignIn.instance;
  var stage = 'initialisation';

  try {
    await (_initialized ??= sdk.initialize(
      serverClientId: Environment.googleClient,
    ));

    stage = 'reinitialisation';
    await sdk.signOut();
    debugPrint('TELCO_GOOGLE: session reinitialisee');

    stage = 'authentification';
    final account = await sdk.authenticate();
    debugPrint('TELCO_GOOGLE: authentification OK');

    stage = 'autorisation serveur';
    final proof = await account.authorizationClient.authorizeServer([
      'openid',
      'email',
      'profile',
    ]);

    if (proof == null) {
      throw const ApiFailure(400, 'Google n’a pas délivré de code. Réessayez.');
    }

    debugPrint('TELCO_GOOGLE: autorisation serveur OK');

    return (account.email, proof.serverAuthCode);
  } on GoogleSignInException catch (error) {
    debugPrint('TELCO_GOOGLE: etape=$stage erreur=${error.code.name}');

    if (error.code == GoogleSignInExceptionCode.canceled) {
      throw const ApiFailure(400, 'Connexion Google interrompue. Réessayez.');
    }

    throw const ApiFailure(400, 'Connexion Google indisponible. Réessayez.');
  }
}
