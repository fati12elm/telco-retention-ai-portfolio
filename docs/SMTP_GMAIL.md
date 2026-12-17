# SMTP Gmail pour la recette locale

Choisissez explicitement un compte Gmail expéditeur que vous êtes autorisé à utiliser. Son adresse apparaît aux destinataires avec le nom TELCO RETENTION AI. Chaque utilisateur reçoit son code à l’adresse renseignée à l’inscription. L’adresse du premier destinataire de test reste hors configuration. Gmail peut appliquer ses propres quotas et restrictions, y compris sur un compte gratuit. L’application limite en plus ses tentatives de soumission Gmail à 120 par période de 24 heures, et applique les limites existantes par adresse, IP et demande de code.

1. Dans la [sécurité du compte Google](https://myaccount.google.com/security), ouvrez « Validation en deux étapes », puis activez-la et terminez la vérification.
2. Ouvrez [Mots de passe d’application](https://myaccount.google.com/apppasswords). Créez un mot de passe dédié à TELCO RETENTION AI. Renseignez-le uniquement dans le fichier `.env` privé du projet, à côté de l’adresse expéditrice. Le mot de passe principal Google ne sert jamais à cette configuration.
3. Si Google n’affiche pas l’option, consultez les restrictions du compte, par exemple l’administration de l’organisation, la Protection Avancée ou une configuration limitée aux clés de sécurité. Une intégration SMTP OAuth 2.0 via XOAUTH2 est possible, mais distincte de la connexion des utilisateurs avec Google et non activée par ce profil. Conservez les protections du compte.

```dotenv
AUTH_SMTP_USER=
AUTH_SMTP_PASSWORD=
```

Conservez `.env` ignoré par Git et en mode 0600. Évitez d’afficher `docker compose config` sans `--quiet`, car la configuration interpolée contient les secrets. Avec Docker Desktop démarré, exécutez depuis la racine du projet :

```sh
dc=(docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.gmail.yaml)
"${dc[@]}" config --quiet
"${dc[@]}" up -d --build --no-deps --wait api
```

Ce profil exige `smtp.gmail.com:587`, STARTTLS avec validation TLS et l’authentification Gmail. Le profil de développement Mailpit et les deux profils Postfix restent sélectionnables en utilisant un seul overlay SMTP par lancement.

Ouvrez [l’inscription locale](http://127.0.0.1:8501/compte/inscription) et utilisez uniquement le destinataire autorisé. Les réponses d’inscription et de renvoi restent neutres pour empêcher l’énumération des comptes. Si aucun code n’arrive, vérifiez les indésirables puis utilisez « Renvoyer le code » après le délai. Les causes de refus SMTP sont réservées aux journaux techniques internes. Une acceptation SMTP ne confirme pas la réception. Confirmez-la dans la boîte, puis saisissez vous-même le code avant son expiration à dix minutes. Si le compte existe déjà et attend sa vérification, utilisez la page de vérification et son bouton de renvoi.

[Règles Google sur les mots de passe d’application](https://support.google.com/mail/answer/185833) · [SMTP avec XOAUTH2](https://developers.google.com/workspace/gmail/imap/xoauth2-protocol)
