<div align="center">

# TELCO RETENTION AI

### Intelligent Customer Retention & MLOps Platform

**Prédire le churn · Comprendre les risques · Optimiser la fidélisation**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)
![Streamlit](https://img.shields.io/badge/Streamlit-Frontend-FF4B4B?logo=streamlit&logoColor=white)
![Flutter](https://img.shields.io/badge/Flutter-Mobile-02569B?logo=flutter)
![MLflow](https://img.shields.io/badge/MLflow-MLOps-0194E2?logo=mlflow)
![DVC](https://img.shields.io/badge/DVC-Data_Versioning-945DD6?logo=dvc)
![Docker](https://img.shields.io/badge/Docker-Containers-2496ED?logo=docker)
![Kubernetes](https://img.shields.io/badge/Kubernetes-Orchestration-326CE5?logo=kubernetes)
![Railway](https://img.shields.io/badge/Railway-Cloud-131415?logo=railway)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1?logo=postgresql)

**EMSI — 5e année IA & Science des Données**

Année universitaire 2026–2027

Sujet 18 — Déploiement d'applications intelligentes

Enseignant : Dr. El Mehdi EL GRAOUI

[Application Web](https://telco-retention-ai-production.up.railway.app) ·
[Guide technique](GUIDE_TECHNIQUE.md) ·
[Documentation](docs/) ·
[Fiche du modèle](MODEL_CARD.md)

</div>

---

## Présentation

TELCO RETENTION AI est une plateforme intelligente
de prédiction du risque de résiliation des clients
d'un opérateur de télécommunications.

Elle couvre le cycle de vie d'un projet Machine Learning,
depuis la préparation des données jusqu'au déploiement,
à la surveillance et à l'exploitation métier du modèle.

La plateforme associe Machine Learning, MLOps,
intelligence artificielle explicable, automatisation
et interfaces web et mobile.

## Objectifs

- Identifier les clients présentant un risque de churn.
- Estimer la probabilité individuelle de résiliation.
- Expliquer les facteurs associés aux prédictions.
- Segmenter les clients selon leur niveau de risque.
- Optimiser le ciblage des campagnes de fidélisation.
- Simuler les coûts et les gains économiques attendus.
- Surveiller la dérive des données.
- Assurer la traçabilité et la reproductibilité des modèles.

## Architecture globale

```mermaid
flowchart TD
    A[Dataset IBM Telco] --> B[DVC : preparation et versionnement]
    B --> C[Entrainement Machine Learning]
    C --> D[Scikit-learn et FLAML]
    C --> E[H2O AutoML]
    C --> F[KNIME]
    D --> G[Evaluation et comparaison]
    E --> G
    F --> G
    G --> H[MLflow et registre des modeles]
    H --> I[Random Forest v2]
    I --> J[FastAPI]
    I --> K[XAI et monitoring]
    J --> L[Streamlit]
    J --> M[Flutter Android]
    N[PostgreSQL Neon] --> J
    O[Node-RED] --> P[Prefect]
    P --> Q[Campagnes et surveillance]
    I --> Q
    Q --> K
    K --> L
    J --> R[Docker]
    R --> S[Railway Cloud]
    R --> T[Kubernetes local]
```

## Jeu de données

Le projet utilise le jeu d'exemple IBM Telco Customer Churn.

| Indicateur | Valeur |
|---|---:|
| Observations | 7 043 |
| Clients ayant résilié | 1 869 |
| Clients n'ayant pas résilié | 5 174 |
| Variables d'entrée du modèle | 10 |
| Entraînement | 4 225 |
| Validation | 1 409 |
| Test indépendant | 1 409 |

Les identifiants clients sont pseudonymisés.
Les partitions sont stratifiées et distinctes.

Consulter [la documentation du dataset](docs/DATASET.md)
pour la provenance, les transformations et les restrictions
de redistribution.

## Machine Learning

Le projet compare plusieurs approches de classification,
notamment la régression logistique, Random Forest,
Extra Trees, Gradient Boosting et les outils AutoML.

### Modèle actif

| Caractéristique | Valeur |
|---|---|
| Algorithme | Random Forest |
| Configuration | rf_depth_6 |
| Version | 2 |
| Seuil de décision | 0,37 |

### Performances

| Métrique | Validation | Test indépendant |
|---|---:|---:|
| Average Precision | 67,56 % | 63,68 % |
| F1-score | 66,02 % | 62,56 % |
| ROC AUC | 85,73 % | 83,25 % |

Les métriques de validation et de test indépendant
sont distinguées afin d'éviter toute confusion
sur les performances du modèle.

## Fonctionnalités principales

| Module | Fonctionnalités |
|---|---|
| Tableau de bord | KPI et visualisation des risques |
| Prédiction individuelle | Score, seuil et explications |
| Analyse et segmentation | Analyse des profils clients |
| Import CSV | Validation et prédiction par lot |
| Campagnes | Ciblage, budget et gains simulés |
| Performance | Comparaison des modèles |
| Explicabilité | SHAP, LIME, PDP et équité |
| Monitoring | Surveillance PSI et TVD |
| Authentification | Comptes, sessions, OTP et rôles |
| Application mobile | Interface métier Flutter Android |

## Stack technique

| Domaine | Technologies |
|---|---|
| Langage | Python, Dart |
| Machine Learning | Scikit-learn |
| AutoML | FLAML, H2O |
| Low-code Analytics | KNIME |
| Versionnement | Git, GitHub, DVC |
| Tracking des expériences | MLflow |
| Explicabilité | SHAP, LIME, PDP, Fairlearn |
| Backend | FastAPI |
| Frontend | Streamlit, Plotly |
| Mobile | Flutter |
| Automatisation | Prefect, Node-RED |
| Base de données | PostgreSQL, Neon |
| Conteneurisation | Docker, Docker Compose |
| Orchestration | Kubernetes, Kind |
| Cloud | Railway |
| Sécurité du dépôt | Gitleaks |

## Cycle de vie MLOps

```mermaid
flowchart LR
    A[Donnees] --> B[DVC]
    B --> C[Entrainement]
    C --> D[MLflow]
    D --> E[Evaluation]
    E --> F[Promotion]
    F --> G[Deploiement]
    G --> H[Monitoring]
    H --> I[Revue humaine]
    I --> C
```

Les campagnes mensuelles et les tâches de surveillance
sont orchestrées avec Prefect et Node-RED.

Le réentraînement reste contrôlé. Une alerte de drift
ne déclenche pas automatiquement la promotion d'un modèle.

## Explicabilité et équité

La plateforme intègre huit graphiques XAI
pour analyser les facteurs associés aux prédictions.

- Importance des variables.
- Explications globales et locales SHAP.
- Explications locales LIME.
- Stabilité des explications.
- Partial Dependence Plots.
- Analyse d'équité entre groupes.

Ces explications ne constituent pas des preuves causales.

## Déploiement

### Application Web

Application de démonstration hébergée sur Railway :

https://telco-retention-ai-production.up.railway.app

L'architecture cloud intègre FastAPI, Streamlit,
PostgreSQL Neon, Node-RED et Prefect.

La disponibilité dépend des ressources et du forfait
de l'hébergement.

### Docker

Le projet comporte des configurations Docker
et Docker Compose pour les services locaux.

### Kubernetes

Le déploiement local sur Kind a été validé avec :

- Deployment FastAPI et Service ClusterIP.
- Volume persistant PVC.
- Secret Kubernetes.
- Conteneur non-root.
- Sondes de santé.
- Prédiction individuelle et batch.
- Contrôle des accès par clé API.
- Conservation du modèle après remplacement du pod.

Le score de prédiction de référence est resté identique
avant et après le remplacement du pod.


### Application mobile

**Démonstration vidéo de l'application Flutter**

[🎬 Télécharger la vidéo (MP4 — 2 min 38 s)](https://github.com/fati12elm/telco-retention-ai-portfolio/releases/download/v1.0.0/TELCO-Mobile-Demo.mp4)


Une application Flutter Android complète
les interfaces web.

Le code source, les tests et les configurations Android
sont disponibles dans le dossier `mobile/`.

La compilation APK Release signée a été validée.
Les tests métier et d'authentification locale ont réussi.

La connexion Google native sur Android reste une limite
connue. Elle ne doit pas être présentée comme validée.

## Sécurité

- Authentification par e-mail et mot de passe.
- Vérification OTP et réinitialisation du mot de passe.
- Authentification Google sur le portail web.
- Gestion des sessions et des rôles.
- Clé API pour les endpoints protégés.
- Validation des données entrantes.
- Protection des exports CSV.
- Exécution non-root des conteneurs concernés.
- Exclusion des secrets du dépôt Git.
- Audit de sécurité Gitleaks.

Aucun secret de production ne doit être ajouté au dépôt.

## Organisation du projet

```text
TelcoChurn_MLOps/
├── api/                 # Backend et authentification
├── webapp/              # Interface Streamlit
├── src/                 # Machine Learning et logique métier
├── mobile/              # Application Flutter
├── deploy/              # Configurations de déploiement
├── scripts/             # Automatisation MLOps
├── migrations/          # Migrations de base de données
├── tests/               # Tests automatisés
├── examples/            # Fichiers CSV de test
├── branding/            # Identité visuelle
├── docs/                # Documentation technique
├── data/                # Références DVC
├── artifacts/           # Références et artefacts du modèle
├── dvc.yaml             # Pipeline DVC
├── dvc.lock             # Verrouillage du pipeline
├── params.yaml          # Paramètres ML
├── MODEL_CARD.md        # Fiche du modèle
├── GUIDE_TECHNIQUE.md   # Guide détaillé
└── README.md
```

## Installation

**[Guide d'installation final](docs/INSTALLATION_FINALE.md)** — Procédure actualisée de livraison, restauration et déploiement.

### Prérequis

- Python 3.11.
- Git et accès autorisé au dépôt privé.
- Docker Desktop et Docker Compose.
- Flutter SDK pour l'application mobile.
- Kind et kubectl pour Kubernetes.

### Récupération du code

```bash
git clone https://github.com/fati12elm/telco-retention-ai-portfolio.git
cd telco-retention-ai-portfolio

python3.11 -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt
python -m pip check
```

Le dépôt contient le code source et les références DVC.
Il ne contient pas l'intégralité des données,
des modèles sérialisés ou des rapports générés.

Une restauration ou une régénération des ressources
est nécessaire avant le lancement complet.

Les instructions détaillées figurent dans le guide technique.
Certaines sections de ce guide retracent les étapes historiques
du projet et doivent être adaptées à un dépôt déjà cloné.

## Validation

Les recettes réalisées couvrent notamment :

- Les pipelines Machine Learning et DVC.
- La comparaison des modèles et les outils AutoML.
- Les endpoints FastAPI et leur sécurité.
- Les fonctionnalités Streamlit.
- Les comptes utilisateurs et les rôles.
- Les tests Flutter.
- L'orchestration Prefect et Node-RED.
- Le déploiement Kubernetes et la persistance des artefacts.

La dernière recette isolée d'authentification a obtenu
**25 tests réussis sur 25**.

Les audits Gitleaks du code destiné à la publication
n'ont détecté aucun secret.

## Documentation

[📊 Télécharger la présentation du projet — 37 diapositives](https://github.com/fati12elm/telco-retention-ai-portfolio/releases/download/v1.0.0/TELCO_RETENTION_AI.pptx)

| Document | Description |
|---|---|
| [Guide technique](GUIDE_TECHNIQUE.md) | Guide détaillé de réalisation |
| [Architecture](docs/ARCHITECTURE.md) | Composants et architecture |
| [Dataset](docs/DATASET.md) | Provenance et préparation |
| [API](docs/API.md) | Documentation FastAPI |
| [Déploiement](docs/DEPLOIEMENT.md) | Configuration technique |
| [Monitoring](docs/MONITORING.md) | Surveillance du modèle |
| [H2O](docs/H2O.md) | Recette AutoML |
| [KNIME](docs/KNIME.md) | Workflow analytique |
| [Node-RED](docs/NODE_RED.md) | Automatisation |
| [Sécurité](docs/SECURITY.md) | Mesures de sécurité |
| [Validation](docs/VALIDATION.md) | Résultats et limites |
| [Conformité](docs/CONFORMITE_SUJET18.md) | Exigences du sujet 18 |
| [Model Card](MODEL_CARD.md) | Caractéristiques du modèle |

## Limites et précautions

- Le dataset IBM est un jeu de démonstration statique.
- Les gains de fidélisation sont des estimations
  dépendantes des hypothèses métier.
- Les résultats ne prouvent pas un effet causal des offres.
- Les conditions de redistribution des données IBM
  restent à confirmer.
- Les ressources DVC ne sont pas intégralement
  distribuées avec le dépôt GitHub.
- La connexion Google mobile n'est pas validée.
- Kubernetes est validé en environnement local,
  et non sur un cluster de production distribué.

## Équipe du projet

- El Mouhandiz Fatima Zahra
- Yacoubi Rayane
- Bahi Chama

## Cadre académique

Projet de 5e année — Ingénierie Informatique et Réseaux,
IA & Science des Données.

**EMSI | Année universitaire 2026–2027**

Module : Déploiement d'applications intelligentes.

Encadrement : Dr. El Mehdi EL GRAOUI.

---

<div align="center">

**TELCO RETENTION AI**

*From Machine Learning to Intelligent Retention.*

</div>
