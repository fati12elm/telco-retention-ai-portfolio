import 'package:flutter/foundation.dart';

class Environment {
  static const googleClient = String.fromEnvironment('GOOGLE_SERVER_CLIENT_ID');

  static Uri get base {
    const url = String.fromEnvironment('TELCO_URL');
    final value = Uri.parse(
      url.isEmpty && kDebugMode ? 'http://10.0.2.2:8501' : url,
    );
    final local =
        kDebugMode &&
        value.scheme == 'http' &&
        ['10.0.2.2', '127.0.0.1'].contains(value.host);
    if ((!local && value.scheme != 'https') ||
        value.host.isEmpty ||
        value.userInfo.isNotEmpty ||
        (value.path.isNotEmpty && value.path != '/') ||
        value.hasQuery ||
        value.hasFragment) {
      throw const FormatException(
        'Configurez une URL de service HTTPS valide.',
      );
    }
    return value;
  }

  static String get origin =>
      const String.fromEnvironment('TELCO_ORIGIN').isEmpty
      ? (base.scheme == 'http' ? 'http://127.0.0.1:8501' : base.origin)
      : const String.fromEnvironment('TELCO_ORIGIN');
}
