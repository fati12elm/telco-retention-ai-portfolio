import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';

import '../config/environment.dart';
import '../providers/session.dart';
import '../repositories/telco.dart';
import '../services/api.dart';
import '../services/google.dart';
import '../theme/telco_theme.dart';
import '../widgets/common.dart';
import '../widgets/insights.dart';

class Brand extends StatelessWidget {
  const Brand({super.key});
  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(16),
    decoration: BoxDecoration(
      gradient: const LinearGradient(colors: [navy, blue]),
      borderRadius: BorderRadius.circular(20),
    ),
    child: const Column(
      children: [
        Image(
          image: AssetImage('assets/logo-transparent.png'),
          width: 130,
          height: 48,
          semanticLabel: 'Logo TELCO RETENTION AI',
        ),
        SizedBox(height: 8),
        Text(
          'TELCO RETENTION AI',
          textAlign: TextAlign.center,
          style: TextStyle(
            color: Colors.white,
            fontSize: 24,
            fontWeight: FontWeight.w800,
          ),
        ),
        Text(
          'Anticiper. Comprendre. Fidéliser.',
          style: TextStyle(color: Colors.white),
        ),
      ],
    ),
  );
}

class AccessScreen extends StatefulWidget {
  const AccessScreen(this.session, {super.key});
  final Session session;
  @override
  State<AccessScreen> createState() => _AccessState();
}

class _AccessState extends State<AccessScreen> {
  final fields = <String, TextEditingController>{};
  final form = GlobalKey<FormState>();
  String page = 'Bienvenue';
  String? feedback;
  bool busy = false,
      reveal = false,
      remember = false,
      terms = false,
      googleOtp = false;
  int cooldown = 0;
  Timer? timer;
  Api get api => widget.session.api;
  TextEditingController controller(String key) =>
      fields.putIfAbsent(key, TextEditingController.new);
  String value(String key) => controller(key).text;
  @override
  void dispose() {
    timer?.cancel();
    for (final field in fields.values) {
      field.dispose();
    }
    super.dispose();
  }

  void switchTo(String next, {String? notice}) => setState(() {
    page = next;
    feedback = notice;
    reveal = false;
  });

  void waitForResend() {
    timer?.cancel();
    setState(() => cooldown = 60);
    timer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted || cooldown <= 1) t.cancel();
      if (mounted) setState(() => cooldown = (cooldown - 1).clamp(0, 60));
    });
  }

  Future<void> action(Future<void> Function() run) async {
    if (busy) return;
    setState(() {
      busy = true;
      feedback = null;
    });
    try {
      await run();
    } catch (error) {
      if (mounted) setState(() => feedback = readable(error));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> google({String password = '', bool accepted = false}) async {
    final (_, code) = await googleProof();
    final result = await api.json(
      '${Telco.data}/google',
      method: 'POST',
      data: {'code': code, 'password': password, 'accepted_terms': accepted},
    );
    if (result['verification_required'] == true) {
      controller('email').text = result['email'].toString();
      googleOtp = true;
      if (mounted) {
        switchTo('Vérifier votre adresse');
        waitForResend();
      }
    } else {
      await widget.session.profile();
    }
  }

  Future<void> submit() async {
    if (form.currentState?.validate() != true) return;
    final email = value('email').trim();
    final password = value('password');
    final base = {'email': email};
    switch (page) {
      case 'Connexion':
        try {
          await widget.session.login(email, password, remember);
        } on ApiFailure catch (err) {
          if (err.status == 403 &&
              err.message.toLowerCase().contains('vérif')) {
            switchTo('Vérifier votre adresse', notice: err.message);
          } else {
            rethrow;
          }
        }
      case 'Inscription':
        if (!terms) {
          throw const ApiFailure(
            422,
            'Acceptez les conditions et la politique de confidentialité.',
          );
        }
        final result = await api.json(
          '/auth/register',
          method: 'POST',
          data: {
            ...base,
            'first_name': value('first'),
            'last_name': value('last'),
            'company': value('company'),
            'password': password,
            'confirmation': value('confirmation'),
            'accepted_terms': terms,
          },
        );
        if (mounted) {
          switchTo('Vérifier votre adresse', notice: result['message']);
          waitForResend();
        }
      case 'Vérifier votre adresse':
        await api.json(
          '/auth/verify-email',
          method: 'POST',
          data: {...base, 'code': value('otp')},
        );
        if (!mounted) return;
        controller('otp').clear();
        if (googleOtp) {
          googleOtp = false;
          await google();
        } else {
          switchTo(
            'Connexion',
            notice: 'Votre adresse est vérifiée. Vous pouvez vous connecter.',
          );
        }
      case 'Mot de passe oublié':
        final result = await api.json(
          '/auth/forgot-password',
          method: 'POST',
          data: base,
        );
        if (mounted) {
          switchTo('Réinitialiser le mot de passe', notice: result['message']);
          waitForResend();
        }
      case 'Réinitialiser le mot de passe':
        await api.json(
          '/auth/reset-password',
          method: 'POST',
          data: {
            ...base,
            'code': value('otp'),
            'password': password,
            'confirmation': value('confirmation'),
          },
        );
        if (!mounted) return;
        controller('otp').clear();
        controller('password').clear();
        controller('confirmation').clear();
        switchTo('Connexion', notice: 'Mot de passe réinitialisé.');
    }
  }

  void legal(bool privacy) => showDialog<void>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(privacy ? 'Confidentialité' : 'Conditions d’utilisation'),
      content: Text(
        privacy
            ? 'Votre profil et les événements de sécurité sont enregistrés. Les lots importés restent dans votre session mobile. Les fichiers que vous enregistrez se trouvent dans la destination que vous choisissez.'
            : 'Utilisez uniquement des données que vous êtes autorisé à traiter. Les résultats nécessitent une revue humaine. Les gains affichés sont des estimations.',
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Fermer'),
        ),
      ],
    ),
  );

  Widget input(
    String key,
    String label, {
    bool secret = false,
    bool required = true,
  }) => Padding(
    padding: const EdgeInsets.only(bottom: 10),
    child: TextFormField(
      key: ValueKey(key),
      controller: controller(key),
      obscureText: secret && !reveal,
      keyboardType: key == 'email'
          ? TextInputType.emailAddress
          : key == 'otp'
          ? TextInputType.number
          : TextInputType.text,
      autocorrect: !secret,
      enableSuggestions: !secret,
      inputFormatters: key == 'otp'
          ? [
              FilteringTextInputFormatter.digitsOnly,
              LengthLimitingTextInputFormatter(6),
            ]
          : null,
      decoration: InputDecoration(
        labelText: label,
        prefixIcon: Icon(
          key == 'email'
              ? Icons.mail_outline
              : key == 'otp'
              ? Icons.pin_outlined
              : secret
              ? Icons.lock_outline
              : Icons.badge_outlined,
        ),
      ),
      validator: (text) {
        final value = text ?? '';
        if (required && value.trim().isEmpty) return 'Champ requis.';
        if (key == 'email' &&
            !RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(value.trim())) {
          return 'Adresse invalide.';
        }
        if (key == 'otp' && value.length != 6) {
          return 'Six chiffres sont requis.';
        }
        if (key == 'password' && page != 'Connexion' && value.length < 12) {
          return '12 caractères minimum.';
        }
        if (key == 'confirmation' && value != this.value('password')) {
          return 'Les mots de passe diffèrent.';
        }
        return null;
      },
    ),
  );

  Future<void> googleFlow() async {
    try {
      await google(accepted: terms);
    } on ApiFailure catch (error) {
      if (error.status != 409 && error.status != 422) rethrow;
      if (!mounted) return;
      final password = TextEditingController();
      final confirmed = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text(
            error.status == 409
                ? 'Associer votre compte Google'
                : 'Créer un compte Google',
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                error.status == 409
                    ? 'Confirmez votre mot de passe TELCO pour autoriser la liaison.'
                    : 'En continuant, vous acceptez les conditions et la politique de confidentialité.',
              ),
              if (error.status == 409)
                TextField(
                  controller: password,
                  obscureText: true,
                  decoration: const InputDecoration(
                    labelText: 'Mot de passe TELCO',
                  ),
                ),
            ],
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
      final supplied = password.text;
      password.dispose();
      if (confirmed == true) {
        await google(password: supplied, accepted: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final landing = page == 'Bienvenue';
    final login = page == 'Connexion';
    final register = page == 'Inscription';
    final otp = page == 'Vérifier votre adresse';
    final reset = page == 'Réinitialiser le mot de passe';
    return Scaffold(
      appBar: AppBar(title: Text(page)),
      body: Pane([
        const Brand(),
        if (api.isRender && widget.session.healthAvailable == null)
          const Text(
            'Connexion au serveur. Le premier démarrage peut prendre un moment.',
          ),
        if (widget.session.healthAvailable case final available?)
          Row(
            children: [
              Icon(
                available ? Icons.check_circle_outline : Icons.warning_amber,
                color: available ? success : warning,
                size: 18,
              ),
              const SizedBox(width: 8),
              Flexible(
                child: Text(
                  available ? 'Service joignable' : 'Service actuellement indisponible. Vérifiez la connexion.',
                ),
              ),
            ],
          ),

        if (feedback != null)
          Text(feedback!, key: const Key('access-feedback')),
        if (widget.session.startupMessage != null && feedback == null)
          Text(widget.session.startupMessage!),
        if (landing) ...[
          const Panel(
            'Pilotage de la fidélisation',
            Text(
              'Analysez le risque de résiliation, simulez un ciblage budgété et suivez le modèle actif.',
            ),
          ),
          FilledButton(
            onPressed: () => switchTo('Connexion'),
            child: const Text('Se connecter'),
          ),
          OutlinedButton(
            onPressed: () => switchTo('Inscription'),
            child: const Text('Créer un compte'),
          ),
        ] else ...[
          if ((login || register) &&
              widget.session.google &&
              Environment.googleClient.isNotEmpty)
            OutlinedButton.icon(
              onPressed: busy ? null : () => action(googleFlow),
              style: OutlinedButton.styleFrom(
                backgroundColor: Colors.white,
                foregroundColor: const Color(0xff1f1f1f),
                minimumSize: const Size(0, 44),
              ),
              icon: const Image(
                image: AssetImage('assets/google-logo.png'),
                width: 18,
                height: 18,
                excludeFromSemantics: true,
              ),
              label: const Text('Continuer avec Google'),
            ),
          Form(
            key: form,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (register) ...[
                  input('first', 'Prénom'),
                  input('last', 'Nom'),
                  input('company', 'Entreprise (facultatif)', required: false),
                ],
                input('email', 'Adresse e-mail'),
                if (otp || reset) ...[
                  const Text('Code à six chiffres, valable dix minutes.'),
                  input('otp', 'Code de vérification'),
                ],
                if (login || register || reset) ...[
                  input(
                    'password',
                    login ? 'Mot de passe' : 'Nouveau mot de passe',
                    secret: true,
                  ),
                  if (!login)
                    input(
                      'confirmation',
                      'Confirmation du mot de passe',
                      secret: true,
                    ),
                  CheckboxListTile(
                    value: reveal,
                    title: const Text('Afficher le mot de passe'),
                    onChanged: (v) => setState(() => reveal = v!),
                  ),
                ],
                if (login)
                  CheckboxListTile(
                    value: remember,
                    title: const Text('Se souvenir de moi pendant 7 jours'),
                    onChanged: (v) => setState(() => remember = v!),
                  ),
                if (register)
                  CheckboxListTile(
                    value: terms,
                    title: const Text(
                      'J’accepte les conditions et la politique de confidentialité.',
                    ),
                    onChanged: (v) => setState(() => terms = v!),
                  ),
                if (busy) const LinearProgressIndicator(),
                FilledButton(
                  onPressed: busy ? null : () => action(submit),
                  child: Text(switch (page) {
                    'Connexion' => 'Se connecter',
                    'Inscription' => 'Créer mon compte',
                    'Mot de passe oublié' => 'Demander un code',
                    _ => 'Valider',
                  }),
                ),
              ],
            ),
          ),
          if (otp || reset)
            TextButton(
              onPressed: busy || cooldown > 0
                  ? null
                  : () => action(() async {
                      final result = await api.json(
                        otp ? '/auth/resend-code' : '/auth/forgot-password',
                        method: 'POST',
                        data: {'email': value('email').trim()},
                      );
                      if (mounted) {
                        setState(() => feedback = result['message']);
                        waitForResend();
                      }
                    }),
              child: Text(
                cooldown > 0 ? 'Renvoyer dans $cooldown s' : 'Renvoyer le code',
              ),
            ),
          if (login) ...[
            TextButton(
              onPressed: () => switchTo('Mot de passe oublié'),
              child: const Text('Mot de passe oublié'),
            ),
            TextButton(
              onPressed: () => switchTo('Vérifier votre adresse'),
              child: const Text('Vérifier mon adresse'),
            ),
            TextButton(
              onPressed: () => switchTo('Inscription'),
              child: const Text('Créer un compte'),
            ),
          ] else
            TextButton(
              onPressed: () => switchTo('Connexion'),
              child: const Text('Retour à la connexion'),
            ),
        ],
        Wrap(
          alignment: WrapAlignment.center,
          children: [
            TextButton(
              onPressed: () => legal(false),
              child: const Text('Conditions d’utilisation'),
            ),
            TextButton(
              onPressed: () => legal(true),
              child: const Text('Confidentialité'),
            ),
          ],
        ),
      ]),
    );
  }
}
