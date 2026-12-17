import 'package:flutter/foundation.dart';

import '../repositories/telco.dart';
import '../services/api.dart';

class Session extends ChangeNotifier {
  Session(this.repository) {
    api.expired = () {
      user = null;
      notifyListeners();
    };
  }

  final Telco repository;
  Api get api => repository.api;
  Record? user;
  bool ready = false;
  bool google = false;
  bool? healthAvailable;
  String? startupMessage;

  Future<void> initialize() async {
    try {
      await api.restore();
      if (api.token != null) await profile();
    } on ApiFailure catch (error) {
      if (error.status != 401) startupMessage = error.message;
    } catch (_) {
      startupMessage = 'Le stockage de session est indisponible.';
    }
    ready = true;
    notifyListeners();
    try {
      healthAvailable =
          (await api.json('${Telco.root}/health'))['status'] == 'ok';
    } catch (_) {
      healthAvailable = false;
    }
    notifyListeners();
    try {
      google = (await api.json('${Telco.data}/google'))['enabled'] == true;
      notifyListeners();
    } catch (_) {
      // The unconfigured provider remains hidden.
    }
  }

  Future<void> profile() async {
    user = await api.json('/auth/me');
    notifyListeners();
  }

  Future<void> login(String email, String password, bool remember) async {
    await api.json(
      '/auth/login',
      method: 'POST',
      data: {'email': email, 'password': password, 'remember': remember},
      remember: remember,
    );
    await profile();
  }

  Future<void> logout() async {
    try {
      await api.json('/auth/logout', method: 'POST');
    } finally {
      try {
        await api.clear();
      } finally {
        user = null;
        notifyListeners();
      }
    }
  }
}
