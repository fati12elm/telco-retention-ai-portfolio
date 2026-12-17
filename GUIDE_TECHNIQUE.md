# TELCO RETENTION | Sujet 18 — Déploiement d'applications intelligentes

**EMSI · 5e année IA & Science des Données · Année 2026–2027**  
**Enseignant : Dr. El Mehdi EL GRAOUI**  
**Réalisateurs : à renseigner par le binôme**

## 0. Ce que contient cette livraison

Application locale de prédiction du churn et de ciblage mensuel. Le CSV IBM est importé sans clé Kaggle. La validation sur Mac Apple Silicon a produit 17 runs MLflow. Sur 1 409 clients du test indépendant, le modèle actif v2 a obtenu une AP de 0,6368 et un F1 de 0,6256. Les tests pytest utilisent un jeu synthétique temporaire. Le [bilan de validation](docs/VALIDATION.md) détaille les preuves et les limites. Le [plan de soutenance](docs/SOUTENANCE.md) indique les captures à prendre.

### Architecture

```mermaid
flowchart TD
 A[CSV IBM pseudonymisé] --> B[DVC prepare : train / validation / test]
 B --> C[16 configurations sklearn + FLAML]
 C --> D[MLflow : 17 runs minimum / registre / alias]
 C --> E[Test indépendant / équité / fiche modèle]
 D --> F[Export de production : active.joblib]
 E --> F
 F --> G[FastAPI dans Docker]
 G --> H[Streamlit : prédiction et campagne]
 F --> I[Batch mensuel : ciblage / gain net]
 F --> J[Monitoring PSI / TVD]
 J --> H
 J --> K[Revue humaine / nouveaux labels / réentraînement]
 K --> B
```

## 1. Prérequis

Python **3.11**, Git, VS Code et Docker Desktop (pour le déploiement final). Le projet fonctionne sur CPU, sans CUDA ni GPU. Une connexion Internet est nécessaire pour les dépendances et le CSV. Ouvrir le dossier `TelcoChurn_MLOps` extrait du ZIP dans VS Code (File > Open Folder). Toutes les commandes sont à exécuter depuis ce dossier, pas depuis `src`.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
python -m pip freeze | Out-File -Encoding ascii requirements-lock.txt
```

### macOS (Terminal zsh)

Sur Apple Silicon, utiliser un Python arm64 natif. Les paquets XGBoost et LightGBM installés avec `flaml[automl]` chargent la bibliothèque OpenMP de Homebrew. Si `libomp` est absente, l’installer avec `brew install libomp` avant de vérifier l’import de FLAML.

```bash
uname -m
python3.11 --version
git --version
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --no-cache-dir -r requirements.txt
python -m pip check
python -c 'from flaml import AutoML; print(AutoML.__name__)'
python -m pip freeze > requirements-lock.txt
```

Pour recréer l’environnement macOS arm64 avec Python 3.11, utiliser `python -m pip install -r requirements-lock.txt` dans un venv neuf. Le fichier fige les versions des paquets Python résolus sur ce poste. Les images utilisent `requirements-runtime.txt` pour l’API et `requirements-ui.txt` pour Streamlit. Le fichier `constraints-docker.txt` aligne les versions partagées de NumPy, SciPy, PyArrow et `python-dateutil` sur le verrouillage local. Utiliser la même version de scikit-learn pour entraîner et charger un modèle sérialisé.

Après avoir ouvert Docker Desktop et attendu le démarrage du moteur, vérifier le client, le serveur et Compose.

```bash
docker version
docker compose version
```

Si Docker demande Rosetta au démarrage sur Apple Silicon, les deux conteneurs du projet peuvent fonctionner en arm64 natif. Le réglage Docker Desktop d’émulation x86_64 a été désactivé sur le poste de validation.

## 2. Jalon 1 — Git, DVC et données

Initialiser un **nouveau dépôt local**, distinct de tp-mlops. Ne pas imbriquer ce projet dans un autre dépôt Git sauf si cela est voulu.

```bash
 git init -b main
 dvc init
 git add .
 git commit -m "J1 - Initialisation et cadrage Telco Churn"
 python -m src.download
 dvc add data/raw/telco.csv data/raw/provenance.json
 git add .
 git commit -m "J1 - Versioning du dataset IBM pseudonymise"
```

Si Git demande votre identité, configurer vos vrais nom et adresse avec `git config user.name "Votre nom"` et `git config user.email "Votre email"`, puis reprendre le commit.

Si le téléchargement automatique échoue, ouvrir https://www.kaggle.com/datasets/blastchar/telco-customer-churn ou https://github.com/IBM/telco-customer-churn-on-icp4d/blob/master/data/Telco-Customer-Churn.csv, télécharger le CSV puis exécuter `python -m src.download --file "chemin/vers/WA_Fn-UseC_-Telco-Customer-Churn.csv"`. Le script valide le schéma, pseudonymise les identifiants et écrit la provenance avec les SHA256.

### DVC remote local (facultatif mais recommandé pour sauvegarde)

Windows :

```powershell
New-Item -ItemType Directory -Force "$HOME\dvcstore-telco"
dvc remote add --local -d localstore "$HOME\dvcstore-telco"
dvc push
```

Mac :

```bash
mkdir -p "$HOME/dvcstore-telco"
dvc remote add --local -d localstore "$HOME/dvcstore-telco"
dvc push
```

Un remote local n'est pas accessible au professeur sur une autre machine. Pour reproduire, le professeur peut retélécharger le CSV et relancer les étapes, ou utiliser un stockage DVC partagé autorisé. Pour le remote local, ne pas publier un chemin contenant des informations personnelles : utiliser `dvc remote modify --local localstore url <chemin>` si besoin et vérifier `.dvc/config` avant push Git. Les données réelles de clients ne doivent jamais être publiées.

## 3. Jalon 2 — Pipeline complet, MLflow, AutoML

```bash
 dvc repro
 dvc dag
 dvc status
 git add .
 git commit -m "J2 - Pipeline reproductible et evaluation"
```

Le pipeline exécute :

- `prepare` : nettoyage et split stratifié 60/20/20, sans fuite d'identifiant ; le genre sert uniquement à l'audit ; 10 entrées métier.
- `train` : 1 dummy, 5 régressions logistiques, 4 Random Forest, 3 Extra Trees, 3 Gradient Boosting et 1 FLAML (17 runs comparables au total si tout aboutit). Le classement est fait sur AP validation, puis F1. Le seuil F1 est choisi sur validation, pas sur test. Aucun score n'est fixé à l'avance.
- `evaluate` : test indépendant, AP, ROC AUC, F1, précision, rappel, Brier, matrice de confusion, importance par permutation, explication locale et équité.

DVC cache les sorties. Le second `dvc repro` affiche les étapes à jour. Après `dvc push`, `dvc status --cloud` confirme la synchronisation locale. Dans une copie de travail munie du même `dvc.lock` et du remote local, `dvc fetch artifacts/experiments.csv` puis `dvc checkout artifacts/experiments.csv` restaurent le tableau des runs. Garder la base MLflow et ses artefacts locaux pour conserver le registre. Pour recréer les runs dans une nouvelle base, utiliser `dvc repro -f`.

### Consulter MLflow

Dans un terminal dédié (venv activé) :

```bash
mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5050 --workers 1
```

Ouvrir http://127.0.0.1:5050 puis l'expérience **Telco Churn - validation commune**. Trier par `average_precision`. Le port 5050 a été utilisé sur le Mac de validation, où le port 5000 était occupé. Les runs sont enregistrés directement dans SQLite, même sans interface ouverte.

### Comparer les modèles classiques et l’AutoML

Le benchmark réutilise les runs de `artifacts/experiments.csv` et leurs modèles archivés dans MLflow. La comparaison des scores se fait sur la même validation pour tous les modèles. La durée d’ajustement est mesurée lors d’un nouvel essai en mémoire avec le même protocole. La latence mesure `predict_proba` après échauffement sur les mêmes lignes, sans HTTP ni explication locale.

```bash
python -m scripts.benchmark_automl --output reports/phase4
```

Pour rejouer cette commande, garder les artefacts MLflow et les rapports `reports/phase2/validation-summary.json` et `reports/phase3/active/evaluation.json`. Le [bilan AutoML](docs/VALIDATION.md#comparaison-automl) commente les mesures. Dans `reports/phase4/`, `comparaison-validation.csv` présente les 17 runs, `budgets-flaml.csv` distingue les scores archivés des nouvelles mesures, et `performance-data.json` réunit les données structurées prévues pour la page Performance de TELCO RETENTION AI. Le test indépendant du modèle actif figure dans un bloc distinct.

### Explicabilité et équité

L’analyse XAI du modèle actif s’exécute dans un environnement Python 3.11 distinct. La configuration testée sur Apple Silicon reprend les versions de scikit-learn et NumPy de l’entraînement. Les bibliothèques XAI sont réservées à l’analyse locale.

```bash
python3.11 -m venv .venv-xai
.venv-xai/bin/python -m pip install -r requirements-xai-lock.txt
.venv-xai/bin/python -m pip check
MPLCONFIGDIR="$PWD/.venv-xai/matplotlib-cache" .venv-xai/bin/python -m scripts.xai_report
```

Le script relit l’export actif et le rapport d’évaluation enrichi de `reports/phase3/active/`. Dans `reports/phase5/`, la fiche `MODEL_CARD.md` commente SHAP, LIME, les PDP et l’équité. `xai-data.json` et les CSV agrégés préparent l’intégration dans TELCO RETENTION AI. Les graphiques décrivent les prédictions du modèle et les écarts observés sur le test.

### Promotion et export pour l'API

```bash
python -m src.registry promote
python -m src.evaluate --active
```

Deux candidats sont enregistrés (meilleur et second sur validation), `production` désigne le meilleur et `previous` une version de secours. L’export `artifacts/active.joblib` matérialise l’alias. Le garde-fou rapproche le `run_id`, l’empreinte SHA256 du modèle MLflow, l’empreinte du jeu de test et les critères du rapport. Il bloque la promotion en cas d’écart. Si le critère d’AP ≥ 0,45 et F1 ≥ 0,55 échoue, l’option `--allow-below-target` est réservée à une démonstration explicitement dégradée.

Pour auditer les artefacts existants et conserver les rapports historiques, produire les rapports enrichis dans un dossier distinct. Cette évaluation réutilise les modèles déjà entraînés.

```bash
python -m src.evaluate --output reports/phase3/candidate
python -m src.evaluate --active --output reports/phase3/active
```

Pour une promotion ultérieure et autorisée à partir du rapport enrichi, la commande accepte `--report reports/phase3/candidate/evaluation.json`. Pour une reprise manuelle de l’export à partir de l’alias courant, utiliser `python -m src.registry export`. En cas d’échec pendant une bascule, la commande tente de restaurer les alias et conserve l’export précédent.

Le second candidat de secours est classé sur validation et n'est pas garanti au-dessus des critères test ; l'évaluer avant un rollback réel. Ne pas confondre alias `production` local et mise en production externe.

## 4. Jalon 3 — Tests, API et interface

```bash
python -m pytest -q
```

Les tests synthétiques ne modifient pas les artefacts du projet. Ensuite, générer la clé d'API locale :

**Windows :**

```powershell
$key = python -c "import secrets; print(secrets.token_urlsafe(32))"
@("CHURN_API_KEY=$key", "API_URL=http://127.0.0.1:8000") | Set-Content -Encoding ascii .env
```

**Mac :**

```bash
( umask 077; set -C
  python -c 'import secrets; print("CHURN_API_KEY=" + secrets.token_urlsafe(32)); print("API_URL=http://127.0.0.1:8000")' > .env
)
```

Ne jamais commiter `.env` ni montrer la clé sur une capture.

### Option A — Docker Compose (recommandée, un seul terminal suffit)

Démarrer Docker Desktop, attendre que le moteur soit prêt, puis :

```bash
docker compose up -d --build --wait --wait-timeout 90
docker compose ps
docker compose logs --tail=50 api
```

Ouvrir l'interface **http://127.0.0.1:8501** et Swagger **http://127.0.0.1:8000/docs**. Les deux conteneurs s'exécutent en arrière-plan et n'occupent pas le terminal. Ils écoutent uniquement sur l'interface locale de l'hôte. Dans Swagger, cliquer Authorize et saisir la clé du fichier `.env` (ne pas la partager). `GET /health` est public, le reste est protégé par la clé. Le modèle actif est monté en lecture seule, le service tourne sous un utilisateur non root.

### Option B — Sans Docker pour développer (deux terminaux)

Terminal 1, venv activé :

```bash
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --env-file .env
```

Terminal 2, venv activé :

```bash
python -m streamlit run webapp/app.py --server.port 8501
```

Les mêmes URLs fonctionnent. Pour la démonstration hors ligne, calculer un premier score, arrêter l’API avec `docker compose stop api`, modifier une valeur et soumettre le formulaire. Streamlit conserve la saisie et identifie le dernier résultat réussi. Redémarrer avec `docker compose start api` puis soumettre à nouveau.

### Phase 8 du plan de réalisation — Refonte TELCO RETENTION AI

La phase 8 transformera Streamlit en tableau de bord de fidélisation utilisable par un non-informaticien. L’interface utilisera le bleu nuit `#0F172A`, le bleu `#2563EB`, le turquoise `#14B8A6`, le gris clair `#F1F5F9` et le blanc. Le design prévoit un logo, une navigation latérale à icônes, une typographie moderne, des cartes KPI, des graphiques Plotly interactifs, des jauges, des tableaux filtrables et des indicateurs de statut. Les libellés, aides et erreurs seront en français. Les mises en page seront vérifiées sur écran large et étroit.

| Page | Contenu à livrer | Données utilisées |
|---|---|---|
| **Tableau de bord général** | Clients analysés, distribution des risques, budget de la campagne affichée et gain net estimé | Dernier lot analysé dans la session et résumé de campagne associé, avec mois et version du modèle |
| **Prédiction individuelle** | Formulaire, jauge, score de résiliation, seuil, facteurs explicatifs et suggestions de fidélisation soumises à une revue humaine | Réponse réelle de `/v1/predict`. Les suggestions sont des pistes métier, sans effet causal mesuré. |
| **Analyse des clients** | Segmentation selon le risque, graphiques Plotly, filtres et tableau des clients analysés | Scores réellement calculés sur l’ensemble du lot importé et identifiants pseudonymisés |
| **Campagnes de fidélisation** | Import CSV mensuel, ciblage, budget utilisé, coût des offres, marge, gain net estimé, sensibilité et export CSV | Résumé et ciblage de `/v1/batch`, avec les hypothèses de calcul et une indication explicite pour les lots de démonstration |
| **Monitoring MLOps** | État de l’API, version active, PSI, TVD, seuils, alertes et état du rapport | `/health`, `/v1/model-info` et `/v1/monitoring`, avec indication des rapports simulés ou liés à une autre version |
| **Performance et explicabilité** | Comparaison des expérimentations, métriques d’évaluation, matrice de confusion, importance des variables et équité par groupe | Runs MLflow existants, `artifacts/experiments.csv` et rapport d’évaluation de la version affichée |

`/v1/batch` renvoie les clients **ciblés** et le résumé de campagne. `POST /v1/score-batch` utilise le même modèle actif et la même clé pour obtenir les scores de **tous les clients analysés**. Le budget, le gain et le format CSV de ciblage suivent le contrat existant. Les rapports locaux sont montés en lecture seule dans le conteneur Streamlit. La page Performance sépare le classement sur validation des résultats du test indépendant et affiche la version de l’évaluation.

L’interface affichera un état vide si le lot, le rapport ou les métriques manquent. En cas de coupure, elle préservera la saisie et identifiera tout résultat précédemment obtenu comme tel. La version du modèle sera visible dans les pages qui affichent des scores ou des résultats de suivi. Les gains resteront présentés comme des estimations dépendantes des hypothèses du projet.

À la phase 8, la validation comprendra les tests existants et un parcours de bout en bout sur les six pages. Vérifier en particulier le budget, l’export CSV, les données absentes, le CSV invalide, la panne et la reprise de l’API, ainsi que la concordance des résultats affichés avec MLflow et les rapports. Reconstruire le conteneur web avec `docker compose up -d --build --no-deps web`, puis vérifier la navigation, la lisibilité et le rendu responsive dans le navigateur sur `http://127.0.0.1:8501`.

### Tests HTTP et latence réelle

```bash
python -m scripts.latency --requests 100 --workers 5 --output reports/latency-repetition.json
```

La recette archivée figure dans `reports/final-hardened-http-latency.json`. Une répétition écrit dans un fichier séparé. Ces mesures incluent l'explication locale. Pas de contrainte spécifique de 100 ms pour le sujet 18 ; expliquer les résultats réels. L'API valide les valeurs, protège par clé, ne logue ni identifiant client ni valeurs d'entrée. Pour une publication externe (bonus), TLS, rotation de clé, contrôle d'accès et protection de débit doivent être configurés ; le projet local ne les prétend pas actifs.

## 5. Sujet 18 — Campagne mensuelle et gain net

```bash
python -c 'import pandas as pd; from pathlib import Path; from src.common import FEATURES; out = Path("reports/2026-12/demo_batch.csv"); out.parent.mkdir(parents=True, exist_ok=True); pd.read_csv("data/processed/test.csv", dtype={"customerID": str})[["customerID", *FEATURES]].to_csv(out, index=False)'
python -m src.campaign --input reports/2026-12/demo_batch.csv --month 2026-12
```

La commande génère `reports/2026-12/targeting.csv` et `campaign_summary.json`. Dans l’onglet Campagne mensuelle de Streamlit, importer `reports/2026-12/demo_batch.csv`, sélectionner décembre 2026, générer le ciblage et télécharger le CSV. Le lot de démonstration est tiré du jeu de test et contient uniquement l’identifiant pseudonymisé et les dix variables du modèle. Pour une campagne opérationnelle, fournir un nouveau lot pseudonymisé du mois concerné.

Hypothèses modifiables dans `params.yaml` : budget 10 000 MAD, offre 50 MAD, marge 100 MAD/mois, horizon 6 mois, effet de fidélisation supposé 25 %. Le gain attendu par client est `p(churn) × effet supposé × marge mensuelle × horizon - coût de l'offre`. Seuls les gains positifs sont retenus dans la limite du budget. L'effet est une hypothèse (pas un uplift appris), avec une analyse de sensibilité à 10/25/40 %. Les scores ne sont pas des probabilités calibrées garanties. Les données IBM n'ont pas d'unité MAD : on ne convertit pas les charges du CSV ; les hypothèses métier séparées sont en MAD.

Pour la commande mensuelle unique (un lot par mois) :

```bash
python -m scripts.monthly --input reports/2026-12/demo_batch.csv --month 2026-12 --demo --output reports/monthly/repetition-2026-12
```

Le rapport de campagne, les scores, le ciblage et le contrôle de dérive sont écrits dans un répertoire inédit. Le contrôle historique affiché dans l’API reste disponible. Utiliser un chemin de sortie inédit pour chaque répétition.

Pour l'industrialiser, planifier cette commande chaque début de mois avec le Planificateur de tâches Windows ou cron macOS/Linux (répertoire de travail = racine projet, Python = chemin absolu vers `.venv`, entrée = fichier du mois). La planification n'est pas installée automatiquement, car les fichiers et chemins mensuels dépendent du poste. Le traitement ne doit pas être lancé sur le test comme s'il était un vrai lot opérationnel.

## 6. Jalon 4 — Surveillance, alerte et réentraînement

```bash
python -m src.monitor --input data/processed/test.csv
python -m src.monitor --input data/processed/test.csv --simulate
```

Le premier calcule PSI (numérique) et TVD (catégoriel) par rapport à l'entraînement. Le second crée une dérive contrôlée (charges +70 %, contrats mensuels) et doit normalement déclencher une alerte, à vérifier. Seuils initiaux documentés : PSI ≥ 0,20, TVD ≥ 0,15 ; ils sont heuristiques, à adapter avec un historique. Dans l'onglet Surveillance, cliquer Actualiser. Une alerte ne signifie pas forcément perte de performance. Mesurer AP/F1 à réception des labels ; demander une revue humaine et contrôler les données avant réentraînement.

### Réentraînement contrôlé

1. Sauvegarder la version DVC/Git et relever la version `production`.
2. Obtenir des nouvelles données **étiquetées**, autorisées, compatibles et pseudonymisées ; valider leur provenance, éviter les doublons et séparer les périodes si des dates existent. Le split actuel est stratifié, approprié au dataset statique mais pas à une vraie série mensuelle.
3. Importer le CSV compatible (le script attend au moins 1000 lignes et les colonnes d'origine) :

```bash
python -m src.download --file "chemin/nouveau_lot_avec_labels.csv" --source "Provenance documentee" --license "Conditions autorisees"
dvc add data/raw/telco.csv data/raw/provenance.json
dvc repro
python -m src.registry promote
python -m src.evaluate --active
docker compose restart api
```

4. Examiner test, équité, drift, latence et effets métier ; ne promouvoir qu'après revue. Utiliser un test de référence gelé ou une validation temporelle lorsque disponible pour comparer les versions en production. `git add .` et commit explicite après validation.

### Retour arrière (démonstration)

```bash
python -m src.registry rollback
python -m src.evaluate --active
docker compose restart api
```

Vérifier `/health` et `/v1/model-info` : la version doit changer. Relancer la surveillance pour cette version. Exécuter de nouveau `rollback` pour rétablir la version initiale (les alias sont échangés). Si API hors Docker, arrêter puis relancer uvicorn. Ce retour arrière concerne le modèle et ses métadonnées, pas automatiquement les données ou le code.

## 7. GitHub, livraison et arrêt

Consulter l’historique local avec `git log --oneline --graph`. Git suit le code, `params.yaml`, `requirements-lock.txt`, `dvc.yaml`, `dvc.lock` et les pointeurs `.dvc`. Les règles Git écartent les données, la clé, les modèles binaires, la base MLflow et les rapports locaux. Vérifier `git status --short` et `git diff --cached --name-only` avant chaque commit.

La publication GitHub est facultative pour cette exécution locale. Après autorisation, créer un dépôt GitHub vide (privé ou partagé selon le professeur), puis utiliser son URL.

```bash
git branch -M main
git remote add origin <URL_DU_DEPOT>
git push -u origin main
```

Pour arrêter les conteneurs : `docker compose down`. La base et les modèles restent sur le disque. Ne pas supprimer `artifacts`, `.dvc/cache` ou `mlruns` sans sauvegarde.

## 8. Références et déclaration IA

- Catalogue du professeur : sujet 18, socle commun et barème, année 2026–2027.
- Données : https://github.com/IBM/telco-customer-churn-on-icp4d (code pattern Apache-2.0 ; conditions propres au dataset à vérifier avant redistribution), https://www.kaggle.com/datasets/blastchar/telco-customer-churn. Date de collecte non précisée dans le CSV ; la date de téléchargement est enregistrée automatiquement. Le projet ne prétend pas disposer de données réelles d'un opérateur marocain.
- Documentation : https://mlflow.org/docs/ ; https://dvc.org/doc ; https://microsoft.github.io/FLAML/ ; https://fastapi.tiangolo.com/ ; https://docs.streamlit.io/ ; https://docs.docker.com/.



## Guides et preuves de recette

Consulter les guides sur [l’architecture](docs/ARCHITECTURE.md), [le dataset IBM](docs/DATASET.md), [l’API](docs/API.md), [le déploiement](docs/DEPLOIEMENT.md), [la surveillance](docs/MONITORING.md) et [la soutenance](docs/SOUTENANCE.md). La [matrice du sujet 18](docs/CONFORMITE_SUJET18.md) référence les preuves et les points ouverts. Le [journal de reprise](docs/PROGRESS.md) détaille les vérifications les plus récentes.

### Utilisation de ChatGPT et Codex

ChatGPT a assisté la conception, la génération initiale de code, l’analyse des exigences, les premiers tests et la rédaction. Codex a participé à la modification du pipeline, de l’API et de l’interface, à l’intégration des outils, aux tests, à la mesure et à l’audit documentaire. Le workflow KNIME a été construit et exécuté manuellement, puis l’import Python et MLflow a été automatisé avec Codex. Les métriques rapportées proviennent des exécutions et des artefacts identifiés. Le binôme assume le code remis et doit pouvoir en expliquer chaque composant. La source IBM du jeu est citée dans le [dossier données](docs/DATASET.md).

### Interpréter le ciblage économique

Pour le client `i`, la marge brute attendue du scénario vaut `p_i × e_i × m_i × h`, avec un score de résiliation `p_i`, un effet de rétention supposé `e_i`, une marge mensuelle `m_i` et un horizon `h`. Le gain net estimé soustrait le coût `c_i`. Le score n’est pas une mesure de la différence causale entre recevoir l’offre et ne pas la recevoir. Cette différence demanderait un groupe témoin ou un autre protocole causal approprié.

À effet, marge, horizon et coût identiques, le gain net est une fonction affine croissante du risque si l’effet et la marge sont positifs. Les deux ordres coïncident, même si seuls les gains positifs sont éligibles et si le budget limite leur nombre. Avec des marges ou effets différents, un client plus risqué peut avoir un gain attendu inférieur. Des coûts variables demandent une optimisation budgétaire adaptée. Le graphique actuel refait le calcul sur une sélection fixe pour plusieurs effets communs. Il représente une sensibilité d’hypothèses, sans réoptimisation ni historique observé.

Pour un autre poste, obtenir le dépôt et configurer un remote DVC autorisé, puis vérifier `dvc pull`. Le dépôt Git et DVC contiennent le code, les partitions, les candidats et le rapport DVC. La démonstration du registre existant et des onglets XAI demande aussi la copie autorisée de `mlflow.db`, du stockage `mlruns/` avec ses URI accessibles, de l’export actif et des rapports correspondants. Chaque poste crée sa propre clé à partir de `.env.example`.

### Outils complémentaires intégrés au plan de recette

[H2O AutoML](docs/H2O.md) utilise un environnement séparé. [Node-RED](docs/NODE_RED.md) est accessible sur [127.0.0.1:1880](http://127.0.0.1:1880) et lance le traitement IBM de démonstration via Prefect. [KNIME](docs/KNIME.md) utilise les mêmes partitions et dispose d’un guide et d’un import de résultats. Le workflow a été exécuté dans KNIME. Les résultats sur validation sont intégrés à MLflow et Streamlit.

[Audit du catalogue officiel](docs/CONFORMITE_SUJET18.md) · [Déroulé officiel de 20 minutes](docs/SOUTENANCE.md) · [Préparation de la remise privée](docs/DEPLOIEMENT.md#remise-privée-au-professeur)

## Portail de comptes local

Le portail partage l’identité du frontend existant. Il utilise FastAPI pour les comptes, PostgreSQL pour les utilisateurs et sessions, et une passerelle Nginx pour protéger le chemin Streamlit `/espace/`, y compris son WebSocket. Streamlit revalide la session côté serveur au début de chaque exécution. En mode portail, Streamlit reçoit le cookie de session depuis la requête navigateur et ne reçoit pas la clé du moteur. Le port historique 8000 reste réservé à l’opérateur local et les routes du moteur, les documentations administratives et les outils MLOps ne sont pas relayés par la passerelle.

Après installation des dépendances locales et configuration des secrets privés dans `.env` :

```sh
.venv/bin/python -m pip install -r requirements-auth.txt
docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.dev.yaml up -d --build --wait
MPLCONFIGDIR=/tmp/telco-mpl .venv/bin/python -m pytest -q
```

- Portail : http://127.0.0.1:8501. Après connexion, espace métier : http://127.0.0.1:8501/espace/.
- Mailpit : http://127.0.0.1:8025. SMTP est privé et les e-mails sont capturés localement.
- API opérateur : http://127.0.0.1:8000/docs et http://127.0.0.1:8000/redoc.
- PostgreSQL est sur un réseau Docker interne et utilise le volume nommé `accounts_data`. La migration Alembic `20261210_01` s’exécute avant FastAPI. Elle ne touche que la base des comptes. Pour les futures migrations, sauvegarder la base avec `pg_dump` vers un fichier privé avant de démarrer le service de migration. Ne pas supprimer les volumes pour redémarrer la pile.

### Inscription, sessions et rôles

Inscrivez-vous avec une adresse de test, récupérez le code dans Mailpit et saisissez-le sur la page de vérification. Les codes expirent après dix minutes, sont protégés par HMAC et ne sont utilisables qu’une seule fois. Un renvoi respecte un délai de 60 secondes. La connexion pose un cookie HttpOnly et SameSite=Lax. La session dure huit heures, ou sept jours si l’option de mémorisation est cochée. La réinitialisation et le changement de mot de passe révoquent les sessions. Les écritures du portail exigent l’origine configurée et l’en-tête anti-CSRF. Argon2id protège les mots de passe. Les exports métier sont temporaires et rattachés à la session qui les a créés.

Les sept pages sont visibles pour tout compte vérifié. Le rôle **standard** peut utiliser les fonctions métier et consulter les indicateurs MLOps. **Observateur** et **MLOps** disposent d’un accès en lecture seule aux fonctions métier. Les liens techniques Prefect restent réservés aux rôles **MLOps** et **administrateur**. Seul un **administrateur** peut gérer les comptes. Créez le premier administrateur à partir d’un compte déjà vérifié par e-mail, puis reconnectez-vous :

```sh
docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.dev.yaml exec api python -m api.accounts.bootstrap adresse-verifiee@example.com
```

Cette commande refuse de créer un second administrateur initial. Les modifications ultérieures passent par l’interface d’administration, qui protège le dernier administrateur actif. L’adresse affichée dans le profil reste en lecture seule.

### Paramètres et préparation au déploiement

Générez indépendamment `AUTH_DB_PASSWORD`, `AUTH_OTP_SECRET` et `CHURN_API_KEY` dans la configuration privée. La clé du moteur est réservée aux scripts et clients opérateurs. Pour la faire tourner, remplacez uniquement sa valeur dans `.env`, recréez `api`, actualisez les clients opérateurs et vérifiez en mémoire que l’ancienne valeur est refusée. Préservez `AUTH_DB_PASSWORD` lors des redémarrages. Une rotation du secret HMAC invalide les sessions et codes existants.

Pour un environnement avec de vrais e-mails, omettez `compose.accounts.dev.yaml`. Configurez `AUTH_SMTP_HOST`, `AUTH_SMTP_PORT`, `AUTH_SMTP_MODE` (`starttls` ou `ssl`), `AUTH_SMTP_FROM` et, si nécessaire, `AUTH_SMTP_USER` et `AUTH_SMTP_PASSWORD`. Utilisez un expéditeur autorisé. Placez le portail derrière une terminaison HTTPS, configurez `AUTH_ORIGIN` avec l’origine HTTPS exacte et conservez les ports opérateurs et Mailpit hors de l’exposition publique. Faites valider les textes de confidentialité et d’utilisation, la redistribution des données et l’exploitation des secrets avant publication.

## Envoi direct avec Postfix

L’overlay `compose.accounts.postfix.yaml` fait soumettre les e-mails HTML et texte par FastAPI à Postfix avec STARTTLS et validation du certificat. Postfix signe avec OpenDKIM et résout les MX des destinataires pour remettre les messages en TCP 25, avec STARTTLS obligatoire. Un destinataire sans STARTTLS reste en échec temporaire. Ce réglage chiffre le transport jusqu’au MX. Il ne valide pas à lui seul l’identité du MX distant.

Le démarrage de FastAPI avec les comptes exige un profil SMTP explicite. L’overlay de développement utilise uniquement `mailpit:1025` et fixe un expéditeur fictif. L’overlay d’envoi réel exige `postfix:25`, STARTTLS et la CA de soumission. Une configuration incompatible bloque le démarrage. Chargez un seul des deux overlays à la fois.

Les journaux internes de FastAPI indiquent la génération et la vérification du code ainsi que l’acceptation par le SMTP local. Postfix suit ensuite la remise au MX par identifiant de file. Une vérification de code montre que le code a été saisi avec succès. La présence en boîte se confirme séparément côté destinataire.

La soumission écoute uniquement sur l’adresse de Postfix dans le réseau Docker privé, sans port publié. L’autorisation est limitée à l’adresse IPv4 réservée à FastAPI et à l’expéditeur d’enveloppe configuré. La clé DKIM est réservée au conteneur SMTP. Maintenir les accès au démon Docker et au réseau de soumission limités aux opérateurs de confiance.

### Préparer les paramètres privés

Dans `.env`, renseigner `POSTFIX_DOMAIN`, `POSTFIX_HOSTNAME` (sous-domaine de ce domaine), `POSTFIX_FROM`, `POSTFIX_ENVELOPE_FROM` (adresse réelle de retour surveillée), `POSTFIX_DKIM_SELECTOR` et `POSTFIX_SECRETS_DIR` (chemin absolu privé, hors Git). Le répertoire monté fournit `tls.crt`, `tls.key`, `ca.crt` et `dkim.key`. Utiliser un certificat de soumission signé par une CA privée et portant le SAN `DNS:postfix`. Le certificat de la CA est transmis à FastAPI. Conserver la clé privée de la CA hors de ce répertoire et des conteneurs. Protéger les clés TLS et DKIM en mode 0600.

Pour créer une clé de signature DKIM, définir aussi le chemin privé dans le terminal :

```sh
umask 077
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$POSTFIX_SECRETS_DIR/dkim.key"
openssl pkey -in "$POSTFIX_SECRETS_DIR/dkim.key" -pubout -outform DER | openssl base64 -A
```

La seconde commande produit uniquement la clé publique. Dans le DNS du **domaine possédé**, publier ou vérifier :

| Enregistrement | Valeur à adapter à l’infrastructure réelle |
|---|---|
| A du nom SMTP | IPv4 publique de sortie effectivement utilisée par Postfix |
| PTR de cette IPv4 | Le même nom SMTP, configuré chez le détenteur de l’adresse IP |
| SPF du domaine d’enveloppe | Si Postfix est le seul expéditeur, utiliser `v=spf1 ip4:IP_PUBLIQUE_RÉELLE -all`. Sinon intégrer cette IP dans le SPF existant. Garder un seul TXT SPF |
| DKIM | TXT sous `SÉLECTEUR._domainkey.DOMAIN`, avec `v=DKIM1; k=rsa; p=CLÉ_PUBLIQUE_DER_BASE64` |
| DMARC | TXT sous `_dmarc.DOMAIN`. Commencer par observer avec `p=none` et une adresse de rapport autorisée avant de durcir la politique |
| MX du domaine de retour | Service de réception réel qui remet les retours asynchrones dans la boîte configurée |

Ne pas déclarer le conteneur de soumission comme MX entrant. Vérifier le DNS dans les deux sens, la réputation de l’IP et le port 25 **depuis le réseau du conteneur**. Pour contrôler sans transmettre de message, résoudre un MX avec `dig +short MX domaine-du-destinataire` et tester `nc -vz NOM_MX 25`. En production, appliquer un filtrage de sortie autorisant les MX publics sur TCP 25 et bloquant les destinations privées sur ce port.

Avant de basculer, comparer les réponses du DNS public à l’IPv4 réellement vue par un MX. Définir les variables ci-dessous avec les valeurs du domaine contrôlé et de l’hôte qui exécutera Postfix.

```sh
dig +short A "$POSTFIX_HOSTNAME"
dig +short -x "$POSTFIX_PUBLIC_IPV4"
dig +short TXT "$POSTFIX_DOMAIN"
dig +short TXT "$POSTFIX_DKIM_SELECTOR._domainkey.$POSTFIX_DOMAIN"
dig +short TXT "_dmarc.$POSTFIX_DOMAIN"
dig +short MX "$POSTFIX_DOMAIN"
openssl verify -CAfile "$POSTFIX_SECRETS_DIR/ca.crt" -verify_hostname postfix "$POSTFIX_SECRETS_DIR/tls.crt"
```

Le nom rendu par le PTR doit correspondre au nom SMTP, dont l’enregistrement A doit inclure l’IPv4 de sortie. Le TXT DKIM doit contenir la clé publique qui correspond à la clé montée. Vérifier le SPF existant avant de le modifier. Sur une connexion dont l’opérateur ne fournit pas de PTR ou dont l’adresse est dynamique, exécuter Postfix sur un hôte contrôlé disposant d’une IPv4 stable, d’un PTR configurable et de TCP 25 sortant.

### Activer et surveiller

Conserver le même projet Compose pour conserver les volumes. Remplacer l’overlay de développement par l’overlay Postfix :

```sh
dc=(docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.postfix.yaml)
"${dc[@]}" config --quiet
"${dc[@]}" up -d --build --wait postfix api
"${dc[@]}" exec -T postfix postqueue -p
"${dc[@]}" logs --tail=100 postfix
```

Les messages acceptés sont mis en file dans le volume privé `postfix_queue`. Les erreurs temporaires entraînent des réessais et apparaissent avec `status=deferred`. Les rejets définitifs apparaissent avec `status=bounced`. Le journal Postfix est réservé aux opérateurs. Restreindre également l’accès au volume de file, qui contient temporairement les messages et leurs codes. Éviter toute commande affichant les corps des messages. La durée de file normale est de huit minutes. Les codes restent valides dix minutes côté FastAPI, même si un serveur distant remet tardivement un message qu’il a déjà accepté.

L’interface et l’API d’inscription donnent une réponse neutre. La mise en file Postfix, un `status=sent` pour le MX et la réception effective dans la boîte sont trois résultats distincts. Pour la recette réelle, inscrire une adresse que l’on contrôle, vérifier le résultat Postfix, ouvrir la boîte et vérifier le code. Les rejets synchrones sont visibles dans la file ou les journaux, et les retours après acceptation du MX exigent une boîte de retour fonctionnelle.

Mailpit reste isolé dans l’overlay de développement existant. Il sert uniquement à la recette locale. L’overlay direct refuse les domaines d’exemple et exige des certificats et une clé DKIM privés.

### Héberger uniquement Postfix sur un VPS

Le [guide SMTP autonome](docs/SMTP_AUTONOME.md) décrit les deux architectures, le DNS et la soumission distante par STARTTLS avec certificat client. L’overlay `compose.accounts.remote.yaml` garde FastAPI, Streamlit, PostgreSQL et les outils MLOps sur le Mac.

### Recette Gmail et connexions facultatives

Le [guide SMTP Gmail](docs/SMTP_GMAIL.md) décrit l’activation locale avec un mot de passe d’application. Le [guide OpenID Connect](docs/OIDC.md) décrit la connexion Google et la liaison explicite d’un compte existant.

## Jalon · Version web locale stable

Le portail local sur `http://127.0.0.1:8501` donne accès aux sept pages après connexion par mot de passe ou Google. FastAPI sert l’API métier et le portail, Streamlit l’espace utilisateur et PostgreSQL les comptes. Le parcours classique vérifie l’adresse par OTP. Les profils SMTP disponibles sont Gmail, Mailpit pour le développement, Postfix local et Postfix distant. Les [guides Gmail](docs/SMTP_GMAIL.md) et [Google OAuth](docs/OIDC.md) décrivent la configuration.

Depuis la racine, avec Docker Desktop démarré et le `.env` privé configuré pour Gmail :

```sh
dc=(docker compose -f compose.yaml -f compose.node-red.yaml -f compose.accounts.yaml -f compose.accounts.gmail.yaml)
"${dc[@]}" config --quiet
"${dc[@]}" up -d --build --wait
.venv/bin/python -m pytest -q
```

FastAPI et sa documentation sont accessibles côté opérateur sur `http://127.0.0.1:8000`. Les outils de démonstration locaux sont MLflow sur le port 5050, Prefect sur 4200 et Node-RED sur 1880. MLflow et Prefect se démarrent séparément selon les procédures précédentes.

Les téléchargements CSV destinés aux tableurs passent par un sérialiseur commun. Les cellules sont délimitées et les chaînes susceptibles de déclencher une formule reçoivent une apostrophe initiale. La détection couvre aussi les préfixes précédés d’espaces, les contrôles initiaux et les variantes Unicode. Les nombres dans les colonnes métier numériques conservent leur représentation et les exports JSON restent identiques. Utilisez les boutons CSV de l’application pour les scores, le ciblage et la surveillance. Les fichiers d’archives et de pipeline conservent leur format machine. Excel et d’autres tableurs peuvent modifier les protections lorsqu’ils réenregistrent un CSV. Pour les fichiers provenant de tiers, importez les colonnes texte explicitement et désactivez les formules lorsque l’outil le permet. [Guide de test OWASP](https://wstg.owasp.org/latest/11-Injection/20-CSV_Injection/)

Les imports de l’interface acceptent les CSV UTF-8, avec ou sans BOM, jusqu’à 8 Mio et 10 000 enregistrements. Les en-têtes et la structure sont vérifiés avant le calcul, puis le schéma métier est contrôlé par l’API.

Ce jalon concerne l’utilisation locale. L’ouverture publique exige encore la validation de HTTPS et des cookies Secure, le cloisonnement des outils internes, les droits minimaux PostgreSQL et un test de restauration des sauvegardes. Voir le [guide de sécurisation](docs/SECURISATION_AUTH.md).

## Application mobile Android

Le client Flutter natif se trouve dans [mobile/](mobile/README.md). Il réutilise les comptes, les autorisations, le modèle actif et les rapports FastAPI. Le portail expose les routes mobiles autorisées sous `/v1/mobile` via l’overlay `compose.accounts.mobile.yaml`. Le guide mobile détaille les commandes Docker, Flutter, la recette locale sans envoi d’e-mail et la configuration Google Android facultative.

## Préparation de la production

[Déploiement](docs/DEPLOYMENT.md) · [Sécurité](docs/SECURITY.md) · [Sauvegarde et restauration](docs/BACKUP_RESTORE.md) · [Dimensionnement](docs/HOSTING_REQUIREMENTS.md) · [Checklist](docs/PRODUCTION_CHECKLIST.md)

### Recette gratuite Render et Neon

La [configuration Cloud](docs/RENDER_NEON_DEPLOYMENT.md) décrit le service Docker AMD64, la migration Neon, Gmail API et la préparation d’un dépôt privé dédié.
