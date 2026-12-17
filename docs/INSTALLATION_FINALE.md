# Guide d'installation et de livraison — TELCO RETENTION AI

## 1. Version finale du projet

Projet EMSI — 5e année IA et Science des Données.
Sujet 18 — Déploiement d'applications intelligentes.

Ce document décrit la livraison finale du projet.
Le fichier GUIDE_TECHNIQUE.md conserve les étapes historiques.

## 2. Dépôt GitHub

https://github.com/fati12elm/telco-retention-ai-academic

Le dépôt académique est privé et distinct du dépôt de déploiement Railway.
Un accès GitHub autorisé est nécessaire pour le cloner.

```bash
git clone https://github.com/fati12elm/telco-retention-ai-academic.git
cd telco-retention-ai-academic
```

Ne pas réinitialiser Git ou DVC après clonage.

## 3. Installation des dépendances

### macOS

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip check
```

Sur Apple Silicon, installer libomp avec Homebrew si nécessaire.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

La recette finale complète a été réalisée sur macOS ARM64.
Le rejeu complet de cette livraison sur Windows reste à vérifier.

## 4. Données et ressources DVC

Le dépôt contient les pointeurs DVC et les fichiers de configuration,
mais pas les données IBM ni l'ensemble des artefacts générés.

Les conditions spécifiques de redistribution du dataset restent
à confirmer.

Deux méthodes sont possibles.

### A. Restauration depuis une sauvegarde autorisée

Configurer un stockage DVC autorisé et accessible au destinataire,
puis, dans une nouvelle copie du projet :

```bash
dvc pull
dvc status
dvc dag
```

Un stockage DVC partagé n'est pas actuellement fourni par GitHub.

L'export actif, le registre MLflow et les rapports de démonstration
nécessitent également une restauration séparée.

Ressources essentielles :

- artifacts/active.joblib
- artifacts/monitor.json
- artifacts/evaluation.json
- mlflow.db et les artefacts MLflow correspondants
- reports/2026-12/demo_batch.csv
- reports/final-monthly-demo/
- reports/final-active-evaluation/
- reports/phase3/active/
- reports/phase4/
- reports/phase5/
- reports/h2o/result.json
- reports/knime/result.json

Utiliser uniquement des ressources dont le partage est autorisé.
Ne jamais transférer les bases de comptes, les secrets ou les vrais
lots clients avec la livraison académique.

### B. Régénération locale

En l'absence d'une sauvegarde autorisée :

```bash
python -m src.download
dvc repro
dvc dag
dvc status
python -m src.registry promote
python -m src.evaluate --active
```

Effectuer cette procédure dans une copie de travail indépendante,
et non sur le déploiement Railway actif.

La nouvelle provenance, les identifiants MLflow, les versions du
registre et les métriques peuvent différer de la recette archivée.

Le modèle régénéré ne doit pas être présenté automatiquement
comme étant le modèle historique v2.

Les rapports de monitoring, les campagnes et les analyses complémentaires
doivent ensuite être régénérés selon le GUIDE_TECHNIQUE.md.

## 5. Configuration locale

Créer une clé API dédiée à l'environnement local.

Sur macOS, uniquement si le fichier .env n'existe pas :

```bash
(umask 077; set -C
python -c 'import secrets; print("CHURN_API_KEY=" + secrets.token_urlsafe(32)); print("API_URL=http://127.0.0.1:8000")' > .env
)
```

Consulter .env.example pour les autres paramètres.
Ne jamais commiter un fichier contenant de vraies valeurs privées.

## 6. Lancement avec Docker

Démarrer Docker Desktop.

Après restauration ou génération du modèle et des ressources :

```bash
docker compose up -d --build --wait --wait-timeout 90
docker compose ps
curl -fsS http://127.0.0.1:8000/health
```

Services de base :

| Service | Adresse locale |
|---|---|
| Streamlit | http://127.0.0.1:8501 |
| FastAPI | http://127.0.0.1:8000 |
| Swagger | http://127.0.0.1:8000/docs |
| MLflow | http://127.0.0.1:5050 |
| Prefect | http://127.0.0.1:4200 |

MLflow et Prefect nécessitent leur propre démarrage.

Les comptes utilisateurs, PostgreSQL, Gmail, Node-RED et le portail
Nginx nécessitent les configurations Compose complémentaires
et leurs paramètres privés.

Consulter le guide historique et les documents de déploiement.

## 7. Lancement de MLflow

```bash
mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5050 --workers 1
```

La recette historique conserve 17 runs comparables,
plus les résultats supplémentaires H2O et KNIME.

## 8. Déploiement Cloud final

Application de démonstration :

https://telco-retention-ai-production.up.railway.app

Architecture :

- FastAPI et Streamlit derrière Nginx.
- PostgreSQL Neon pour les comptes.
- Authentification Web par e-mail, OTP et Google.
- Node-RED pour les déclenchements.
- Prefect Server et runner pour l'orchestration.

Vérification de santé :

```bash
curl -fsS https://telco-retention-ai-production.up.railway.app/v1/mobile/health
```

La dernière recette a confirmé le chargement du modèle v2.

Un déclenchement Node-RED vers Prefect a été validé sur un lot
IBM de démonstration de 200 clients.

Les campagnes mensuelles et la surveillance quotidienne sont planifiées.
Les résultats sont consultables via les rapports produits.

Les données IBM sont statiques. Aucune campagne réelle ni promotion
automatique d'un nouveau modèle n'est réalisée.

Railway remplace Render comme hébergement final de cette recette.
Les documents Render sont conservés à titre historique.

La disponibilité du service pendant la soutenance doit être vérifiée.
Elle dépend notamment du forfait et des ressources d'hébergement.

## 9. Kubernetes

Recette réalisée sur Kind v0.33.0 et Kubernetes v1.37.0,
avec un cluster local ARM64 nommé telco.

- Namespace : telco-demo.
- Deployment : telco-api.
- Service : telco-api, ClusterIP, port 8000.
- PVC : telco-model, 1 Gio.
- Secret : telco-api.
- Utilisateur du conteneur : UID 10001.

Commandes de vérification du cluster existant :

```bash
kind get clusters
kubectl --context kind-telco get nodes
kubectl --context kind-telco -n telco-demo get deployments,pods,services,pvc
```

Pour une démonstration depuis le Mac :

```bash
kubectl --context kind-telco -n telco-demo port-forward svc/telco-api 18000:8000
```

Dans un autre terminal :

```bash
curl -fsS http://127.0.0.1:18000/health
```

Le manifeste est disponible dans deploy/kubernetes/api.yaml.

Un nouveau cluster exige préalablement le chargement de l'image Docker,
la création du Secret et l'initialisation du PVC avec le modèle.

Résultats de recette :

- Six tests fonctionnels réussis sur six.
- Accès non autorisés refusés.
- Prédictions individuelle et batch cohérentes.
- Artefacts conservés après remplacement du pod.
- Prédiction de référence : 24,6679 % avant et après remplacement.
- Un timeout transitoire a été observé, puis les tests direct
  et via le Service ont réussi.

Cette recette concerne un cluster local et non un cluster
de production distribué.

## 10. KNIME et H2O

Le workflow KNIME portable final est disponible localement :

reports/knime-portable/Telco_Portable_Final.knwf

Il a été réimporté et exécuté dans un autre emplacement du même Mac.
Les 1 409 probabilités de validation ont été reproduites à l'identique.

Le workflow embarque des données IBM : sa redistribution
reste conditionnée aux droits applicables au dataset.

Consulter docs/KNIME.md et docs/H2O.md.

## 11. Application Android

Le code source est disponible dans mobile/.

```bash
cd mobile
flutter pub get
flutter analyze
flutter test
```

Recette :

- Analyse statique sans erreur.
- Dix tests widgets réussis.
- Un parcours d'intégration Android réussi avec backend isolé.
- APK Release ARM64 signé et installé sur émulateur.
- Communication HTTPS avec Railway.

L'APK et la clé privée de signature ne sont pas dans GitHub.

La connexion Google native sur Android n'est pas validée.
La connexion Google du portail Web reste opérationnelle
selon la recette effectuée.

Consulter mobile/README.md pour les paramètres de compilation.

## 12. Validation et limites

Les audits Gitleaks du code destiné à GitHub n'ont détecté aucun secret.
La dernière recette isolée d'authentification a réussi 25 tests sur 25,
après restauration des ressources de démonstration et des graphiques XAI.

Les résultats historiques de validation du modèle actif sont conservés
dans les documents et rapports locaux.

Le dépôt de code seul n'est pas une livraison autonome contenant
les données, les modèles, le registre et les rapports.

Les gains de fidélisation sont simulés sous des hypothèses métier.
Aucun effet causal des offres n'a été démontré.

## 13. Remise académique

Préparer :

- L'accès au dépôt GitHub privé.
- La démonstration de l'application Web.
- Les ressources locales de secours dont la remise est autorisée.
- Les preuves MLflow, DVC, H2O, KNIME et XAI.
- La présentation PowerPoint et la démonstration orale.

Les usages de ChatGPT et Codex sont déclarés dans GUIDE_TECHNIQUE.md.

Aucun rapport académique séparé n'est demandé.
