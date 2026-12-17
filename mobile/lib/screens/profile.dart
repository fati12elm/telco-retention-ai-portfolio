import 'package:material_ui/material_ui.dart';

import '../config/environment.dart';
import '../providers/session.dart';
import '../repositories/telco.dart';
import '../services/api.dart';
import '../services/google.dart';
import '../widgets/common.dart';

class ProfileScreen extends StatefulWidget {
  const ProfileScreen(this.session, {super.key});
  final Session session;
  @override
  State<ProfileScreen> createState() => _ProfileState();
}

class _ProfileState extends State<ProfileScreen> {
  final fields = <String, TextEditingController>{};
  String? message;
  bool busy = false;
  Session get session => widget.session;
  TextEditingController field(String key) => fields.putIfAbsent(
    key,
    () => TextEditingController(text: session.user?[key]?.toString() ?? ''),
  );
  @override
  void dispose() {
    for (final controller in fields.values) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> perform(Future<void> Function() operation) async {
    setState(() => busy = true);
    try {
      await operation();
      if (mounted) message = 'Modification enregistrée.';
    } catch (error) {
      if (mounted) message = readable(error);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> google(bool linked, String password) async {
    if (linked) {
      await session.api.json(
        '/auth/oidc/google/unlink',
        method: 'POST',
        data: {'current': password},
      );
    } else {
      final (email, code) = await googleProof();
      if (email.toLowerCase() != session.user?['email']) {
        throw const ApiFailure(
          403,
          'Sélectionnez le compte Google qui correspond à votre profil TELCO.',
        );
      }
      await session.api.json(
        '${Telco.data}/google',
        method: 'POST',
        data: {'code': code, 'password': password},
      );
    }
    await session.profile();
  }

  @override
  Widget build(BuildContext context) {
    final user = session.user!;
    final linked = (user['identity_providers'] as List? ?? []).contains(
      'google',
    );
    final localPassword = user['has_password'] == true;
    final canGoogle =
        localPassword &&
        (linked || (session.google && Environment.googleClient.isNotEmpty));
    return Pane([
      Panel(
        'Compte',
        Text(
          '${user['email']} · ${user['role'] == 'standard' ? 'Standard' : user['role']}\n'
          '${linked ? 'Compte Google associé' : 'Compte Google non associé'}',
        ),
      ),
      for (final entry in const {
        'first_name': 'Prénom',
        'last_name': 'Nom',
        'company': 'Entreprise (facultatif)',
      }.entries)
        TextField(
          controller: field(entry.key),
          decoration: InputDecoration(labelText: entry.value),
        ),
      FilledButton(
        onPressed: busy
            ? null
            : () => perform(() async {
                await session.api.json(
                  '/auth/profile',
                  method: 'PATCH',
                  data: {
                    for (final key in ['first_name', 'last_name', 'company'])
                      key: field(key).text,
                  },
                );
                await session.profile();
              }),
        child: const Text('Enregistrer mon profil'),
      ),
      if (localPassword) ...[
        TextField(
          controller: field('current'),
          obscureText: true,
          decoration: const InputDecoration(labelText: 'Mot de passe actuel'),
        ),
        if (canGoogle)
          OutlinedButton(
            onPressed: busy
                ? null
                : () => perform(() async {
                    if (field('current').text.isEmpty) {
                      throw const ApiFailure(
                        422,
                        'Renseignez le mot de passe actuel.',
                      );
                    }
                    final confirmed = await showDialog<bool>(
                      context: context,
                      builder: (context) => AlertDialog(
                        title: Text(
                          linked
                              ? 'Dissocier Google ?'
                              : 'Associer votre compte Google ?',
                        ),
                        actions: [
                          TextButton(
                            onPressed: () => Navigator.pop(context, false),
                            child: const Text('Annuler'),
                          ),
                          FilledButton(
                            onPressed: () => Navigator.pop(context, true),
                            child: const Text('Confirmer'),
                          ),
                        ],
                      ),
                    );
                    if (confirmed == true) {
                      await google(linked, field('current').text);
                    }
                  }),
            child: Text(linked ? 'Dissocier Google' : 'Associer Google'),
          ),
        TextField(
          controller: field('new'),
          obscureText: true,
          decoration: const InputDecoration(labelText: 'Nouveau mot de passe'),
        ),
        TextField(
          controller: field('confirm'),
          obscureText: true,
          decoration: const InputDecoration(
            labelText: 'Confirmer le mot de passe',
          ),
        ),
        OutlinedButton(
          onPressed: busy
              ? null
              : () => perform(() async {
                  if (field('new').text.length < 12 ||
                      field('new').text != field('confirm').text) {
                    throw const ApiFailure(
                      422,
                      'Saisissez deux mots de passe identiques de 12 caractères minimum.',
                    );
                  }
                  await session.api.json(
                    '/auth/change-password',
                    method: 'POST',
                    data: {
                      'current': field('current').text,
                      'password': field('new').text,
                      'confirmation': field('confirm').text,
                    },
                  );
                  await session.logout();
                }),
          child: const Text('Changer le mot de passe'),
        ),
      ] else
        const Text(
          'Pour définir un mot de passe local, utilisez la récupération par e-mail depuis l’écran de connexion.',
        ),
      if (busy) const LinearProgressIndicator(),
      if (message != null) Text(message!),
    ]);
  }
}
