# Render, Neon et TELCO RETENTION AI

## Périmètre et limites

La configuration Cloud utilise un service Web Docker Free dans la région Frankfurt et une base Neon existante. Render termine TLS. Nginx reçoit les requêtes sur `PORT`, puis route FastAPI et Streamlit sur des ports de boucle locale. Garder une seule origine publique permet de conserver les cookies de session, les WebSockets Streamlit et les routes mobiles existantes. La base persistante est Neon. Les pièces importées par les utilisateurs restent en mémoire pendant la session et les rapports fournis par le build sont en lecture seule. Les comptes locaux ne sont pas importés.

Le plan Render Free annonce 512 Mo de mémoire et 0,1 CPU, 750 heures de service par mois et par espace de travail, et une mise en veille après 15 minutes sans trafic entrant. Le réveil se fait à la requête. Les quotas de bande passante et de construction sont distincts, affichés dans Billing. Sans moyen de paiement, un dépassement peut suspendre les services ou bloquer les nouveaux builds. Le disque est éphémère, et les ports SMTP sortants 25, 465 et 587 sont bloqués. Les requêtes fonctionnelles ordinaires suffisent à réveiller le service. [Render Free](https://render.com/docs/free) · [Ressources par plan Render](https://render.com/docs/compute-plans) · [Docker Render](https://render.com/docs/docker)

Neon publie pour son offre Free 100 CU-heures par projet et par mois, 1 Go de stockage par projet et 5 Go de transfert public par projet. Le compute se met en veille après cinq minutes d’inactivité. Le tableau de bord du compte fait foi pour les plafonds attribués. La restauration instantanée de l’offre gratuite est limitée à six heures. [Offres Neon](https://neon.com/docs/introduction/plans)

MLflow, DVC, FLAML, H2O, KNIME, Prefect, Node-RED et les outils XAI restent dans le projet local. Le Web Cloud et Android identifient les rapports de surveillance comme historiques. Les campagnes déclenchées par l’interface restent disponibles à la demande. L’hébergement gratuit n’exécute ni la planification Prefect ni les alertes Node-RED.

## Mesure mémoire locale

La recette utilise l’image Linux AMD64, Docker Desktop sur Mac, une base PostgreSQL temporaire séparée, un compte fictif, un plafond cgroup de 512 Mio sans swap supplémentaire et un CPU de recette. Elle a exécuté une connexion, une prédiction, la campagne IBM sur 1 409 clients et la navigation des sept pages dans Chromium. Le pic observé sur la recette complète de référence est de 442 Mio. Aucune mise à mort OOM n’a été constatée. Avec le modèle v2 et le seuil 0,37, le lot a ciblé 200 clients et reproduit le gain net estimé de 10 010,41 MAD.

Ce test confirme la faisabilité mémoire pour une démonstration à un utilisateur. Les temps de réponse sur les 0,1 CPU de Render, la charge multiutilisateur et les réveils réels restent à mesurer sur le service autorisé. Les écritures FastAPI sont sérialisées en mode Cloud, avec un retour 503 si le service reste occupé. Si la recette publique dépasse la mémoire, une option est de séparer Streamlit du service API avec un proxy conservant la même origine. Deux instances Free consommeraient leurs heures dans le même quota d’espace de travail.

## Neon

La sonde utilise uniquement `SELECT 1` et vérifie TLS côté client avec `verify-full`. Elle lit `NEON_DATABASE_URL` dans `.env.cloud` sans afficher la chaîne. La commande depuis la racine est `.venv/bin/python scripts/probe_neon.py`.

1. Dans Neon, créer une branche ou une base de recette vide, dans la région voulue. Garder l’URL **directe** du rôle propriétaire pour Alembic. N’utiliser que des comptes fictifs lors de cette recette.
2. Charger l’URL propriétaire dans `AUTH_DATABASE_URL` depuis un fichier privé ou le coffre, sans la copier dans l’historique. Avec `TELCO_CLOUD=1`, les connexions SQLAlchemy imposent `verify-full` sur l’hôte Neon et utilisent le magasin CA de certifi.
3. Exécuter la migration depuis un environnement privé avant le déploiement. Ensuite créer `telco_runtime` comme rôle sans privilège de création et appliquer les droits SQL avec le propriétaire. Éviter un rôle Neon doté de privilèges administratifs hérités.
4. Fournir à Render la chaîne PostgreSQL du rôle applicatif, de préférence poolée. L’application garde au maximum deux connexions actives pour le pool, vérifie les connexions avant usage et recycle les connexions inactives. Ne pas relancer automatiquement une écriture d’authentification dont l’issue est inconnue.

```bash
TELCO_CLOUD=1 .venv/bin/alembic upgrade head
PGSSLMODE=verify-full PGSSLROOTCERT=/chemin/ca.pem psql -X -v ON_ERROR_STOP=1 -f deploy/cloud/neon_grants.sql
```

Pour `psql`, charger séparément le service PostgreSQL ou les paramètres `PGHOST`, `PGDATABASE` et `PGUSER` avec le rôle propriétaire et un fichier de mot de passe privé en mode 600. Pour Alembic, le script de démarrage accepte aussi `AUTH_MIGRATION_DATABASE_URL` comme option d’exploitation. Préférer une migration hors Render afin que les identifiants du propriétaire restent séparés. La recette locale a vérifié Alembic et l’authentification sur un PostgreSQL temporaire. Aucun schéma Neon n’a été écrit par la sonde.

## Gmail API

Le transport SMTP local reste le défaut. Pour le Cloud, le transport `gmail-api` rafraîchit un jeton d’accès via HTTPS, puis soumet le MIME HTML et texte à Gmail. Le plafond applicatif existant de 120 soumissions par 24 heures s’applique aussi à Gmail API. Le backend conserve les limitations OTP existantes et journalise des motifs génériques. Une acceptation Gmail ne garantit pas la réception.

1. Créer un projet Google Cloud dédié à la messagerie, activer **Gmail API**, renseigner le consentement, choisir **External** en mode **Testing** et ajouter le compte Gmail expéditeur aux utilisateurs de test.
2. Créer un client de type **Application Web**, dédié à la messagerie. Pour l’obtention initiale des jetons avec [OAuth Playground](https://developers.google.com/oauthplayground), autoriser exactement `https://developers.google.com/oauthplayground` comme redirect URI de ce client et sélectionner **Use your own OAuth credentials** dans les paramètres du Playground.
3. Demander uniquement `https://www.googleapis.com/auth/gmail.send`, donner le consentement avec la boîte expéditrice et échanger le code pour obtenir un refresh token. Le mode d’accès doit être hors ligne. Conserver le client secret et le refresh token dans le tableau de bord Render ou un coffre. La variable `AUTH_GMAIL_FROM` doit correspondre à la boîte autorisée.
4. Laisser `AUTH_MAIL_TRANSPORT=gmail-api`. Recetter inscription et récupération avec une destination autorisée. Si Google révoque le jeton ou le limite, suivre les erreurs de quota et redemander un jeton avec ce même compte.
5. Pour un projet externe en mode Test, le refresh token est normalement valable **sept jours** pour Gmail Send. Une utilisation durable dépend du statut de l’application et des exigences de vérification de Google. [Durée des jetons Google](https://developers.google.com/identity/protocols/oauth2#expiration) · [Portée Gmail Send](https://developers.google.com/workspace/gmail/api/auth/scopes)

Option à évaluer si Gmail API bloque : Mailjet documente une inscription sans carte, jusqu’à 6 000 messages par mois et la validation d’une adresse expéditrice individuelle par lien. Utiliser son API HTTPS, vérifier que l’adresse choisie est acceptée et recetter la délivrabilité. Les politiques de l’expéditeur et des destinataires peuvent limiter les envois sans domaine authentifié. Aucun transport Mailjet n’est configuré dans le projet. [Guide Mailjet](https://documentation.mailjet.com/hc/en-us/articles/37251169295003--Quick-Start-with-Mailjet)

## Dépôt privé et service Render

Préparer un instantané déployable distinct, sans sauvegarde ni historique Git du projet principal. Le workflow source et les 19 runs restent sur le Mac. Les fichiers Cloud contiennent un modèle v2, des rapports historiques et des exemples de démonstration IBM choisis par liste d’autorisation. Vérifier toutes les pièces avant publication. Confirmer notamment les droits de redistribution du jeu IBM et de ses extraits. Le projet source a documenté cette limitation dans docs/DATASET.md.

```bash
.venv/bin/python scripts/stage_cloud_runtime.py
cloud_tree="$HOME/telco-render-deploy"
.venv/bin/python scripts/stage_render_repository.py "$cloud_tree"
.venv/bin/python scripts/audit_render_repository.py "$cloud_tree"
docker build --platform linux/amd64 -f deploy/cloud/Dockerfile -t telco-cloud:recipe .
```

Après accord de publication privée et examen du contenu :

```bash
cd "$HOME/telco-render-deploy"
git init -b main
git add .
git diff --cached --check
git commit -m "Prépare TELCO RETENTION AI pour Render"
gh repo create telco-render-deploy --private --source=. --remote=origin --push
```

Dans Render, relier uniquement ce dépôt privé. Choisir **Web Service**, environnement **Docker**, région **Frankfurt**, type **Free**, Dockerfile `./deploy/cloud/Dockerfile`, contexte racine et santé `/v1/mobile/health`. Laisser les déploiements automatiques désactivés. Vérifier le plan gratuit avant de lancer l’import du Blueprint, car sa création peut déclencher un premier build. En cas de demande de carte, s’arrêter. L’URL Render fournit l’origine HTTPS par défaut via `RENDER_EXTERNAL_URL`. Les réglages secrets sont listés dans `.env.cloud.example` et `render.yaml`. Générer des valeurs distinctes pour `AUTH_OTP_SECRET` et `CHURN_API_KEY`. La passerelle filtre la clé d’API sur les requêtes publiques.

### Google Web et Android

Créer les clients destinés au Cloud en conservant ceux de la recette locale. Déclarer exactement `https://<service>.onrender.com/auth/oidc/google/callback` pour le client Web. Publier les informations de consentement et la confidentialité sur l’origine retenue. Vérifier dans Google Cloud Console que le sous-domaine attribué et sa preuve de propriété sont recevables. Le contrôle du sous-domaine n’accorde pas la propriété de `onrender.com`. Pour une propriété préfixe URL dans Search Console, le site Cloud peut afficher la balise HTML en lisant la valeur publique de `GOOGLE_SITE_VERIFICATION`. Recetter la preuve avec Google une fois le sous-domaine réellement attribué. Tant que Google n’a pas accepté la configuration, limiter les essais aux comptes de test autorisés. [Exigences Google OAuth](https://developers.google.com/identity/protocols/oauth2/production-readiness/policy-compliance)

Pour Android, conserver `ai.telcoretention.mobile`, déclarer le SHA-1 de la signature release et configurer le client serveur correspondant. Fournir seulement son identifiant public au build Flutter. Le client HTTPS Render laisse jusqu’à 90 secondes pour la première réponse et explique le démarrage différé. Les opérations d’écriture ne sont pas rejouées automatiquement.

```bash
cd mobile
flutter build apk --release --target-platform android-arm64 \
  --dart-define=TELCO_URL=https://exemple.onrender.com \
  --dart-define=GOOGLE_SERVER_CLIENT_ID="$TELCO_GOOGLE_SERVER_PUBLIC_ID"
apksigner verify --print-certs build/app/outputs/flutter-apk/app-release.apk
```

Le choix du domaine Render, les jetons Google Cloud distincts et la clé de distribution sont des prérequis manuels. Recetter les inscriptions, le consentement Google et l’activation OTP dans l’environnement définitif avant ouverture.

## Retour arrière

Conserver le commit de l’image validée et ses empreintes. En cas d’échec revenir au build précédent depuis Render, en vérifiant la compatibilité du schéma. Si le schéma exige une restauration, restaurer une sauvegarde sur une branche Neon isolée, vérifier comptes et liaisons, puis changer le DSN du service. Procéder à une sauvegarde avant toute migration. Conserver les rapports et données d’exploitation en dehors du disque Render.


## Contrôle avant ouverture

Vérifier les routes privées et les cookies Secure, la connexion Google Web et Android et les deux parcours OTP avec des comptes fictifs autorisés. Tester le réveil après une période naturelle de veille et mesurer la mémoire Render avec un lot réel de démonstration. Le proxy Cloud utilise le binaire officiel Nginx 1.30.9. La liste de dépendances Android release a été générée hors ligne. Le scan exhaustif des couches système et de la chaîne native Android reste une étape de validation. [Avis Nginx](https://nginx.org/en/security_advisories.html) Les versions Prefect et orjson de l’orchestration locale sont hors du runtime Cloud et leur maintenance reste à traiter séparément.


La recette concurrente de FastAPI a vérifié qu’une écriture en cours laisse répondre la santé HTTP, qu’une seconde écriture dépassant le délai reçoit 503 et `Retry-After: 5`, et que les écritures reprennent ensuite. Cette validation couvre le contrôle applicatif. La marge mémoire multiutilisateur et le temps de réveil sur l’instance Render restent à vérifier.

L’audit automatique a refusé l’exécution de Docker Scout en raison du risque de transmission externe de métadonnées ou de feuilles d’inventaire de l’image. L’examen réalisé consulte les avis publics à partir des versions et privilégie la validation locale. Avant publication, utiliser un scanner hors ligne autorisé ou faire approuver séparément son périmètre de transmission.

### Résultats de clôture

L’image Linux AMD64 avec Nginx 1.30.9, Pillow 13.0.0 et PyArrow 24.0.0 a rendu les sept pages après authentification. Le pic cgroup final est de **462 229 504 octets (440,8 Mio)**, avec **0 événement OOM** sous 512 Mio. La mesure instantanée Docker après navigation est de 426,5 Mio. Le rôle fictif `telco_runtime` n’avait pas le droit CREATE sur le schéma. La réponse de connexion a émis le cookie Secure, HttpOnly et SameSite=Lax. La validation TLS de Neon a été effectuée séparément, en lecture seule.

La non-régression compte 121 tests Python, 10 tests Flutter et 2 intégrations Android. Les 64 versions Python de l’image finale ont été consultées dans PyPI sans avis actif renvoyé par cette source. Cela ne couvre pas les dépendances système et Android natives. L’instantané privé préparé est `.render-deploy/`, exclu du Git local et contrôlé sur 94 fichiers ainsi que 349 blobs de l’historique. Le lot Cloud représente environ 1,6 Mio dans cet instantané. Les étapes de publication du guide s’appliquent à ce dossier après autorisation.
