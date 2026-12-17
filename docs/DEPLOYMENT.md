# Préparation du déploiement TELCO RETENTION AI

## Pile locale

Depuis la racine du dépôt, dans zsh ou Bash :

```bash
dc=(docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.gmail.yaml -f compose.accounts.mobile.yaml)
"${dc[@]}" config --quiet
"${dc[@]}" up -d --wait
curl -fsS http://127.0.0.1:8501/v1/mobile/health
```

Le portail local est sur http://127.0.0.1:8501. Android utilise http://10.0.2.2:8501. Le guide [Android](../mobile/README.md) contient les commandes de compilation.

## Production isolée

`compose.production.yaml` utilise un projet `telco-production` distinct. Seul Nginx publie des ports, pour HTTP et HTTPS. FastAPI peut sortir vers Google et Gmail. PostgreSQL, Streamlit et l’orchestration communiquent sur des réseaux privés. MLflow est placé sous le profil facultatif `experimentation`, sur un réseau interne. KNIME, H2O et FLAML restent des outils d’expérimentation hors ligne.

1. Copier `.env.production.example` vers un fichier privé hors Git et choisir l’hôte. Vérifier que le sous-réseau proxy du Compose est disponible. Si celui-ci change, mettre à jour ensemble l’adresse Nginx et `--forwarded-allow-ips`.
2. Préparer les fichiers secrets sous `TELCO_SECRET_DIR`. Les noms correspondent aux clés de la section `secrets` du Compose. Sur Linux, donner uniquement les droits de lecture requis au compte applicatif UID 10001 et au service PostgreSQL. Avec un secret fichier Compose, les permissions du fichier source comptent. Utiliser notamment un groupe dédié et des ACL si les UID diffèrent. Protéger le répertoire parent. [Secrets dans Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
3. Déposer l’export Random Forest v2 et les rapports vérifiés. Évaluer les permissions de lecture du modèle et donner à l’UID 10001 le droit d’écrire dans `reports` pour le scheduler uniquement. Monter le dossier des lots en lecture seule. Pour une migration de données, restaurer dans une base de préproduction isolée avant de basculer le trafic.
4. Avant de démarrer Nginx, obtenir le certificat du domaine réel en mode autonome auprès d’une AC. La configuration attend `live/<hôte>/fullchain.pem` et `privkey.pem`. Pour les renouvellements, utiliser le dossier ACME partagé et un hook qui recharge Nginx après succès.

```bash
prod=(docker compose --env-file /srv/telco/production.env -f compose.production.yaml)
"${prod[@]}" config --quiet
"${prod[@]}" build api web prefect
"${prod[@]}" up -d --wait
"${prod[@]}" exec -T portal nginx -t
sudo certbot renew --webroot -w /srv/telco/acme
"${prod[@]}" exec -T portal nginx -s reload
```

Ces commandes de production sont prévues pour l’hôte choisi. Le serveur redirige HTTP vers HTTPS, ajoute HSTS, gère le WebSocket Streamlit et limite les requêtes à 9 Mio. L’application applique sa propre limite de 8 Mio pour les CSV. `AUTH_ORIGIN` utilise l’origine HTTPS et le backend émet alors des cookies Secure. La migration Alembic doit réussir avant le démarrage de FastAPI. Les tâches Prefect sont enregistrées pour 8 h le premier du mois et 9 h chaque jour, fuseau Africa/Casablanca. Après un arrêt, vérifier les runs en attente et le lot du mois. Les rapports déjà publiés sont réutilisés.

## Retour arrière

Sauvegarder avant chaque migration. Conserver les tags ou digests d’images validés et l’export signé du modèle précédent. En cas de panne applicative, revenir aux images validées si le schéma reste compatible. Une restauration PostgreSQL incompatible passe par une nouvelle base privée restaurée et vérifiée, puis une bascule contrôlée. Pour revenir au modèle précédent, utiliser la procédure du registre et valider le modèle, le seuil et les résultats avant reprise du trafic.

## Google et Gmail

Conserver les trois clients locaux. Préparer les clients de distribution dans le projet de production retenu. Enregistrer exactement `https://<hôte>/auth/oidc/google/callback` pour Google Web. Configurer la marque, les liens HTTPS vers les conditions et la confidentialité, le domaine autorisé, l’audience et les vérifications demandées dans la console. Déclarer le package Android et le SHA-1 de la clé réellement distribuée, puis associer son client serveur. Conserver les secrets côté FastAPI. [Règles de production Google OAuth](https://developers.google.com/identity/protocols/oauth2/production-readiness/policy-compliance)

Gmail SMTP utilise STARTTLS sur le port sortant 587. Surveiller les rejets et le quota du compte réel. La limite varie selon le type de compte et le mode d’envoi. Si le volume attendu dépasse le quota, évaluer une messagerie transactionnelle ou un relais de domaine authentifié et conserver le même parcours OTP. [Limites Gmail](https://support.google.com/mail/answer/22839)

## Référence de recette locale

Avant modifications : 118 tests Python, 8 Flutter et 2 intégrations Android réussis. Après modifications : 118 Python sur les dépendances locales et corrigées, 9 Flutter et 2 intégrations Android réussis. Les sept pages Streamlit ont été rendues dans le moteur de test. Le registre local contient 19 runs, les 49 empreintes sont conformes et Random Forest v2 conserve son seuil 0,37. La pile de production a été validée par Compose, par le test de syntaxe Nginx et par des démarrages isolés des images API et Web. Une recette complète avec le domaine et l’hôte futurs reste nécessaire.
