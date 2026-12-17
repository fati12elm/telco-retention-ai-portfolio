# Connexion facultative avec Google

Le parcours Google utilise Authorization Code avec PKCE S256, state et nonce. Les transactions sont valables dix minutes, liées à un cookie HttpOnly et consommées une fois. FastAPI vérifie la signature RS256, l’émetteur, l’audience, l’expiration et le nonce avant d’utiliser une identité externe. Aucun access token ni refresh token fournisseur n’est conservé. Les boutons restent masqués tant que les valeurs requises sont absentes.

## Google

1. Dans [Google Cloud Console](https://console.cloud.google.com/apis/credentials), sélectionnez un projet. Configurez Google Auth Platform, les coordonnées, l’audience et les utilisateurs de test si l’application est en mode test.
2. Dans « Clients », créez un client OAuth de type **Application Web**. Ajoutez `http://127.0.0.1:8501/auth/oidc/google/callback` comme URI de redirection autorisée. La chaîne doit correspondre exactement à l’origine utilisée côté application.
3. Renseignez `AUTH_OIDC_GOOGLE_CLIENT_ID` et `AUTH_OIDC_GOOGLE_CLIENT_SECRET` dans le `.env` privé. Le périmètre demandé est `openid email profile`. Pour une ouverture future, ajoutez une URI HTTPS exacte et vérifiez les exigences de consentement et de publication dans la console.
4. Pour une identité nouvelle, une adresse Gmail vérifiée ou une adresse Workspace vérifiée avec preuve de domaine permet l’ouverture du compte après acceptation des conditions. Une autre adresse est vérifiée par OTP.

[Documentation Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect) · [Propriété de l’adresse e-mail](https://developers.google.com/identity/sign-in/web/backend-auth)

## Comptes existants et mot de passe

Si l’adresse présentée par Google correspond à un compte existant, la page « Associer votre compte Google » affiche l’adresse et demande le mot de passe local. Au clic sur « Associer mon compte », le serveur vérifie ce mot de passe et consomme la transaction. Il conserve le compte et le profil. En cas d’oubli, réinitialisez le mot de passe par e-mail et relancez le parcours Google. Une adresse identique ne suffit jamais à associer un compte. Lors des connexions suivantes, Google redirige directement vers l’espace.

Les identités sont reconnues par émetteur et `sub`. Un compte nouvellement créé est Standard. Si une vérification OTP est nécessaire, la saisie du code dans le même navigateur finalise aussi la connexion Google tant que la transaction reste valide. Dans Mon profil, la dissociation exige un mot de passe local existant et sa confirmation. Un compte créé uniquement via Google peut définir ce mot de passe par récupération e-mail.

Pour l’environnement configuré, conservez le client Google actuel, le mode Test et l’URI `http://127.0.0.1:8501/auth/oidc/google/callback`. Les identifiants privés restent dans `.env`.

Redémarrage du profil Gmail, depuis la racine du projet :

```sh
dc=(docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.gmail.yaml)
"${dc[@]}" config --quiet
"${dc[@]}" up -d --build --no-deps --wait api
```
