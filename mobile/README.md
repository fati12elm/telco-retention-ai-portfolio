# TELCO RETENTION AI · Android

## État final de la recette Android

La recette finale a validé Flutter, 10 tests widgets, un test
d'intégration Android et la compilation d'un APK Release ARM64 signé.

Les instructions ci-dessous conservent les différentes étapes
historiques de préparation.

Google Sign-In natif reste non validé et ne fait pas partie
de la démonstration finale.

Voir [le guide final](../docs/INSTALLATION_FINALE.md).


Application Flutter native pour le scoring, la fidélisation et la lecture des résultats MLOps. Le portail web et le client Android partagent FastAPI, les comptes PostgreSQL et les modèles existants.

## Architecture et configuration

- `lib/routes`, `lib/screens`, `lib/widgets` et `lib/theme` regroupent la navigation et le design Material.
- `lib/providers` possède la session et les données de l’espace de travail. Les lots et résultats restent en mémoire et sont libérés à la déconnexion.
- `lib/services` gère HTTP, le sélecteur de documents Android et Google. `lib/repositories` appelle l’API et `lib/models` convertit les réponses.
- Le portail Nginx conserve le contrôle des sessions et route une liste limitée sous `/v1/mobile`. Les routes métier existantes appliquent leurs permissions et quotas. Les rapports passent par des routes authentifiées et des noms autorisés. L’application utilise une session révocable. L’option « Se souvenir de moi » conserve le cookie dans Android Keystore via Flutter Secure Storage. Une déconnexion hors ligne efface la session locale. La révocation serveur exige que le portail soit joignable.
- Les dépendances directes sont Material UI, HTTP, Flutter Secure Storage, File Picker, Google Sign-In et Intl. `path_provider_android` reste sur sa version Java pour éviter une compilation CMake supplémentaire. Les versions sont verrouillées dans `pubspec.lock`.

Depuis la racine, démarrer ou mettre à jour la pile locale en conservant les volumes et le profil Gmail.

```sh
dc=(docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.gmail.yaml -f compose.accounts.mobile.yaml)
"${dc[@]}" config --quiet
"${dc[@]}" build api web
"${dc[@]}" up -d --wait
"${dc[@]}" exec -T portal nginx -t
"${dc[@]}" exec -T portal nginx -s reload
```

Sur Apple Silicon, depuis `mobile/` :

```sh
export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
flutter pub get
flutter devices
flutter run -d emulator-5554 --dart-define=TELCO_URL=http://10.0.2.2:8501
```

L’origine du portail est `http://127.0.0.1:8501` sur le Mac. L’émulateur utilise `10.0.2.2` pour joindre l’hôte. Si nécessaire, exécuter `adb -s emulator-5554 reverse tcp:8501 tcp:8501` et fournir `TELCO_URL=http://127.0.0.1:8501`. Si `AUTH_ORIGIN` diffère, fournir `TELCO_ORIGIN` avec la même valeur. Le HTTP de boucle locale est limité au build debug. En release, fournir une URL HTTPS et régler l’origine du serveur. Cette version compile avec le SDK Android 36 et est prévue pour Android API 24 ou supérieure. Le SDK 36 doit apparaître dans Android Studio, sous **SDK Manager → SDK Platforms**, y compris sur un émulateur API 37. Flutter 3.50.1 demande aussi le **NDK (Side by side) 28.2.13676358** sous **SDK Tools**.

## Recette

```sh
dart format lib test integration_test
flutter analyze
flutter test
flutter test integration_test/portal_test.dart -d emulator-5554
```

La dernière commande vérifie la santé et le refus sans session sur le vrai portail. Pour un parcours complet sans e-mails ni modification des comptes PostgreSQL, lancer depuis la racine `PYTHONPATH=. .venv/bin/python mobile/tool/isolated_backend.py` avec la variable locale `RECETTE_PASSWORD` positionnée sur une valeur de test de douze caractères ou plus. Dans un autre terminal, passer cette même valeur de recette au test sur appareil :

```sh
cd mobile
flutter test integration_test/portal_test.dart -d emulator-5554 \
  --dart-define=TELCO_URL=http://10.0.2.2:18501 \
  --dart-define=RECETTE_PASSWORD="$RECETTE_PASSWORD"
```

Parcours manuel après connexion :

1. Accueil · vérifier la source, le modèle et les segments.
2. Prédiction · renseigner les dix variables, calculer le score et lire les facteurs de référence.
3. Clients · importer les lots depuis `examples/csv/`, appliquer un filtre, ouvrir une fiche et exporter. L’export CSV est sérialisé par le backend. Les JSON conservent leurs valeurs natives.
4. Campagnes · sélectionner le lot et le mois, lancer le ciblage, comparer les scénarios et exporter CSV et JSON dans le sélecteur de documents Android.
5. Surveillance · contrôler la disponibilité, les mesures archivées, les PSI/TVD et les incidents.
6. Performance · comparer les modèles et ouvrir les graphes SHAP, LIME, PDP et équité.
7. À propos et profil · vérifier la lecture, les modifications du profil et la déconnexion. La création de compte et la récupération utilisent l’OTP de la plateforme.

Le CSV doit être UTF-8 et respecter 8 Mio et 10 000 lignes maximum. Télécharger le modèle depuis Clients. Le plugin de sélection utilise les autorisations du document sélectionné et nettoie sa copie temporaire. Les fichiers que vous enregistrez dans Android restent dans le dossier choisi.

Sur l’émulateur de recette, les trois CSV fictifs sont disponibles dans **Téléchargements → TELCO-recette**. Le sélecteur natif a servi à importer le fichier valide de 20 clients et à enregistrer le CSV exporté de 20 lignes de données. Pour recopier les fichiers sur un autre émulateur, utiliser `adb push` vers le dossier souhaité. Si les fichiers copiés directement sont absents du sélecteur, les indexer via `adb shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Download/TELCO-recette/clients_test_valides.csv`, en adaptant le nom du fichier.

## Google sur Android

Google Android est facultatif. Le bouton est visible seulement lorsqu’un identifiant client serveur public est fourni à Flutter et que la configuration correspondante est présente côté FastAPI. Le SDK Google natif demande un code serveur à usage unique, que FastAPI échange sur le point d’accès Google et dont il valide le jeton ID signé. La liaison d’un compte existant exige le mot de passe local. Si Google ne prouve pas suffisamment l’adresse, le compte suit le parcours OTP.

Dans Google Cloud Console :

1. Créer un client **Android** pour `ai.telcoretention.mobile`. Renseigner le SHA-1 de la signature employée pour installer l’APK.
2. Associer au même projet un client **Web** pour le serveur Android. Le client web du portail ne remplace pas l’enregistrement Android. Les secrets restent exclusivement dans l’environnement FastAPI. Utiliser de préférence un client serveur dédié à l’application.
3. Renseigner `AUTH_MOBILE_GOOGLE_CLIENT_ID` et `AUTH_MOBILE_GOOGLE_CLIENT_SECRET` dans le `.env` privé du backend. Si Google émet un `azp` Android distinct, renseigner aussi son ID dans `AUTH_MOBILE_GOOGLE_ANDROID_CLIENT_ID`. Reconstruire ou recréer uniquement FastAPI avec l’overlay mobile, puis lancer Flutter avec `--dart-define=GOOGLE_SERVER_CLIENT_ID=ID_PUBLIC_DU_CLIENT_SERVEUR`.
4. Conserver le mode Test et autoriser les comptes de test. Recetter en personne la connexion, la liaison, l’OTP éventuel et la dissociation. Les empreintes de production devront correspondre au certificat réellement distribué.

Empreintes publiques de la clé debug locale préparée pour ce projet :

- SHA-1 · `25:37:16:C3:BF:3A:9E:D0:DD:37:20:3D:29:30:B5:60:7F:A4:32:5A`
- SHA-256 · `80:DF:3E:AD:98:AD:98:38:83:E1:F6:0E:29:DA:10:21:29:A4:C9:FD:52:54:C0:1A:50:17:CC:19:B9:B8:1D:72`

La recette réelle Google requiert les identifiants autorisés. [Contrôle de l’identité Google côté serveur](https://developers.google.com/identity/sign-in/android/backend-auth)

## APK, HTTPS et suite iPhone

```sh
flutter build apk --debug --target-platform android-arm64
adb -s emulator-5554 install -r build/app/outputs/flutter-apk/app-debug.apk
flutter build apk --release --target-platform android-arm64 --dart-define=TELCO_URL=https://VOTRE_HOTE
```

Version `1.0.0+1`, package `ai.telcoretention.mobile`. Le build de recette utilise la signature debug locale. Le build release reste non signé par défaut. Avant distribution, configurez une clé de signature protégée et jamais enregistrée dans le repo. Pour un téléphone physique, l’adresse `10.0.2.2` ne s’applique pas. Utilisez un port redirigé en debug ou un portail HTTPS autorisé. Aucun backend public n’est fourni par l’APK.

La recette locale a produit `build/app/outputs/flutter-apk/app-debug.apk` pour ARM64 (128 350 900 octets). Son SHA-256 est `c9ba3d76082f338a47f76d39240d902f48d9fe429780772d608cc9cb369bb9b2`. L’APK a été installé sur `emulator-5554` (API 37). Le test du vrai portail et le parcours avec compte fictif ont réussi. Une recompilation peut produire une empreinte différente.

L’assemblage release ARM64 a également produit `build/app/outputs/flutter-apk/app-release.apk` (19 549 411 octets). Ce fichier de contrôle est non signé et utilise le domaine réservé `https://telco-retention.invalid`. Il faut fournir un portail HTTPS opérationnel et signer le build de distribution.

Pour un futur port iPhone, conserver les modules Flutter partagés, ajouter la cible iOS et configurer les permissions, le stockage Keychain, les identifiants Google iOS et le trousseau de signature sur l’environnement dédié.

## Signature de distribution

Conserver la clé privée hors du projet et prévoir une copie chiffrée séparée. Le jour de la préparation de la distribution, l’opérateur créera la clé avec une commande interactive comme `keytool -genkeypair -keystore /chemin/prive/telco-release.jks -alias telco-release -keyalg RSA -keysize 3072 -validity 10000`. Gradle accepte le chemin `TELCO_ANDROID_KEYSTORE`, l’alias `TELCO_ANDROID_KEY_ALIAS` et les mots de passe `TELCO_ANDROID_STORE_PASSWORD` et `TELCO_ANDROID_KEY_PASSWORD` via l’environnement privé de l’opérateur ou du CI. Importer ces valeurs depuis un coffre, puis les retirer de l’environnement après compilation.

```bash
flutter build apk --release --target-platform android-arm64 \
  --dart-define=TELCO_URL=https://telco.example.com \
  --dart-define=GOOGLE_SERVER_CLIENT_ID="$TELCO_GOOGLE_SERVER_PUBLIC_ID"
apksigner verify --print-certs build/app/outputs/flutter-apk/app-release.apk
```

Enregistrer le SHA-1 du certificat de distribution dans le client Google Android et consigner le SHA-256 pour contrôle. Si un magasin resigne les binaires, enregistrer aussi le certificat réellement utilisé sur les appareils. Le transport HTTP reste limité au build debug et aux adresses de boucle locale.
