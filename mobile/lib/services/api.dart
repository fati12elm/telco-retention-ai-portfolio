import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import '../config/environment.dart';

typedef Record = Map<String, dynamic>;

class ApiFailure implements Exception {
  const ApiFailure(this.status, this.message);
  final int status;
  final String message;
  @override
  String toString() => message;
}

class Api {
  Api({
    http.Client? client,
    Uri? base,
    String? origin,
    FlutterSecureStorage? storage,
  }) : client = client ?? http.Client(),
       base = base ?? Environment.base,
       origin = origin ?? Environment.origin,
       storage = storage ?? const FlutterSecureStorage();

  final http.Client client;
  final Uri base;
  bool get isRender => base.host.endsWith('.onrender.com');
  final String origin;
  final FlutterSecureStorage storage;
  String? token;
  VoidCallback? expired;

  Future<void> restore() async {
    token = await storage.read(key: 'telco_session');
  }

  Future<void> clear() async {
    token = null;
    await storage.delete(key: 'telco_session');
  }

  Future<Record> json(
    String path, {
    String method = 'GET',
    Record? data,
    Uint8List? bytes,
    bool remember = false,
  }) async {
    final body = await send(
      path,
      method: method,
      data: data,
      bytes: bytes,
      remember: remember,
    );
    if (body.isEmpty) return {};
    try {
      final decoded = jsonDecode(utf8.decode(body));
      if (decoded is Record) return decoded;
    } on FormatException {
      // The gateway can return an HTML page while the service wakes.
    }
    throw ApiFailure(
      503,
      isRender
          ? 'Le serveur peut être en cours de démarrage. Réessayez dans quelques instants.'
          : 'La réponse du service est indisponible.',
    );
  }

  Future<Uint8List> send(
    String path, {
    String method = 'GET',
    Record? data,
    Uint8List? bytes,
    bool remember = false,
  }) async {
    final request = http.Request(method, base.resolve(path))
      ..followRedirects = false
      ..headers['X-Telco-Request'] = '1'
      ..headers['Origin'] = origin;
    final sentToken = token;
    if (sentToken != null) {
      request.headers['Cookie'] = 'telco_session=$sentToken';
    }
    if (data != null) {
      request.headers['Content-Type'] = 'application/json';
      request.bodyBytes = utf8.encode(jsonEncode(data));
    } else if (bytes != null) {
      request.headers['Content-Type'] = 'text/csv';
      request.bodyBytes = bytes;
    }
    late final http.Response response;
    try {
      response = await client
          .send(request)
          .then(http.Response.fromStream)
          .timeout(Duration(seconds: isRender ? 90 : 45));
    } on TimeoutException {
      throw ApiFailure(
        0,
        isRender
            ? 'Le serveur peut être en cours de démarrage. Réessayez dans quelques instants.'
            : 'Le serveur met trop de temps à répondre.',
      );
    } on http.ClientException {
      throw const ApiFailure(0, 'Service inaccessible. Vérifiez la connexion.');
    }
    final status = response.statusCode;
    if (status < 200 || status >= 300) {
      String? detail;
      try {
        final raw = jsonDecode(utf8.decode(response.bodyBytes));
        if (raw is Map && raw['detail'] is String) detail = raw['detail'];
      } on FormatException {
        // The interface never displays a raw gateway response.
      }
      if (status == 401 && sentToken != null && token == sentToken) {
        await clear();
        expired?.call();
      }
      throw ApiFailure(status, switch (status) {
        401 =>
          path == '/auth/login'
              ? 'Identifiants incorrects.'
              : 'Session expirée. Reconnectez-vous.',
        404 => detail ?? 'Cette ressource est indisponible.',
        413 => 'Fichier trop volumineux (8 Mio maximum).',
        422 =>
          detail ?? 'Vérifiez les champs indiqués et les valeurs du fichier.',
        429 => 'Trop de tentatives. Réessayez dans quelques instants.',
        >= 500 => 'Service momentanément indisponible.',
        _ => detail ?? 'La demande a été refusée.',
      });
    }
    final cookie = RegExp(r'(?:^|,\s*)telco_session=([^;,]*)')
        .firstMatch(response.headers['set-cookie'] ?? '');
    if (cookie != null) {
      final value = cookie.group(1)!;
      if (value.isEmpty) {
        await clear();
      } else {
        token = value;
        if (remember) {
          await storage.write(key: 'telco_session', value: value);
        } else {
          await storage.delete(key: 'telco_session');
        }
      }
    }
    return response.bodyBytes;
  }
}

typedef VoidCallback = void Function();
